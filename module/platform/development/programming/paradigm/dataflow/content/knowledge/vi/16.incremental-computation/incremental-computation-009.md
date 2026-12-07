# Kết quả tạm thời, tiến độ và xác định khi nào có thể chốt

## 1. Vì sao cần phân biệt kết quả tạm thời và kết quả cuối?

Trong **Dataflow Programming**, dữ liệu thường đến theo từng phần. Một pipeline có thể nhận hàng nghìn event mỗi giây, cập nhật state sau mỗi event và phát kết quả cho dashboard trước khi toàn bộ dữ liệu của một khoảng thời gian đã đến. Khả năng cập nhật kết quả khi có thêm dữ liệu là cốt lõi của **incremental computation** (tính toán gia tăng).

Một kết quả được phát sớm có ích vì người dùng nhìn thấy xu hướng và hệ thống phản hồi nhanh. Nhưng kết quả đó có thể thay đổi khi event đến muộn, một nhánh upstream hoàn tất, một phép join tìm được bản ghi còn thiếu hoặc một phép tính được sửa lại. Nếu downstream xem mọi output là kết quả cuối cùng, nó có thể gửi thông báo sai, ghi sổ hai lần hoặc đóng báo cáo quá sớm.

Ví dụ pipeline tính doanh thu theo cửa sổ 5 phút. Lúc 10:05, luồng đơn hàng đã tiến đến cuối cửa sổ nhưng luồng thanh toán vẫn còn event có event time 10:03 đang trên đường tới. Dashboard có thể hiển thị doanh thu tạm tính; báo cáo đối soát chỉ nên chốt khi hợp đồng tiến độ của các input cho phép kết luận không còn dữ liệu hợp lệ trong cửa sổ, các phép tính liên quan đã hoàn tất và output đã được commit bền vững.

Bài này thuộc chương **Tính toán gia tăng** của module **DATAFLOW_PROGRAMMING**. Ta sẽ học cách phát kết quả tạm thời, biểu diễn tiến độ, xử lý cập nhật và correction, theo dõi watermark/frontier, và xác định thời điểm một kết quả có thể được chốt.

Sau bài học, bạn có thể:

1. Phân biệt provisional result, on-time result và final result.
2. Giải thích cách delta input làm thay đổi kết quả gia tăng.
3. Chọn cách phát output dạng snapshot, delta, upsert hoặc retract.
4. Đo tiến độ theo offset, watermark, task đang chạy, state và sink commit.
5. Xác định khi nào một window hoặc một graph đã đủ điều kiện hoàn tất.
6. Phân biệt watermark tiến với checkpoint thành công và với graph đã kết thúc.
7. Thiết kế sink idempotent để nhận nhiều phiên bản kết quả mà không tạo side effect trùng.
8. Kiểm thử late event, correction, source completion và recovery.

## 2. Tính toán gia tăng: cập nhật kết quả bằng phần thay đổi

Trong tính toán batch truyền thống, chương trình có thể đợi toàn bộ input rồi tính kết quả một lần. Trong tính toán gia tăng, operator giữ state và cập nhật kết quả khi nhận thêm dữ liệu.

Ví dụ tính tổng và số lượng:

\[
sum_{n+1}=sum_n+\Delta sum
\]

\[
count_{n+1}=count_n+\Delta count
\]

\[
average_{n+1}=\frac{sum_{n+1}}{count_{n+1}}
\]

Khi một event mới có giá trị 12 đến, operator không cần đọc lại mọi event trước đó. Nó có thể cộng 12 vào tổng, tăng số lượng một và tính lại trung bình.

### 2.1. Ví dụ kết quả thay đổi theo từng event

Giả sử một cửa sổ nhận ba giá trị 10, 20 và 30:

| Thời điểm nhận | Số mẫu | Tổng tạm tính | Trung bình tạm tính |
|---|---:|---:|---:|
| Sau event 10 | 1 | 10 | 10 |
| Sau event 20 | 2 | 30 | 15 |
| Sau event 30 | 3 | 60 | 20 |

Mỗi dòng là một phiên bản của cùng một kết quả logic. Dashboard có thể cập nhật giá trị hiện tại sau từng event, nhưng hệ thống cần giữ thông tin rằng phiên bản đó vẫn có thể thay đổi.

### 2.2. Delta không nhất thiết chỉ là dữ liệu mới

Delta có thể là:

- **Insert:** thêm một record mới.
- **Update:** thay đổi giá trị của một record đã biết.
- **Delete:** loại một record khỏi kết quả.
- **Retraction:** rút lại một kết quả hoặc một đóng góp đã phát trước đó.
- **Correction:** phát phần điều chỉnh để sửa kết quả đã tính.

Ví dụ event có giá trị 20 bị sửa thành 25. Nếu aggregate đang giữ tổng, delta có thể là `-20 + 25`, không phải cộng thêm 25. Với phép đếm, correction có thể không làm thay đổi count; với average, cả tổng và số lượng đều phải được cập nhật đúng.

### 2.3. Không phải mọi phép tính đều dễ cập nhật gia tăng

| Phép tính | Cách cập nhật | Lưu ý |
|---|---|---|
| Sum | Cộng delta | Hỗ trợ cả delta âm nếu có correction |
| Count | Tăng/giảm số lượng | Cần định nghĩa duplicate |
| Average | Giữ sum và count | Không thể chỉ lấy trung bình các trung bình nếu trọng số khác nhau |
| Min/Max | Giữ cấu trúc hỗ trợ truy vấn cực trị | Xóa giá trị cực trị có thể cần tìm lại |
| Distinct count | Giữ tập/đếm tham chiếu | State có thể lớn |
| Join | Giữ record chờ ghép theo key | Cần retention và xử lý late counterpart |
| Top-K | Giữ cấu trúc xếp hạng | Update/delete có thể làm phần tử mới lọt vào top |

