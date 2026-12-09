# Xử lý thay đổi mới phát sinh trong quá trình hợp nhất

Hợp nhất snapshot (*snapshot merge*) thường phải đọc và xử lý một lượng dữ liệu lớn: nhiều segment, run hoặc snapshot cũ được kết hợp thành một generation mới gọn hơn. Quá trình này có thể kéo dài từ vài giây đến nhiều phút. Trong thời gian đó, ứng dụng vẫn cần nhận cập nhật mới. Nếu merge chỉ đọc dữ liệu tại một thời điểm rồi thay thế toàn bộ trạng thái hiện hành, những thay đổi phát sinh sau thời điểm đọc có thể bị mất khi generation mới được công bố.

Ví dụ, merge bắt đầu khi tài khoản A có revision 10. Trong lúc merge đang xử lý các segment, writer ghi revision 11 rồi revision 12. Nếu output của merge chỉ chứa revision 10 và được publish sau đó, hai cập nhật mới có thể biến mất khỏi trạng thái hiện hành.

Một quy trình an toàn cần tách rõ **baseline** và **delta**. Baseline là trạng thái nhất quán tại một sequence đã xác định, ký hiệu S. Mọi thay đổi được commit sau S phải được giữ trong một log hoặc delta segment riêng. Khi merge baseline hoàn tất, ứng dụng replay các delta theo thứ tự đến watermark mới T. Cuối cùng, tại ranh giới cutover ngắn, writer tạm dừng hoặc được điều phối, delta còn lại được drain đến sequence cuối F, rồi manifest công bố generation mới bao gồm toàn bộ thay đổi đến F.

Bài học này trình bày cách chụp baseline, thu thập thay đổi đồng thời, replay idempotent, xử lý xung đột và tombstone, thiết kế cutover, phục hồi khi merge crash và kiểm thử các cửa sổ lỗi. Mục tiêu là merge có thể chạy trong lúc hệ thống tiếp tục ghi mà không làm mất cập nhật đã commit.

## 1. Vấn đề khi merge kéo dài

Giả sử storage có ba segment đã sắp xếp và một active log:

~~~text
segment-01   segment-02   segment-03   active.log
     \           |           /             |
      \          |          /              | writer tiếp tục append
       +---------+---------+               |
                 |                         |
                 v                         v
             merge baseline          delta phát sinh
                 |                         |
                 +------------+------------+
                              |
                              v
                     generation mới
~~~

Merge cần đọc các segment đầu vào, loại bỏ phiên bản cũ hoặc tombstone đã hết hạn, sắp xếp lại dữ liệu và tạo index mới. Nếu writer tiếp tục thay đổi dữ liệu, có ba nhóm trạng thái:

- Dữ liệu thuộc baseline tại thời điểm bắt đầu merge.
- Thay đổi được commit trong lúc merge đang chạy.
- Thay đổi phát sinh trong thời gian ngắn khi chuyển từ generation cũ sang generation mới.

Nhóm thứ hai và thứ ba phải được giữ lại và áp dụng lên output baseline. Không thể chỉ sao chép active log tại lúc merge bắt đầu rồi bỏ qua các append sau đó.

## 2. Đặt sequence làm ranh giới baseline

Trước khi đọc snapshot đầu vào, cần xác định một điểm nhất quán. Gọi sequence cuối đã commit tại thời điểm đó là S.

~~~text
committed sequence:
  1001  PUT account-A revision=7
  1002  PUT account-B revision=3
  1003  DELETE account-C
  1004  PUT account-A revision=8

baseline sequence S = 1004
~~~

Baseline phải phản ánh tất cả giao dịch đã commit đến S và không chứa một phần giao dịch chưa commit. Từ sau thời điểm này, mọi commit mới có sequence lớn hơn S và phải được giữ trong delta log để merge có thể replay.

Sequence nên được cấp bởi một writer coordinator hoặc cơ chế tuần tự hóa tương đương. Nếu nhiều writer có thể cùng cấp sequence, cần khóa hoặc sequencer để không tạo hai record cùng sequence. Nếu một transaction gồm nhiều record, chỉ tính transaction là thuộc baseline khi commit marker của nó đã được xác minh.