Thiết kế incremental operator phải nêu rõ state cần giữ và cách xử lý khi dữ liệu cũ bị sửa hoặc xóa. Nếu không có đủ state, hệ thống có thể phải recompute một phần hoặc toàn bộ phạm vi.

## 3. Kết quả tạm thời và hợp đồng output

Một output sớm nên mang metadata về mức độ hoàn tất. Downstream cần biết nó đang nhận một bản xem trước, một bản cập nhật hay một kết quả đã chốt.

### 3.1. Các trạng thái kết quả

| Trạng thái | Ý nghĩa | Có thể thay đổi tiếp? |
|---|---|---|
| PROVISIONAL | Kết quả tạm tính từ dữ liệu đã nhận đến lúc phát | Có |
| ON_TIME | Watermark đã qua mốc event time chính của phạm vi | Có thể còn late update trong allowed lateness |
| CORRECTED | Một phiên bản trước đã được điều chỉnh | Có thể tiếp tục được sửa |
| FINAL | Hết thời hạn nhận dữ liệu theo hợp đồng và phép tính đã hoàn tất | Không theo hợp đồng thông thường |
| FAILED / INCOMPLETE | Không thể chốt do thiếu input hoặc lỗi xử lý | Cần retry, bổ sung dữ liệu hoặc công bố thiếu |

Tên trạng thái cụ thể tùy ứng dụng. Điều quan trọng là consumer có thể phân biệt mức độ hoàn tất và hành động phù hợp.

### 3.2. Output phải xác định danh tính của kết quả

Một message kết quả nên có những trường như:

| Trường | Mục đích |
|---|---|
| `resultKey` | Xác định kết quả logic, ví dụ window + group key |
| `revision` | Phiên bản tăng đơn điệu của kết quả |
| `status` | PROVISIONAL, CORRECTED hoặc FINAL |
| `value` | Nội dung kết quả |
| `eventTimeRange` | Phạm vi thời gian nghiệp vụ |
| `asOfWatermark` | Mốc event-time đã được xử lý |
| `runId` / `epoch` | Nhận diện lần chạy hoặc epoch |
| `updatedAt` | Thời điểm phát output |
| `sourceCompleteness` | Trạng thái input liên quan nếu cần |

`updatedAt` không thay thế `asOfWatermark`. Một kết quả vừa được phát lúc 10:10 có thể chỉ chứa dữ liệu event time đến 10:02.

### 3.3. Ba kiểu phát kết quả

**Accumulating snapshot:** mỗi lần phát là toàn bộ giá trị hiện tại. Sink có thể upsert theo `resultKey` và chỉ nhận revision mới hơn.

**Delta output:** mỗi lần phát chỉ mang phần thay đổi, ví dụ tổng tăng thêm 12 hoặc một record được thêm. Consumer phải áp dụng delta đúng thứ tự và có khả năng deduplicate.

**Retracting output:** khi kết quả trước không còn đúng, operator phát một retraction để rút kết quả cũ rồi phát kết quả mới. Cách này hữu ích cho join, distinct hoặc aggregate có correction.

| Kiểu output | Ưu điểm | Yêu cầu với consumer |
|---|---|---|
| Snapshot | Dễ hiển thị giá trị hiện tại | Upsert theo key và revision |
| Delta | Payload nhỏ, phù hợp luồng thay đổi lớn | Áp dụng đúng thứ tự, deduplicate |
| Retract + add | Biểu diễn rõ thay đổi của kết quả đã phát | Hỗ trợ retract và xử lý atomic/đúng thứ tự |

Không gửi một chuỗi snapshot vào sink append-only rồi để consumer tự đoán bản nào là cuối. Hãy định nghĩa rõ revision và cách thay thế phiên bản cũ.

## 4. Trigger phát kết quả tạm thời

Operator có thể phát output theo nhiều trigger. Trigger quyết định **khi nào phát**, còn watermark/frontier và hợp đồng nguồn quyết định **đã đủ điều kiện chốt hay chưa**.

| Trigger | Khi phát | Mục tiêu |
|---|---|---|
| Mỗi event | Sau mỗi lần cập nhật state | Độ trễ thấp |
| Count-based | Sau N event | Giảm số lần output |
| Processing-time | Theo chu kỳ thời gian thực | Dashboard cập nhật định kỳ |
| Event-time / watermark | Khi watermark qua mốc | Phát kết quả theo tiến độ dữ liệu |
| End-of-input | Khi nguồn hữu hạn báo kết thúc | Chốt batch hoặc partition |
| Checkpoint | Khi snapshot nhất quán được tạo | Khôi phục và phát trạng thái có thể phục hồi |
| External/manual | Khi người vận hành yêu cầu | Backfill hoặc đối soát |

### 4.1. Trigger không phải bằng chứng finality

Một timer processing-time có thể phát snapshot mỗi 10 giây, nhưng không chứng minh event time của 10 giây trước đã hoàn tất. Một checkpoint thành công chứng minh state/offset được lưu theo checkpoint protocol, không tự chứng minh không còn event hợp lệ đến muộn.