Không dùng timestamp làm watermark chính. Đồng hồ có thể lệch, lùi hoặc có độ phân giải không đủ để phân biệt hai commit gần nhau. Sequence hoặc log offset đã commit tạo ra ranh giới có thể kiểm tra.

## 3. Chụp baseline nhất quán

Một baseline nhất quán cần phối hợp với writer. Có thể dùng một khoảng khóa ngắn:

1. Lấy merge coordination lock hoặc writer barrier.
2. Ngăn writer bắt đầu commit mới trong thời gian chụp metadata.
3. Xác định sequence cuối đã commit S.
4. Ghi nhận danh sách segment/snapshot đầu vào và generation hiện hành.
5. Đảm bảo active log và các segment cần thiết được pin hoặc không bị xóa.
6. Bật delta capture cho mọi commit có sequence lớn hơn S.
7. Thả barrier để writer tiếp tục.

Không cần giữ writer lock trong suốt quá trình merge dài. Mục tiêu của barrier ban đầu là tạo một điểm chụp rõ ràng và chuyển writer sang đường ghi delta.

Nếu storage đã dùng immutable segments và append-only log có sequence, baseline có thể được xác định bằng manifest và committed offset. Reader merge chỉ đọc đến offset đã chốt; các byte append sau offset thuộc phần delta.

## 4. Giữ delta trong suốt thời gian merge

Sau khi xác định S, mọi thay đổi mới phải được lưu ở một nơi mà merge có thể replay:

| Cách thu thập | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Active append log | Writer tiếp tục append record có sequence lớn hơn S vào log đang mở | Log là nguồn sự thật và có thể đọc theo sequence |
| Delta segment riêng | Sau khi chốt baseline, writer ghi vào segment mới | Muốn tách rõ input merge và thay đổi mới |
| Write-ahead log (WAL) | Ghi commit record vào WAL trước khi áp dụng thay đổi vào cấu trúc hiện hành | Có protocol redo/recovery rõ ràng |
| Change queue bền vững | Ghi thay đổi vào journal/queue có offset và retention | Có consumer merge chạy độc lập |

Điều quan trọng không phải tên cơ chế mà là tính bền vững và khả năng phát lại. Delta không được chỉ nằm trong queue RAM; nếu tiến trình crash, merge phải tìm lại mọi thay đổi đã commit sau S.

Nếu dùng cùng active log, merge cần lưu vị trí bắt đầu scan delta và không để retention xóa các record sau S trước khi merge hoàn tất. Nếu dùng delta segment riêng, manifest hoặc metadata merge phải ghi rõ segment nào chứa dải sequence nào.

## 5. Tránh dual-write thiếu giao thức

Một cách dễ nghĩ đến là mỗi writer ghi cùng một thay đổi vào cả storage cũ và output merge mới. Cách này gọi là dual-write. Nếu ghi một nơi thành công rồi crash trước nơi còn lại, hai bản có thể lệch nhau. Nếu retry, một nơi có thể nhận record hai lần.

Dual-write chỉ an toàn khi có transaction protocol hoặc idempotency đủ mạnh để giải quyết:

- Ghi thành công một phía, phía kia thất bại.
- Retry sau timeout khi không biết phía đầu đã commit hay chưa.
- Thứ tự giữa các writer.
- Commit marker và recovery sau crash.
- Thời điểm output mới được phép phục vụ reader.

Với file store, thường đơn giản hơn nếu giữ một nguồn delta bền vững duy nhất rồi replay lên output merge. Khi output đã bắt kịp và được publish, chuyển writer sang generation mới bằng cutover được điều phối.

## 6. Mô hình baseline cộng delta

Có thể biểu diễn trạng thái merge như sau:

~~~text
Baseline B(S)
  = trạng thái hợp lệ tại sequence S

Delta D(S, T]
  = mọi thay đổi đã commit sau S đến T

Merged state M(T)
  = apply(B(S), D(S, T])
~~~

Điều kiện quan trọng:

- Baseline và delta không bỏ sót sequence đã commit.
- Mọi delta được áp dụng theo đúng thứ tự protocol.
- Delta được áp dụng nhiều lần vẫn cho kết quả đúng hoặc được deduplicate.
- Chỉ publish M(T) khi output đã chứa toàn bộ thay đổi đến watermark T.