Tương tự, `CompletableFuture` hoàn tất cho biết một task đã trả kết quả. `CompletableFuture.allOf` chỉ cho biết tất cả future thuộc tập đã biết hoàn tất; nó không thể tự chứng minh một stream vô hạn đã kết thúc. Với Reactive Streams, demand thể hiện subscriber có thể nhận bao nhiêu phần tử, không phải event-time completeness.

### 4.2. Phát tạm thời có thể điều chỉnh tần suất

Nếu mỗi event đều tạo một snapshot đầy đủ, sink có thể bị quá tải. Có thể:
- Gom nhiều delta rồi phát theo count.
- Phát theo processing-time interval.
- Chỉ phát khi giá trị thay đổi đủ lớn.
- Phát bản preview theo watermark và bản correction khi late event đến.
- Dùng sampling cho dashboard, nhưng giữ đầy đủ dữ liệu trong log.

Đừng bỏ delta có ý nghĩa nghiệp vụ chỉ để giảm số output. Nếu coalesce, cần bảo đảm snapshot cuối cùng vẫn phản ánh mọi thay đổi được chấp nhận.

## 5. Tiến độ được đo như thế nào?

Tiến độ của graph không chỉ là số record đã xử lý. Cần theo dõi nhiều mốc khác nhau:

1. **Source progress:** nguồn đã phát/đọc đến offset hoặc sequence nào?
2. **Event-time progress:** watermark/frontier đã tiến đến mốc nào?
3. **Operator progress:** task nào đang chờ, đang chạy hoặc đã hoàn thành?
4. **State progress:** state nào đã được cập nhật và snapshot ở epoch nào?
5. **Output progress:** sink đã nhận/commit revision nào?
6. **Checkpoint progress:** input position và operator state đã được lưu nhất quán đến đâu?

Một graph có thể xử lý 99% record nhưng vẫn chưa thể chốt nếu 1% còn lại chứa event có thể thay đổi kết quả. Ngược lại, graph có thể không nhận thêm record trong vài phút nhưng đã đủ điều kiện chốt một cửa sổ nếu nguồn có watermark hợp lệ.

### 5.1. Offset, watermark và checkpoint trả lời các câu hỏi khác nhau

| Tín hiệu | Trả lời | Không tự chứng minh |
|---|---|---|
| Offset/sequence | Đã đọc đến vị trí nào trong nguồn? | Không còn event-time cũ hơn |
| Watermark | Nguồn/graph cam kết tiến đến event-time nào? | Output đã commit bền vững |
| Task completion | Task đã xử lý xong chưa? | Không còn task mới được tạo |
| Checkpoint | State và input position đã lưu nhất quán chưa? | Nguồn đã hoàn tất |
| Sink commit | Output đã được lưu theo durability contract chưa? | Không còn correction tương lai |
| End-of-input | Nguồn hữu hạn đã kết thúc chưa? | Toàn graph đã drain hết task in-flight |

Theo dõi các tín hiệu riêng biệt giúp xác định đang chờ dữ liệu, chờ tính toán, chờ commit hay chờ xác nhận hoàn tất.

## 6. Watermark và frontier: xác định tiến độ event time

Với một luồng event có thứ tự thời gian, watermark \(W\) thường được hiểu là mốc mà trước đó runtime có thể xem dữ liệu đã đến đủ theo giả định của nguồn. Nếu operator nhận nhiều input active, watermark đầu ra thường bị giới hạn bởi input chậm nhất:

\[
W_{out}=\min(W_1,W_2,\ldots,W_n)
\]

Ví dụ A đã tiến đến 10:20, B đến 10:12, output watermark của phép join thường chỉ có thể tiến đến 10:12. Input B có thể vẫn phát event thuộc cửa sổ trước 10:12.

### 6.1. Watermark là cam kết theo hợp đồng

Watermark không phải chứng minh toán học rằng sẽ không bao giờ có event cũ hơn. Nó dựa trên đặc tính nguồn, watermark generator, heartbeat, out-of-orderness bound hoặc quy tắc runtime.

Nếu nguồn vi phạm cam kết và gửi event cũ, hệ thống phải có late-event policy: nhận trong allowed lateness, phát correction, route sang side output hoặc drop có metric.

### 6.2. Frontier trong graph phân tán

Với graph đơn giản chỉ có một trục event time, có thể biểu diễn tiến độ bằng một watermark. Trong graph phân tán phức tạp, tiến độ có thể có nhiều chiều như partition, epoch hoặc logical timestamp. Khi các timestamp không so sánh được hoàn toàn, runtime có thể dùng **frontier** gồm một tập mốc tối thiểu không thể so sánh với nhau (antichain).

Ý nghĩa trực quan: một timestamp chỉ được xem là đã hoàn tất khi frontier đã tiến qua nó theo quan hệ thứ tự của hệ thống. Vì vậy, không phải lúc nào cũng có thể rút toàn bộ tiến độ graph thành một phần trăm hoặc một timestamp duy nhất.

### 6.3. Input idle và completed

Một input idle có thể hoạt động lại; input completed đã kết thúc theo hợp đồng. Runtime có thể loại input idle khỏi watermark aggregation theo chính sách, nhưng phải chuẩn bị xử lý event muộn khi input resume. Input completed có thể được xem là không còn đóng góp dữ liệu mới.

Không được coi một input là completed chỉ vì không có record trong một khoảng thời gian. Cần end-of-input hoặc tín hiệu hoàn tất rõ ràng.

## 7. Khi nào một window có thể chốt?

Giả sử cửa sổ event time là:

\[
[T,T+\Delta)
\]