Nếu có nhiều partition, watermark là vector sequence theo từng partition thay vì một số duy nhất. Khi đó delta cần được replay theo thứ tự trong từng partition và tuân thủ quy tắc nghiệp vụ cho thay đổi liên partition.

## 7. Quy trình merge khi writer vẫn hoạt động

Một quy trình điển hình có các giai đoạn:

1. **Prepare:** lấy barrier ngắn, chốt baseline sequence S, pin input generation và bật delta capture.
2. **Build:** đọc baseline đến S, merge/sort/deduplicate và ghi output generation tạm.
3. **Catch up:** đọc delta sau S và áp dụng lên output theo sequence.
4. **Repeat:** tiếp tục catch up theo batch để giảm lượng delta còn lại.
5. **Cutover:** lấy barrier cuối, chặn commit mới trong thời gian ngắn, xác định sequence cuối F và drain mọi delta đến F.
6. **Validate:** force và kiểm tra output, index, sequence, checksum và manifest candidate.
7. **Publish:** công bố manifest trỏ đến generation mới.
8. **Resume:** writer tiếp tục ghi vào active log của generation mới; reader mới dùng manifest mới.
9. **Retire:** chỉ xóa input cũ khi reader, backup và recovery không còn cần chúng.

Giai đoạn Build có thể kéo dài mà writer vẫn hoạt động. Cutover cần ngắn và có giới hạn; nếu delta backlog quá lớn, merge phải catch up trước khi xin barrier cuối.

## 8. Replay delta theo thứ tự

Giả sử baseline kết thúc ở S = 1004:

~~~text
Baseline:
  account-A -> revision 8
  account-B -> revision 3

Delta:
  1005 PUT account-A revision=9
  1006 PUT account-D revision=1
  1007 DELETE account-B
  1008 PUT account-A revision=10
~~~

Output sau replay:

~~~text
account-A -> revision 10
account-D -> revision 1
account-B -> deleted
~~~

Không chỉ áp dụng record có sequence lớn nhất trong mỗi batch nếu operation có ngữ nghĩa phụ thuộc thứ tự. Với thao tác gán trạng thái, có thể giữ phiên bản mới nhất theo sequence. Với phép cộng/trừ, chuyển tiền hoặc sự kiện không giao hoán, phải replay theo đúng thứ tự commit hoặc dùng transaction protocol tương ứng.

Nếu delta được đọc theo nhiều batch, ghi lại deltaAppliedSequence hoặc offset đã áp dụng. Checkpoint này phải gắn với output generation và chỉ tiến sau khi batch đã được ghi, force và xác minh theo durability policy.

## 9. Idempotency khi replay nhiều lần

Merge có thể crash sau khi đã áp dụng một phần delta nhưng trước khi checkpoint được lưu. Khi khởi động lại, cùng batch có thể được phát lại. Có hai cách thường dùng:

- Output generation được tạo lại từ baseline S rồi replay lại delta từ đầu.
- Giữ output tạm và checkpoint bền vững, sau đó replay từ sequence sau checkpoint.

Cách thứ nhất dễ chứng minh đúng nhưng tốn thời gian và I/O hơn. Cách thứ hai nhanh hơn nhưng checkpoint phải được công bố nhất quán với output state. Nếu checkpoint đi trước dữ liệu, merge sẽ bỏ qua delta chưa được áp dụng.

Các thao tác merge nên idempotent theo record identity:

- Gán key sang value/revision cụ thể.
- Chỉ thay entry nếu sequence mới hơn entry hiện tại.
- Deduplicate theo event ID hoặc transaction ID.
- Dùng tombstone có sequence để delete không bị đảo ngược bởi bản cũ.

Không dùng thao tác kiểu tăng counter thêm 1 trong replay nếu không có deduplication bền vững. Nếu cùng delta được áp dụng hai lần, counter sẽ tăng hai lần.

## 10. Giải quyết nhiều thay đổi trên cùng một khóa

Trong thời gian merge, một khóa có thể được cập nhật nhiều lần:

~~~text
S:    account-A revision 8
S+1:  account-A revision 9
S+5:  account-A revision 10
S+9:  account-A revision 11
~~~