Gọi `windowEnd = T + Δ`. Nếu engine dùng watermark và allowed lateness \(L\), có thể mô hình hóa:

- **On-time firing:** watermark đã qua `windowEnd`.
- **Finalization/cleanup:** watermark đã qua `windowEnd + L`.

Trong ví dụ đơn giản, dùng điều kiện \(W \geq windowEnd\) để phát kết quả on-time và \(W \geq windowEnd+L\) để chốt. Một số engine dùng điều kiện so sánh nghiêm ngặt hoặc có trigger/cleanup semantics riêng; cần theo tài liệu của runtime.

### 7.1. Bốn điều kiện trước khi chốt

Một kết quả window có thể chốt khi:

1. **Completeness:** watermark/frontier đã vượt qua mốc kết thúc cộng allowed lateness theo hợp đồng input.
2. **Computation:** mọi event đã được chấp nhận trong phạm vi đó đã đi qua operator và state transition liên quan.
3. **Consistency:** state, revision và output được xác định tại cùng một ranh giới nhất quán.
4. **Durability:** sink đã commit phiên bản FINAL theo hợp đồng lưu trữ.

Watermark đạt ngưỡng nhưng task đang xử lý vẫn chưa xong thì chưa thể tuyên bố output đã sẵn sàng. Output đã được tính nhưng sink chưa commit thì chưa thể tuyên bố kết quả đã lưu bền vững.

### 7.2. Ví dụ timeline

Cửa sổ `[10:00, 10:05)`, allowed lateness 2 phút:

| Thời điểm | Sự kiện/tiến độ | Trạng thái phù hợp |
|---|---|---|
| 10:01 | Nhận event đầu tiên | PROVISIONAL |
| 10:03 | Nhận thêm event | PROVISIONAL revision mới |
| Watermark 10:05 | Qua cuối cửa sổ | ON_TIME, vẫn có thể correction |
| 10:06 | Event có event time 10:04 đến muộn | CORRECTED |
| Watermark 10:07 | Qua cuối cửa sổ + lateness | Có thể FINALIZE |
| Sau sink commit | Revision FINAL được lưu | FINAL |

Bảng này minh họa hợp đồng đơn giản; thời điểm firing/cleanup cụ thể tùy engine. Nếu một nguồn còn active nhưng watermark đứng ở 10:02, cửa sổ không thể chốt chỉ vì processing clock đã là 10:07.

### 7.3. Window rỗng

Nếu cần phát kết quả cho cả cửa sổ không có event, operator phải biết phạm vi thời gian cần tạo window và có chính sách phát giá trị rỗng (ví dụ count 0). Một map chỉ được tạo khi event đầu tiên đến sẽ không tự sinh các cửa sổ rỗng. Điều này quan trọng với báo cáo theo phút/giờ, nơi thiếu một hàng có thể bị hiểu nhầm là hệ thống chưa xử lý xong.

## 8. Khi nào toàn graph có thể chốt?

Một window có thể final trong khi graph vẫn tiếp tục xử lý các window sau. Một graph batch hữu hạn chỉ hoàn tất khi mọi nguồn đã kết thúc và toàn bộ công việc phát sinh từ input đã được xử lý.

Với graph hữu hạn, điều kiện chốt tổng thể thường gồm:

- Tất cả source đã báo end-of-input hoặc có manifest/range hoàn chỉnh.
- Không còn message hoặc task in-flight có thể tạo thêm output cho phạm vi.
- Các operator đã flush buffer, state và timer cần thiết.
- Mọi output cuối đã được commit theo hợp đồng sink.
- Checkpoint/manifest cuối đã ghi nhận vị trí và kết quả hoàn tất nếu cần recovery/audit.

### 8.1. Queue rỗng không đồng nghĩa graph đã kết thúc

Một thời điểm tất cả queue nhìn thấy đều rỗng vẫn chưa đủ để kết luận graph đã quiescent. Một worker có thể đang chạy task và sẽ phát message mới; một request async có thể đang chờ I/O; một callback có thể đưa thêm event vào graph.

Trong hệ phân tán, cần cơ chế theo dõi công việc đang bay, barrier/epoch, credit hoặc termination detection phù hợp. Điều kiện hoàn tất phải bao gồm cả message đang truyền và task có thể sinh thêm công việc.

### 8.2. Stream vô hạn không có finality toàn cục

Một stream liên tục không có end-of-input toàn cục. Tuy vậy, từng window, từng partition hoặc từng key có thể chốt khi frontier tiến qua phạm vi tương ứng. Vì vậy, hãy phân biệt:
- Finality của một window.
- Finality của một partition/range.
- Finality của một batch/run.
- Kết thúc toàn graph.

Một dashboard realtime có thể hiển thị provisional value cho window hiện tại và final value cho các window cũ hơn.

## 9. Checkpoint, commit và finality

Checkpoint lưu trạng thái để khôi phục sau lỗi. Nó có thể ghi nhận source offset, operator state và tiến độ output tại một epoch nhất quán. Nhưng checkpoint không đồng nghĩa nguồn đã hoàn tất hoặc watermark đã vượt qua mọi cửa sổ.

### 9.1. Ba khái niệm cần tách biệt

| Khái niệm | Mục tiêu | Điều kiện |
|---|---|---|
| Checkpoint complete | Có thể khôi phục state/offset nhất quán | Barrier/snapshot protocol hoàn tất |
| Output committed | Sink đã lưu output theo durability contract | Transaction/ack/commit thành công |
| Result final | Không còn update hợp lệ theo input contract | Frontier, lateness và computation đã hoàn tất |

Một kết quả có thể FINAL về mặt logic nhưng chưa được commit vào sink. Một checkpoint có thể thành công trong khi các window hiện tại vẫn provisional.

### 9.2. Commit output và checkpoint nhất quán

Nếu sink ghi output trước rồi checkpoint chưa commit, restart có thể xử lý lại input và ghi output trùng. Nếu checkpoint tiến trước output bền vững, restart có thể bỏ qua record mà output chưa tồn tại.

Có thể dùng transaction hỗ trợ source/sink, idempotent upsert theo `resultKey + revision`, hoặc transactional outbox. Cần định nghĩa rõ thứ tự:
1. Tính state/revision mới.
2. Ghi output hoặc outbox bền vững.
3. Commit checkpoint/offset theo protocol.
4. Khôi phục phải nhận diện được revision đã ghi để không lặp side effect.

### 9.3. Checkpoint không thay thế progress frontier

Checkpoint trả lời “khôi phục từ state nào?”. Frontier/watermark trả lời “còn dữ liệu nào có thể đến trước mốc nào?”. Hai tín hiệu bổ sung nhau và phải được quan sát riêng.

## 10. Xử lý correction, retraction và sink

Khi một event muộn làm thay đổi kết quả đã phát, operator cần một cách biểu diễn correction mà sink hiểu được.

### 10.1. Upsert theo result key và revision

Với snapshot output, có thể dùng khóa ổn định như:

```text
resultKey = (windowStart, groupKey)
revision = 4
status = CORRECTED
value = { count: 125, sum: 8230.50 }
```

Sink chỉ áp dụng revision lớn hơn revision hiện có. Cách này giúp chống message đến trễ hoặc retry lặp lại. Nếu sink nhận revision 3 sau revision 4, nó bỏ qua revision cũ.

### 10.2. Retract và add

Một số phép tính không thể biểu diễn correction bằng snapshot đơn giản. Operator có thể phát:
- Retract kết quả trước.
- Add kết quả thay thế.

Consumer phải xử lý hai thao tác theo một giao dịch hoặc một thứ tự có thể phục hồi. Nếu chỉ retract mà crash trước add, kết quả biến mất; nếu add trước retract, kết quả có thể bị tính hai lần trong khoảng chuyển tiếp.

### 10.3. Idempotency và duplicate

Một event có thể được gửi lại do retry hoặc replay. Dùng event ID hoặc idempotency key để tránh áp dụng cùng logical update nhiều lần. Với delta output, dedup theo message ID/revision; với snapshot, upsert theo key và revision thường dễ vận hành hơn.

Đừng dedup chỉ bằng payload hash nếu hai event nghiệp vụ độc lập có cùng payload. ID phải phản ánh danh tính của event theo contract nguồn.

### 10.4. Side effect không thể tự retract

Một dashboard có thể thay giá trị hiển thị, nhưng email đã gửi hoặc khoản tiền đã chuyển không thể “xóa” bằng cách phát lại snapshot mới. Với side effect không đảo ngược:
- Chờ finality trước khi thực hiện hành động.
- Gửi thông báo có nhãn provisional nếu nghiệp vụ chấp nhận.
- Dùng compensation workflow nếu cần sửa hành động đã thực hiện.
- Lưu revision và audit trail để giải thích correction.

## 11. Ví dụ Java 17: aggregate theo window và chốt theo watermark

Ví dụ sau giữ aggregate của cửa sổ 5 phút. Mỗi event mới tạo một snapshot provisional. Khi watermark vượt cuối cửa sổ, operator phát trạng thái on-time. Event đến trong allowed lateness có thể tạo correction. Khi watermark vượt cuối cửa sổ cộng allowed lateness, operator phát FINAL và dọn state.