Với mô hình last-write-wins theo sequence, output giữ revision 11. Tuy nhiên, mới nhất phải được xác định theo thứ tự commit của log, không phải timestamp do client gửi lên.

Nếu hai writer cập nhật cùng một key dựa trên cùng revision cũ, chỉ chọn sequence lớn hơn có thể che giấu lost update ở tầng nghiệp vụ. Writer cần optimistic concurrency check hoặc khóa theo key để phát hiện xung đột trước khi commit.

Với dữ liệu cần hợp nhất theo miền nghiệp vụ, như giỏ hàng, counter hoặc tập hợp, có thể cần merge function thay vì last-write-wins. Merge function phải xác định rõ tính giao hoán, kết hợp và idempotent để kết quả không phụ thuộc thứ tự batch.

## 11. Xử lý delete bằng tombstone

Delete trong hệ thống có snapshot và delta cần được biểu diễn rõ. Nếu chỉ xóa entry khỏi output mà không lưu dấu xóa, một record cũ trong baseline có thể xuất hiện lại khi merge hoặc rebuild.

~~~text
Baseline S:
  account-B revision 3, value=2500

Delta S+4:
  DELETE account-B, sequence=1008
~~~

Output phải giữ tombstone hoặc metadata tương đương cho đến khi chắc chắn mọi baseline cũ có thể được merge/replay đã bị loại bỏ. Tombstone cần sequence/revision để một record cũ không thể ghi đè nó.

Chỉ loại tombstone khi:

- Generation mới đã bao phủ mọi record cũ hơn cần thiết.
- Không còn input snapshot hoặc replica có thể phát lại record trước delete.
- Consumer/checkpoint bắt buộc đã đi qua sequence xóa.
- Backup và retention policy cho phép loại bỏ dấu xóa.

Nếu xóa tombstone quá sớm, replica chậm hoặc snapshot cũ có thể làm record bị xóa sống lại.

## 12. Xử lý transaction nhiều record

Một giao dịch có thể cập nhật nhiều khóa:

~~~text
BEGIN tx-77
  PUT account-A
  PUT account-B
COMMIT tx-77
~~~

Merge không được áp dụng riêng record đầu nếu transaction chưa có commit marker. Baseline tại S phải kết thúc ở ranh giới transaction đã commit. Delta replay cũng chỉ áp dụng transaction sau khi đã xác minh đủ record và commit marker.

Nếu transaction trải qua nhiều segment hoặc partition, metadata transaction cần cho biết toàn bộ phạm vi và trạng thái commit. Một watermark đơn giản theo record sequence có thể không đủ để xác định snapshot nhất quán nếu các record của transaction được ghi ở nhiều nơi.

## 13. Catch up theo batch và kiểm soát backlog

Trong lúc merge build output, writer tiếp tục tạo delta. Nếu tốc độ ghi cao hơn tốc độ merge replay, backlog có thể tăng liên tục và cutover sẽ không bao giờ hoàn tất trong thời gian chấp nhận được.

Theo dõi ít nhất:

- mergeBaseSequence: S, watermark baseline.
- deltaProducedSequence: sequence mới nhất đã commit.
- deltaAppliedSequence: sequence mới nhất đã áp dụng vào output tạm.
- deltaLag: khoảng cách giữa produced và applied trong cùng log/partition.
- Tốc độ tạo delta và tốc độ replay.
- Dung lượng delta còn giữ.
- Thời gian dự kiến để catch up.

Nếu replay nhanh hơn writer, backlog giảm. Nếu writer liên tục nhanh hơn replay, cần tăng tốc merge, giới hạn tốc độ ghi, chia partition hoặc dùng nhiều vòng catch up trước cutover. Không được bỏ delta để rút ngắn thời gian.

Một chính sách backpressure có thể trì hoãn batch ghi lớn hoặc yêu cầu writer chờ ngắn khi backlog vượt ngưỡng. Ngưỡng phải dựa trên latency và dung lượng thực tế; không nên chặn writer vô hạn.

## 14. Cutover barrier

Cutover là thời điểm chuyển từ generation cũ sang generation mới. Đây là bước nhạy cảm nhất vì phải bảo đảm không có commit nào bị bỏ giữa lần drain cuối và publish manifest.

Một trình tự an toàn:

1. Yêu cầu writer coordinator vào trạng thái cutover.
2. Chặn việc bắt đầu commit mới; request mới chờ hoặc vào queue bền vững theo policy.
3. Chờ transaction đang chạy hoàn tất hoặc rollback theo protocol.
4. Xác định final committed sequence F.
5. Replay delta từ deltaAppliedSequence đến F.
6. Force và validate output data/index.
7. Ghi manifest candidate có generation mới và watermark F.
8. Force manifest candidate, rồi publish bằng atomic replacement nếu provider hỗ trợ.
9. Chuyển writer sang active log/generation mới.
10. Mở barrier để writer và reader tiếp tục.

Nếu manifest mới được publish trước khi delta đến F được áp dụng, reader có thể nhìn thấy generation thiếu update. Nếu writer tiếp tục commit vào log cũ sau khi manifest mới được công bố, thay đổi mới có thể bị tách khỏi generation hiện hành. Vì vậy, thứ tự cutover và thời điểm chuyển đích ghi phải là một phần của protocol.

## 15. Không để khoảng trống giữa hai đường ghi

Một lỗi thường gặp:

1. Tắt delta capture.
2. Publish generation mới.
3. Sau đó mới chuyển writer sang log mới.

Trong khoảng giữa bước 1 và 3, writer có thể ghi vào log cũ nhưng delta không còn được thu thập. Thay đổi đó sẽ không có trong output mới.

Cần một writer coordinator có trạng thái rõ ràng:

~~~text
NORMAL_OLD
    |
    v
CAPTURE_DELTA
    |
    v
CUTOVER_BLOCKED
    |
    v
PUBLISH_NEW
    |
    v
NORMAL_NEW
~~~

Chỉ coordinator được quyền chuyển trạng thái. Writer phải xác định generation/route ghi dưới cùng cơ chế đồng bộ; không đọc route một lần rồi sử dụng sau khi cutover đã thay đổi.

Manifest nên là nguồn xác định generation hiện hành sau restart. Nếu tiến trình crash sau khi manifest mới đã được publish nhưng trước khi coordinator cập nhật route trong bộ nhớ, khi khởi động lại writer phải đọc manifest và tiếp tục ghi vào generation mới. Trong cùng tiến trình, nếu bước đổi route thất bại sau publish, giữ writer ở trạng thái blocked và khôi phục route từ manifest; không mở writer trở lại theo route cũ.

## 16. Reader trong lúc merge

Reader có thể tiếp tục đọc generation cũ trong lúc output mới đang được build, miễn là input cũ được pin và không bị xóa. Nhưng reader cần một chính sách nhất quán:

- **Đọc generation cũ:** đơn giản, nhưng có thể không thấy delta mới nếu index cũ không phản ánh chúng.
- **Đọc generation cũ cộng delta:** thấy dữ liệu mới hơn, nhưng phải áp dụng delta theo đúng sequence và xử lý tombstone.
- **Đọc snapshot tại watermark:** reader được gắn với sequence cụ thể và chỉ thấy trạng thái đến watermark đó.
- **Chặn reader trong cutover ngắn:** reader mới chờ manifest mới; reader đang chạy giữ generation cũ đến khi xong.

Với manifest, reader nên đọc manifest một lần ở đầu truy vấn, mở đúng generation và giữ tham chiếu đến generation đó trong toàn bộ thao tác. Không đọc index từ generation mới rồi data từ generation cũ.

Nếu reader cần read-your-writes, hãy bảo đảm đường đọc có thể thấy delta sau baseline hoặc chỉ xác nhận write khi index/reader view đã bắt kịp. Không tuyên bố strong consistency nếu reader vẫn truy vấn index cũ mà không kiểm tra watermark.

## 17. Publish bằng manifest

Không nên để reader tự chọn generation có timestamp lớn nhất. Output mới có thể đã được tạo nhưng chưa hoàn chỉnh hoặc chưa bắt kịp delta. Một manifest nhỏ có thể là nguồn sự thật:

~~~text
CURRENT:
  generation = 24
  dataSegments = [data-24-0001.seg, data-24-0002.seg]
  index = index-24.idx
  lastCommittedSequence = 8804
  schemaVersion = 3
  checksum = ...