Đây là mô hình học tập đơn luồng, dùng một watermark cho input và một sink in ra console. Runtime thật cần checkpoint bền vững, watermark theo partition/input, sink commit, backpressure và state recovery.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class IncrementalWindowDemo {
    private static final long WINDOW_SECONDS = Duration.ofMinutes(5).getSeconds();
    private static final Duration ALLOWED_LATENESS = Duration.ofMinutes(2);

    record ReadingEvent(String eventId, Instant eventTime, double value) {
        ReadingEvent {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(eventTime, "eventTime");

            if (eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is blank");
            }
            if (!Double.isFinite(value)) {
                throw new IllegalArgumentException("value must be finite");
            }
        }
    }

    static final class WindowState {
        final Instant start;
        final Instant end;
        long count;
        double sum;
        long revision;
        boolean onTimeEmitted;

        WindowState(Instant start) {
            this.start = start;
            this.end = start.plusSeconds(WINDOW_SECONDS);
        }

        void add(ReadingEvent event) {
            sum += event.value();
            count++;
        }

        double average() {
            return count == 0 ? 0.0 : sum / count;
        }
    }

    private final Map<Instant, WindowState> windows = new HashMap<>();
    private final Set<String> seenEventIds = new HashSet<>();
    private Instant watermark = Instant.MIN;

    void accept(ReadingEvent event) {
        if (!seenEventIds.add(event.eventId())) {
            System.out.println("DUPLICATE eventId=" + event.eventId());
            return;
        }

        Instant start = windowStart(event.eventTime());
        Instant end = start.plusSeconds(WINDOW_SECONDS);
        Instant finalBoundary = end.plus(ALLOWED_LATENESS);

        if (!watermark.isBefore(finalBoundary)) {
            System.out.println("LATE_SIDE_OUTPUT eventId=" + event.eventId()
                + " eventTime=" + event.eventTime());
            return;
        }

        WindowState state = windows.computeIfAbsent(start, WindowState::new);
        state.add(event);

        String status = watermark.isBefore(end)
            ? "PROVISIONAL"
            : "CORRECTED";

        emit(state, status);
    }

    void advanceWatermark(Instant nextWatermark) {
        Objects.requireNonNull(nextWatermark, "nextWatermark");
        if (nextWatermark.isBefore(watermark)) {
            throw new IllegalArgumentException("watermark must be monotonic");
        }
        watermark = nextWatermark;

        Iterator<Map.Entry<Instant, WindowState>> iterator =
            windows.entrySet().iterator();

        while (iterator.hasNext()) {
            WindowState state = iterator.next().getValue();

            if (!state.onTimeEmitted && !watermark.isBefore(state.end)) {
                state.onTimeEmitted = true;
                emit(state, "ON_TIME");
            }

            Instant finalBoundary = state.end.plus(ALLOWED_LATENESS);
            if (!watermark.isBefore(finalBoundary)) {
                emit(state, "FINAL");
                iterator.remove();
            }
        }
    }

    private static Instant windowStart(Instant eventTime) {
        long bucket = Math.floorDiv(
            eventTime.getEpochSecond(), WINDOW_SECONDS);
        return Instant.ofEpochSecond(bucket * WINDOW_SECONDS);
    }

    private static void emit(WindowState state, String status) {
        state.revision++;
        System.out.printf(
            "%s window=[%s,%s) revision=%d count=%d sum=%.2f average=%.2f%n",
            status,
            state.start,
            state.end,
            state.revision,
            state.count,
            state.sum,
            state.average()
        );
    }

    public static void main(String[] args) {
        IncrementalWindowDemo demo = new IncrementalWindowDemo();

        demo.accept(new ReadingEvent(
            "evt-1", Instant.parse("2026-12-06T10:01:00Z"), 10.0));
        demo.accept(new ReadingEvent(
            "evt-2", Instant.parse("2026-12-06T10:03:00Z"), 20.0));

        demo.advanceWatermark(Instant.parse("2026-12-06T10:05:00Z"));

        // This event belongs to the same window and is within allowed lateness.
        demo.accept(new ReadingEvent(
            "evt-3", Instant.parse("2026-12-06T10:04:00Z"), 30.0));

        demo.advanceWatermark(Instant.parse("2026-12-06T10:07:00Z"));

        // The window is final; this event is sent to the late side output.
        demo.accept(new ReadingEvent(
            "evt-4", Instant.parse("2026-12-06T10:04:30Z"), 40.0));
    }
}
```

Lưu thành **IncrementalWindowDemo.java**, biên dịch bằng **javac IncrementalWindowDemo.java** và chạy **java IncrementalWindowDemo** với JDK 17 trở lên.

### 11.1. Đọc kết quả và giới hạn của ví dụ

- Hai event đầu tạo hai phiên bản `PROVISIONAL` với revision tăng dần.
- Watermark 10:05 tạo output `ON_TIME`; cửa sổ vẫn mở cho late event trong allowed lateness.
- Event 10:04 đến sau đó làm aggregate thay đổi và phát `CORRECTED`.
- Watermark 10:07 vượt ranh giới 10:05 + 2 phút, operator phát `FINAL` rồi xóa state cửa sổ.
- Event đến sau khi cửa sổ final được chuyển sang `LATE_SIDE_OUTPUT`.
- Event ID được deduplicate trong bộ nhớ; production cần dedup state bền vững và retention phù hợp.
- `emit` chỉ in output. Sink production cần upsert theo window key/revision hoặc hỗ trợ retract; không được xem console output là durable commit.
- Ví dụ không tạo cửa sổ rỗng. Nếu báo cáo cần mọi bucket, cần sinh window từ lịch/phạm vi yêu cầu.
- Ví dụ dùng một watermark tổng hợp. Với nhiều input, watermark cần phản ánh frontier của mọi input liên quan.

### 11.2. Vì sao code không chốt chỉ bằng processing time?

`advanceWatermark` chỉ nhận mốc tiến độ event time. Không có timer nào tự nâng watermark theo đồng hồ máy. Nếu input chậm, watermark không tiến và cửa sổ vẫn mở. Đây là lựa chọn có chủ đích: thời gian thực trôi qua không chứng minh nguồn đã gửi hết event thuộc cửa sổ.

## 12. Đo lường tiến độ và finality

Một dashboard vận hành nên thể hiện riêng các lớp tiến độ:

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| `source_offset_lag` | Khoảng cách tới đầu nguồn/log | Consumer đọc chậm |
| `source_watermark` | Tiến độ event time của source | Input chậm hoặc watermark generator đứng |
| `operator_input_frontier` | Frontier từng input | Một input đang giữ operator |
| `operator_output_frontier` | Tiến độ đã phát downstream | Graph chưa thể chốt phạm vi |
| `pending_tasks` | Task đang chờ hoặc chạy | Scheduler/worker chưa hoàn tất |
| `inflight_messages` | Message đang truyền hoặc được xử lý | Graph chưa quiescent |
| `window_state_bytes` | Dung lượng state đang giữ | Window chưa cleanup |
| `provisional_results` | Số kết quả chưa final | Phạm vi còn mở |
| `late_events_total` | Event đến sau mốc on-time | Source disorder hoặc idle policy |
| `corrections_total` | Số lần sửa output đã phát | Sink cần hỗ trợ revision |
| `sink_commit_latency` | Thời gian commit output | Final result đang chờ durability |
| `checkpoint_duration` | Thời gian snapshot nhất quán | Recovery point có thể chậm |

Không gắn event ID hoặc user ID làm metric label có cardinality cao. Dùng log/tracing có kiểm soát để tra một kết quả cụ thể.

### 12.1. Đo thời gian từ provisional đến final

Một chỉ số hữu ích là `finalization_delay`:

\[
finalizationDelay=finalCommittedAt-firstProvisionalAt
\]

Chỉ số này cho biết người dùng phải chờ bao lâu từ bản xem trước đầu tiên đến bản đã chốt. Theo dõi p50/p95/p99 theo source, window size và workload giúp phát hiện input chậm hoặc allowed lateness quá lớn.

### 12.2. Theo dõi revision và correction

Với mỗi result key, có thể quan sát:
- Revision cuối cùng đã phát.
- Revision cuối cùng đã commit.
- Thời điểm provisional đầu tiên.
- Thời điểm on-time và final.
- Số correction/late event.
- Lý do chưa final: watermark, task pending, source chưa complete hay sink chưa commit.

Điều này giúp trả lời “vì sao chưa chốt?” thay vì chỉ hiển thị một nhãn `PENDING`.

## 13. Quy trình xác định một kết quả có thể chốt

### Bước 1 — Xác định phạm vi kết quả

Ghi rõ result key, window/range, group key, source/partition liên quan và phiên bản transform. Tránh câu hỏi mơ hồ như “toàn bộ dữ liệu đã xong chưa?” nếu chỉ cần chốt một window.

### Bước 2 — Xác minh hợp đồng input

Xác định nguồn hữu hạn hay vô hạn, retention, watermark guarantee, idle policy, late-event policy và nguồn nào là bắt buộc. Không dùng timeout tùy tiện để giả định input bắt buộc đã hoàn tất.

### Bước 3 — Kiểm tra frontier/watermark

Với window, xác minh frontier đã vượt qua end time và allowed lateness theo semantics runtime. Với graph nhiều chiều, kiểm tra mọi frontier liên quan thay vì chỉ một timestamp tổng.

### Bước 4 — Drain computation trong phạm vi

Đảm bảo mọi event đã được chấp nhận cho phạm vi đó đã qua operator, mọi join/state transition đã hoàn tất và không còn task in-flight có thể tạo correction.

### Bước 5 — Kiểm tra state và output revision

Đảm bảo state version/revision nhất quán, không có update đang chờ commit và mọi correction được áp dụng theo thứ tự.

### Bước 6 — Commit sink

Chờ sink xác nhận durable commit. Nếu sink bất đồng bộ, giữ trạng thái `FINALIZING` cho tới khi commit hoàn tất.

### Bước 7 — Ghi manifest/finality marker

Lưu phạm vi, source offsets/frontier, transform version, final revision, commit ID và thời điểm chốt. Metadata này hỗ trợ audit, replay và đối chiếu.

### Bước 8 — Dọn state theo chính sách

Chỉ xóa state khi không còn late update hợp lệ theo contract và recovery không cần snapshot đó nữa. Nếu cần audit, giữ manifest hoặc archive riêng.

## 14. Các lỗi thường gặp

**Gọi mọi output là final.** Dashboard có thể đang hiển thị snapshot provisional; consumer cần kiểm tra status/revision.

**Chốt theo processing clock.** Đồng hồ máy chạy qua cuối cửa sổ không chứng minh mọi input event-time đã hoàn tất.

**Dùng watermark như xác nhận sink commit.** Watermark là tiến độ dữ liệu; sink commit là durability.

**Dùng checkpoint làm dấu kết thúc nguồn.** Checkpoint có thể thành công trong lúc stream vẫn tiếp tục.

**Cho rằng queue rỗng là graph quiescent.** Task đang chạy hoặc message in-flight có thể tạo thêm công việc.

**Bỏ qua correction/retraction.** Late event có thể làm kết quả đã phát không còn đúng.

**Append mọi snapshot mà không có revision.** Consumer không biết bản nào thay thế bản nào và có thể đếm lặp.

**Dedup chỉ bằng payload.** Hai event hợp lệ có cùng payload có thể là hai nghiệp vụ khác nhau.

**Chốt window nhưng giữ side effect chưa kiểm soát.** Replay hoặc retry có thể gửi email/thanh toán lặp.

**Xóa state ngay khi on-time firing.** Nếu còn allowed lateness, operator sẽ không thể cập nhật kết quả.

**Không phân biệt input idle và completed.** Nguồn có thể hoạt động lại và gửi event lịch sử.

**Đo một phần trăm progress không có mẫu số.** Với stream vô hạn, không có tổng số record đã biết để tính phần trăm hoàn tất đáng tin cậy.

## 15. Kiểm thử kết quả tạm thời và finality

| Kịch bản | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Incremental update | Gửi event lần lượt | Revision và aggregate tăng đúng |
| Provisional output | Phát trước khi watermark qua end | Consumer nhận status tạm thời |
| On-time firing | Watermark qua end | Kết quả on-time được phát |
| Late correction | Event đến trong allowed lateness | Kết quả được cập nhật đúng |
| Finalization | Watermark qua end + lateness | State được chốt và cleanup |
| Too-late event | Event đến sau final boundary | Side output/drop policy hoạt động |
| Watermark stall | Một input không tiến | Kết quả không bị chốt sai |
| Multiple inputs | Một input nhanh, một input chậm | Frontier/min phản ánh input chậm |
| Sink failure | Tính xong nhưng commit lỗi | Không tuyên bố durable final |
| Crash sau sink write | Output đã ghi, checkpoint chưa commit | Retry không tạo duplicate |
| Crash trước sink write | Checkpoint chưa vượt output | Input được xử lý lại |
| Duplicate event | Cùng event ID gửi nhiều lần | Delta không bị cộng hai lần |
| Retraction | Sửa/xóa đóng góp cũ | Consumer áp dụng correction đúng |
| End-of-input | Tất cả nguồn hữu hạn kết thúc | Graph drain rồi mới chốt batch |
| In-flight task | Queue rỗng nhưng task còn chạy | Không báo quiescence quá sớm |

### 15.1. Invariant cần kiểm tra

- Revision của cùng result key tăng đơn điệu.
- Snapshot mới thay thế snapshot cũ theo revision.
- Delta cùng message ID không được áp dụng hai lần.
- Watermark/frontier không lùi theo contract.
- Không chốt trước khi qua allowed lateness.
- Không final khi còn computation có thể tạo correction.
- FINAL chỉ được công bố sau khi sink commit thành công.
- Checkpoint khớp source position, operator state và output progress.
- Graph batch chỉ hoàn tất sau end-of-input và drain in-flight work.
- Late event sau final được route theo chính sách đã công bố.

## 16. Bài thực hành: xây dashboard có kết quả tạm thời và kết quả chốt

### Bối cảnh

Một hệ thống theo dõi giao dịch nhận event từ `orders` và `payments`. Dashboard hiển thị tổng tiền theo cửa sổ 5 phút. Event thanh toán có thể đến muộn tối đa 2 phút theo hợp đồng nguồn. Đội tài chính cần một bản final để đối soát.

### Yêu cầu

Thiết kế pipeline có hai loại output:
- Dashboard preview cập nhật nhanh.
- Final aggregate chỉ phát sau khi dữ liệu trong phạm vi đã đủ điều kiện chốt.

Mỗi output có `resultKey`, `revision`, `status`, `value`, `asOfWatermark` và `transformVersion`.

### Các bước triển khai

1. Tạo aggregate state theo window và currency.
2. Cập nhật sum/count bằng delta khi event mới đến.
3. Phát provisional snapshot theo count hoặc processing-time trigger.
4. Tổng hợp watermark từ orders và payments.
5. Phát on-time result khi watermark qua window end.
6. Giữ state trong allowed lateness 2 phút.
7. Áp dụng late payment event bằng correction hoặc retract/add.
8. Phát final revision khi watermark qua end + lateness.
9. Upsert sink theo result key và revision; dedup theo event ID.
10. Chỉ đánh dấu final sau durable sink commit.
11. Kiểm thử source idle, watermark stall, duplicate, late event và sink failure.
12. Lưu manifest cuối gồm source frontier, transform version và commit ID.

### Tiêu chí nghiệm thu

- Dashboard nhận provisional output trước khi cửa sổ final.
- Hai input đều tham gia quyết định watermark.
- Input chậm không làm cửa sổ chốt sớm.
- Late event trong allowed lateness cập nhật aggregate.
- Event sau final boundary được xử lý theo side-output/drop policy.
- Revision cũ không ghi đè revision mới.
- Sink retry không tạo side effect trùng.
- Final marker chỉ xuất hiện sau commit.
- Có metric giải thích lý do kết quả còn provisional/finalizing.
- Batch hữu hạn chỉ báo hoàn tất sau end-of-input và drain graph.

## 17. Checklist trước khi chốt kết quả gia tăng

1. **Scope:** kết quả thuộc window, partition, key, batch hay toàn graph?
2. **Output contract:** snapshot, delta, upsert hay retract?
3. **Revision:** consumer xác định phiên bản mới nhất bằng cách nào?
4. **Input completeness:** nguồn nào bắt buộc và watermark/frontier nào liên quan?
5. **Late data:** allowed lateness và correction policy là gì?
6. **Progress:** offset, watermark, task, state, output và checkpoint có được theo dõi riêng?
7. **Quiescence:** có message/task in-flight nào còn tạo output không?
8. **Consistency:** state, revision và output có cùng một commit boundary không?
9. **Durability:** sink đã xác nhận commit cuối chưa?
10. **Idempotency:** retry/replay có thể tạo duplicate hoặc lặp side effect không?
11. **Cleanup:** state chỉ được xóa khi không còn update hợp lệ và recovery không cần nó?
12. **Audit:** có manifest chứa source frontier, transform version, revision và commit ID không?
13. **Unbounded input:** có chốt theo từng window/key thay vì chờ graph kết thúc vô hạn?
14. **Failure:** nếu sink hoặc checkpoint lỗi trong lúc finalizing, hệ thống tiếp tục từ đâu?

Kết quả tạm thời giúp pipeline phản hồi sớm, còn tiến độ và finality xác định khi nào kết quả đủ đáng tin để dùng cho nghiệp vụ. Watermark/frontier cho biết dữ liệu có thể còn đến đến đâu; computation progress cho biết các task liên quan đã xử lý xong chưa; sink commit cho biết kết quả đã được lưu bền vững chưa. Chỉ khi các điều kiện này cùng thỏa hợp đồng của phạm vi đang xét, hệ thống mới nên công bố kết quả FINAL. Với stream vô hạn, hãy chốt theo window, partition hoặc key; không chờ toàn graph kết thúc.