~~~

Quy trình publish:

1. Ghi manifest candidate vào tệp tạm cùng thư mục.
2. Gọi force(true) trên tệp tạm.
3. Đọc lại và xác minh checksum, generation và watermark.
4. Di chuyển sang tên CURRENT bằng atomic move theo provider.
5. Đánh giá việc đồng bộ metadata thư mục nếu yêu cầu durability bao gồm directory entry.

ATOMIC_MOVE không tự bảo đảm directory metadata đã bền vững sau mất nguồn. Java NIO không có API fsync thư mục portable trên mọi nền tảng. Cần ghi rõ giới hạn và kiểm thử trên filesystem mục tiêu.

## 18. Phục hồi khi merge crash

Nếu merge crash trước publish, generation cũ vẫn là generation hiện hành. Output tạm có thể bị bỏ hoặc tiếp tục nếu có checkpoint đủ tin cậy.

| Điểm crash | Trạng thái sau khởi động | Cách xử lý |
|---|---|---|
| Trước khi chốt baseline | Chưa có merge session hợp lệ | Khởi động merge mới |
| Sau khi chốt S, trước khi build | Input và delta range đã xác định | Bắt đầu build từ baseline S |
| Trong khi ghi output tạm | Output có thể dở | Xóa/cách ly output tạm rồi build lại, hoặc resume từ checkpoint đã xác minh |
| Sau build, trước catch up | Delta vẫn được giữ | Replay delta sau S |
| Trong khi replay delta | Output có thể áp dụng một phần | Replay lại idempotent hoặc dựng lại từ checkpoint |
| Sau catch up, trước cutover | Generation cũ vẫn hiện hành | Tiếp tục catch up rồi cutover |
| Sau khi block writer, trước publish | Writer vẫn bị chặn hoặc phải được phục hồi về trạng thái cũ | Kiểm tra manifest, tiếp tục hoặc hủy cutover |
| Sau publish, trước khi cập nhật route writer trong bộ nhớ | Manifest mới đã là nguồn hiện hành | Khôi phục route từ manifest; không ghi tiếp vào log cũ |
| Sau publish, trước cleanup | Generation mới đã hiện hành | Giữ generation mới, cleanup cũ theo retention |

Recovery phải đọc manifest để xác định generation đã được publish hay chưa. Không suy ra trạng thái chỉ từ việc output file tồn tại.

## 19. Resume hay build lại?

Có hai chiến lược:

**Build lại từ baseline:** xóa/cách ly output tạm, tạo output mới từ input đã pin tại S rồi replay delta. Cách này đơn giản hơn về tính đúng đắn, nhưng tốn I/O và thời gian.

**Resume từ checkpoint:** lưu checkpoint của merge, ví dụ input run positions, output segment offset và deltaAppliedSequence. Khi tiếp tục, cần xác minh mọi output page/segment đã ghi, checksum và checkpoint được commit nhất quán. Cách này tiết kiệm tài nguyên nhưng phức tạp hơn.

Nếu checkpoint ghi trước output, resume có thể bỏ qua dữ liệu chưa ghi. Nếu output ghi trước checkpoint, replay có thể lặp thao tác; vì vậy output phải idempotent hoặc có record identity. Khi chưa có nhu cầu rõ ràng về thời gian resume, build lại thường dễ kiểm thử hơn.

## 20. Retention input trong khi merge

Merge cần các segment baseline và delta sau S cho đến khi generation mới được publish và không còn cần phục hồi. Không được xóa input ngay sau khi đã đọc xong nếu:

- Reader cũ vẫn đang dùng segment.
- Merge có thể cần restart.
- Backup chưa bao gồm generation mới.
- Consumer hoặc replica còn cần replay.
- Manifest mới chưa được force/publish theo policy.

Có thể dùng reference count, lease, generation pinning hoặc retention theo thời gian để giữ input. Chỉ xóa sau khi manifest mới hợp lệ, reader cũ đã rời generation và backup policy cho phép.

## 21. Nhiều partition hoặc nhiều nguồn delta

Nếu dữ liệu chia partition, baseline có thể là vector:

~~~text
S = {
  partition-0: 1200,
  partition-1: 875,
  partition-2: 991
}
~~~

Delta được replay theo sequence riêng của từng partition. Nếu một transaction thay đổi nhiều partition, cần transaction coordinator hoặc commit metadata để xác định tất cả thay đổi đã commit cùng nhau. Không tự sắp xếp sequence của partition khác nhau thành một thứ tự toàn cục.

Nếu merge đọc nhiều nguồn delta, phải xác định thứ tự hợp nhất theo protocol. Có thể dùng global sequence, transaction timestamp đã được điều phối hoặc causal metadata. Timestamp tự phát từ các máy khác nhau không đủ để chứng minh thứ tự commit.

## 22. Ví dụ pseudocode cho merge có delta

Đoạn mã dưới đây minh họa protocol ở mức orchestration. Các hàm I/O và khóa được trừu tượng hóa; triển khai thật cần dùng lock file ổn định, FileChannel.force, checksum và manifest atomic replace theo provider.

~~~java
MergeResult mergeWhileWritersContinue() throws IOException {
    Baseline baseline;

    // Barrier ngắn: chốt S và bảo đảm mọi commit sau S được capture.
    try (WriterBarrier ignored = writerCoordinator.beginCapture()) {
        baseline = storage.pinCommittedBaseline();
        deltaLog.startCaptureAfter(baseline.sequence());
    }

    Path output = mergeBaselineToTemporaryGeneration(baseline);
    long applied = baseline.sequence();

    // Catch up khi writer vẫn hoạt động.
    while (deltaLog.backlogAfter(applied) > CUTOVER_THRESHOLD) {
        DeltaBatch batch = deltaLog.readCommittedAfter(applied, BATCH_SIZE);
        applyIdempotently(output, batch);
        forceAndCheckpoint(output, batch.lastSequence());
        applied = batch.lastSequence();
    }

    // Barrier cuối: không để commit lọt giữa drain và publish.
    try (WriterBarrier ignored = writerCoordinator.beginCutover()) {
        long finalSequence = storage.lastCommittedSequence();

        DeltaBatch tail = deltaLog.readCommittedRange(
                applied + 1, finalSequence);
        applyIdempotently(output, tail);
        forceAndValidate(output, finalSequence);

        Manifest next = buildManifest(output, finalSequence);
        publishManifestAtomically(next);
        writerCoordinator.switchToPublishedGeneration(next);
    }

    return MergeResult.published(output);
}
~~~

Pseudocode giả định delta log giữ đủ dữ liệu và sequence liên tục trong một log. Nếu batch rỗng, cần xử lý applied + 1 an toàn khi sequence đã đạt Long.MAX_VALUE. Nếu có transaction nhiều record, readCommittedRange phải trả các transaction hoàn chỉnh, không cắt giữa transaction. Nếu publish manifest thất bại, writer coordinator phải hủy cutover và tiếp tục dùng generation cũ theo một trạng thái đã xác định.

## 23. Kiểm thử thay đổi phát sinh trong merge

Kiểm thử cần điều khiển thời điểm writer commit so với các giai đoạn merge:

| Tình huống | Điều cần xác minh |
|---|---|
| Không có writer trong lúc merge | Output tương đương baseline |
| Writer cập nhật key đã có sau S | Delta ghi đè phiên bản baseline theo quy tắc |
| Writer thêm key mới sau S | Output chứa key mới |
| Writer xóa key sau S | Tombstone ngăn record cũ xuất hiện lại |
| Cùng key được cập nhật nhiều lần | Output phản ánh thứ tự commit hoặc merge function |
| Writer commit khi merge build | Delta được capture đầy đủ |
| Writer commit trong catch-up | Batch tiếp theo nhận record mới |
| Writer gửi request đồng thời cutover | Commit được drain trước publish hoặc chờ sang generation mới |
| Crash khi replay delta | Replay lại không tạo duplicate/side effect |
| Crash trước publish | Manifest cũ vẫn là nguồn hiện hành |
| Crash sau publish, trước cleanup | Manifest mới hợp lệ; input cũ còn để cleanup sau |
| Delta backlog vượt ngưỡng | Backpressure/catch-up hoạt động, không bỏ record |
| Transaction nhiều record | Không publish transaction một phần |
| Hai partition | Watermark và replay theo đúng partition/transaction protocol |

Nên dùng barrier/latch trong test để đặt writer vào đúng thời điểm thay vì dựa vào Thread.sleep(). Sau merge, so sánh output với mô hình tham chiếu được tạo bằng cách replay toàn bộ commit log từ đầu đến F.

## 24. Kiểm thử crash và durability

Process kill có thể kiểm tra merge output bị dở, checkpoint và recovery logic, nhưng không mô phỏng OS crash hoặc mất nguồn. Nếu yêu cầu bao gồm các failure model đó, cần kiểm thử trên VM/filesystem và thiết bị phù hợp.

Các điểm cần tiêm lỗi:

- Sau khi chốt S nhưng trước khi bắt đầu build.
- Trong lúc ghi output segment.
- Sau khi output force nhưng trước checkpoint.
- Sau khi replay delta nhưng trước checkpoint delta.
- Sau khi drain F nhưng trước khi publish manifest.
- Sau khi publish manifest nhưng trước khi resume writer.
- Sau khi resume writer nhưng trước khi cleanup generation cũ.

Sau mỗi lần restart, xác minh manifest là nguồn sự thật, không có sequence đã commit bị mất, delta không bị áp dụng sai thứ tự và generation cũ chỉ bị xóa khi không còn cần thiết.

## 25. Quan sát và vận hành

Các metric nên theo dõi:

- Sequence baseline S.
- Sequence mới nhất đã commit.
- Sequence mới nhất đã áp dụng vào output.
- Delta lag và kích thước backlog.
- Tốc độ tạo delta so với tốc độ replay.
- Thời gian build baseline.
- Thời gian catch-up.
- Thời gian giữ cutover barrier.
- Số record được merge, bỏ phiên bản cũ và giữ tombstone.
- Generation hiện hành và generation đang được reader pin.
- Số lần merge restart hoặc rebuild lại.

Nếu delta lag tăng liên tục, merge không bắt kịp write rate. Nếu cutover kéo dài, có thể cần catch-up thêm vòng trước barrier, giảm batch ghi trong giai đoạn cuối hoặc chia nhỏ partition. Không giảm tính đúng đắn bằng cách bỏ qua delta để đạt thời gian cutover.

Không log payload nhạy cảm. Sequence, generation, transaction ID, offset và loại lỗi thường đủ để truy vết.

## 26. Checklist thiết kế

Trước khi chạy merge trong lúc writer vẫn hoạt động, hãy xác nhận:

- Baseline được chốt tại sequence/offset đã commit.
- Transaction không bị cắt giữa baseline và delta.
- Input generation được pin trong toàn bộ quá trình merge.
- Mọi commit sau S được ghi vào delta bền vững.
- Không có dual-write thiếu transaction protocol.
- Delta được replay theo đúng thứ tự và idempotent.
- Conflict cùng key có quy tắc rõ ràng.
- Tombstone được giữ đủ lâu để ngăn resurrection.
- Delta checkpoint không đi trước output đã force.
- Backlog được đo và có chính sách catch-up/backpressure.
- Cutover barrier chặn commit mới trong lúc drain cuối.
- Manifest chỉ publish sau khi output đến final sequence F và đã validate.
- Writer chuyển sang generation mới không có khoảng trống ghi.
- Reader pin một generation nhất quán.
- Input cũ được giữ đến khi reader/backup/recovery không còn cần.
- Recovery xử lý được crash trước và sau publish.
- Có test writer xen kẽ merge, crash và transaction nhiều record.

Merge snapshot trong khi dữ liệu vẫn thay đổi cần một baseline có watermark rõ ràng và một đường delta bền vững cho mọi commit sau baseline. Merge tạo output từ baseline, replay delta theo thứ tự, rồi dùng cutover barrier để drain đến sequence cuối trước khi publish manifest. Idempotency, transaction marker, tombstone và generation pinning bảo vệ các trường hợp retry, delete, reader đồng thời và crash. Khi protocol xác định chính xác điểm bắt đầu, điểm kết thúc và nguồn sự thật ở mỗi giai đoạn, ứng dụng có thể hợp nhất dữ liệu mà vẫn tiếp tục nhận cập nhật và không làm mất thay đổi đã commit.
