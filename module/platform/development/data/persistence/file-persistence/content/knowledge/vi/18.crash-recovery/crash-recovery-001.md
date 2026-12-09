# Xác định các trạng thái có thể có sau mỗi điểm gián đoạn

## 1. Vì sao phải lập bản đồ trạng thái sau sự cố?

Một thao tác lưu trữ thường gồm nhiều bước: chuẩn bị dữ liệu, ghi byte, đồng bộ nội dung, đổi tên tệp, cập nhật manifest, xóa dữ liệu cũ và xác nhận cho caller. Nếu tiến trình dừng giữa các bước, filesystem có thể còn lại một trạng thái trung gian.

Ví dụ khi thay thế snapshot:

~~~text
snapshot cũ
    |
    v
ghi snapshot mới vào tệp tạm
    |
    v
force tệp tạm
    |
    v
atomic move sang tên chính thức
    |
    v
cập nhật manifest
    |
    v
xác nhận hoàn tất
~~~

Nếu crash ở mỗi mũi tên, tập tệp còn lại và ý nghĩa của chúng khác nhau. Một tệp có thể đã được ghi đủ nhưng chưa được công bố. Một tên tệp có thể đã đổi nhưng metadata thư mục chưa được đồng bộ. Một thao tác có thể đã bền vững nhưng caller chưa nhận được phản hồi.

**Crash-state analysis** là việc liệt kê trạng thái có thể tồn tại sau mỗi điểm gián đoạn, xác định trạng thái nào hợp lệ, trạng thái nào chưa rõ và quy tắc phục hồi tương ứng. Mục tiêu là để ứng dụng không đoán mò, không xác nhận dữ liệu chưa bền vững và không xóa bản dữ liệu cuối cùng còn có thể phục hồi.

## 2. Phân biệt process crash, OS crash và mất điện

Không phải mọi sự cố đều có cùng tác động:

| Loại gián đoạn | Điều gì dừng | Điều gì có thể còn |
| --- | --- | --- |
| Exception trong ứng dụng | Một thao tác hoặc luồng thất bại | Process, page cache và các channel khác vẫn hoạt động |
| Process crash/kill | Toàn bộ JVM kết thúc | Kernel và page cache của OS thường vẫn chạy |
| OS crash/kernel panic | Hệ điều hành dừng đột ngột | Chỉ dữ liệu đã được lưu bền vững mới có cơ hội tồn tại |
| Mất điện/reset thiết bị | CPU, RAM và cache volatile mất nguồn | Dữ liệu đã xuống vùng lưu trữ bền vững theo hợp đồng thiết bị |
| Lỗi thiết bị/filesystem | Một phần lưu trữ không truy cập được hoặc hỏng | Có thể cần backup hoặc bản sao độc lập |

Sau process crash, dữ liệu đã được kernel nhận có thể vẫn được ghi xuống đĩa sau đó. Điều này không có nghĩa ứng dụng đã có bảo đảm durability. Sau mất điện, dữ liệu chỉ nằm trong RAM hoặc cache volatile có thể biến mất.

Vì vậy, một test kill JVM không chứng minh khả năng sống sót sau power loss. Cần thử nghiệm riêng trên filesystem, thiết bị và cấu hình cache mục tiêu.

## 3. Năm trạng thái cần phân biệt

Khi phân tích một thao tác, hãy ghi nhận ít nhất năm trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Prepared | Dữ liệu đã được tính toán và sẵn sàng ghi |
| Written | Các lời gọi write đã tiêu thụ hết buffer; byte đã được chuyển cho OS/provider |
| Forced | force/sync đã trả về thành công theo hợp đồng của API và nền tảng |
| Published | Tên hoặc pointer chính thức đã trỏ tới generation mới |
| Acknowledged | Caller đã nhận phản hồi thành công |

Các trạng thái này không tự động đồng nghĩa với nhau. Ví dụ, một snapshot có thể đã Written và Forced nhưng chưa Published vì manifest vẫn trỏ tới generation cũ. Một record có thể đã Forced nhưng caller bị mất kết nối trước khi nhận Acknowledged.

Khi có crash, phải xác định trạng thái cao nhất có thể chứng minh được. Không suy ra Published chỉ vì tệp mới tồn tại, và không suy ra Durable chỉ vì đọc lại thấy dữ liệu trước khi reboot.

## 4. Phạm vi của write, force và atomic move

Các thao tác Java thường gặp có vai trò khác nhau:

- FileChannel.write() ghi một phần hoặc toàn bộ byte từ ByteBuffer; caller phải lặp khi buffer còn dữ liệu.
- FileChannel.force(false) yêu cầu đồng bộ nội dung tệp; metadata không được yêu cầu đồng bộ đầy đủ như force(true).
- FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata tệp theo khả năng provider.
- Files.move(..., ATOMIC_MOVE) yêu cầu đổi tên/di chuyển nguyên tử nếu provider hỗ trợ.
- Atomic move không tự thay thế force của tệp và không tự đồng bộ metadata thư mục.
- close() giải phóng tài nguyên, không phải hợp đồng thay thế force().

Với tệp log append, kích thước tệp quyết định EOF và vị trí append sau recovery; vì vậy nhiều thiết kế chọn force(true) khi xác nhận durable record. Nếu chỉ dùng force(false), cần chứng minh metadata kích thước đã được bảo đảm bằng cơ chế khác phù hợp với hợp đồng.

Java SE không cung cấp cách đồng bộ thư mục portable cho mọi filesystem. Nếu yêu cầu durability bao gồm entry tên tệp sau create, rename hoặc delete, cần cơ chế nền tảng đã được kiểm thử.

## 5. Ma trận trạng thái tổng quát

Bảng sau mô tả các điểm gián đoạn phổ biến khi tạo một generation mới:

| Điểm gián đoạn | Trạng thái có thể quan sát | Recovery mặc định |
| --- | --- | --- |
| Trước khi tạo tệp tạm | Chỉ có generation cũ | Tiếp tục dùng generation cũ |
| Sau create, trước write | Tệp tạm rỗng | Bỏ qua hoặc dọn orphan sau khi lấy khóa |
| Trong lúc write | Tệp tạm có thể thiếu byte | Không publish; xác minh rồi dọn |
| Sau write, trước force | Byte đã chuyển cho OS nhưng chưa có xác nhận durability | Không coi là committed |
| Sau force, trước publish | Tệp tạm hoàn chỉnh theo kiểm tra, generation cũ vẫn chính thức | Dùng generation cũ; temp là ứng viên orphan |
| Trong lúc atomic move | Tên cũ hoặc mới theo tính nguyên tử của provider | Kiểm tra tên và nội dung; không đoán |
| Sau move, trước sync thư mục | Tên mới nhìn thấy khi đang chạy; durability của namespace phụ thuộc nền tảng | Sau reboot, quét và xác minh |
| Sau publish, trước ack | Generation mới có thể đã commit nhưng caller chưa biết | Dùng commit ID/idempotency để xử lý retry |
| Sau ack | Caller đã nhận thành công | Recovery phải giữ trạng thái đã xác nhận theo hợp đồng durability |

Bảng là mô hình suy luận, không phải lời hứa rằng mọi filesystem có cùng hành vi. Hãy xác minh semantics của provider mục tiêu.

## 6. Crash khi append một record vào log

Giả sử record có header, sequence, payload length, payload, checksum và commit marker. Writer ghi record vào EOF theo thứ tự.

~~~text
EOF cũ
  |
  v
Header
  |
  v
Payload
  |
  v
Checksum
  |
  v
Commit marker
  |
  v
force(true)
  |
  v
ACK caller
~~~

Các trạng thái:

| Điểm crash | Byte có thể còn | Ý nghĩa |
| --- | --- | --- |
| Trước write | Không có record mới | EOF cũ vẫn hợp lệ |
| Trong header | Một phần header ở cuối | Tail incomplete |
| Trong payload | Header có thể đủ, payload thiếu | Tail incomplete theo length |
| Trong checksum/marker | Payload có thể đủ, trailer thiếu | Record chưa hợp lệ |
| Sau marker, trước force | Record có thể đọc được nhưng chưa được xác nhận durable | Trạng thái commit chưa chắc chắn sau power loss |
| Trong force | Kết quả durability chưa được caller xác nhận | Recovery phải scan |
| Sau force, trước ACK | Record đã được force nhưng caller chưa nhận phản hồi | Retry có thể tạo duplicate nếu không idempotent |
| Sau ACK | Record được xác nhận theo hợp đồng commit | Phải phục hồi được sau loại sự cố mà hợp đồng cam kết |

Reader chỉ chấp nhận record khi toàn bộ framing, length, checksum và marker hợp lệ. Không dùng riêng marker để kết luận dữ liệu bền vững.

## 7. Phục hồi tail chưa hoàn chỉnh của log

Sau khi lấy khóa writer độc quyền, scanner đọc log tuần tự và tìm offset cuối của record hợp lệ.

Có ba kết quả quan trọng:

- EOF đúng tại ranh giới record: log có thể hoàn chỉnh.
- EOF xuất hiện giữa header/payload/trailer của record cuối: tail có thể bị cắt cụt.
- Record đủ chiều dài nhưng checksum, magic, version hoặc sequence sai: đây là corruption hoặc lỗi định dạng cần điều tra.

Chỉ tail incomplete ở cuối tệp mới có thể được cân nhắc truncate tự động theo chính sách đã định. Không tìm magic tiếp theo trong payload để bỏ qua vùng hỏng, vì payload có thể chứa mọi chuỗi byte.

Pseudocode phục hồi:

~~~java
ScanResult result = scanner.scan(logChannel);

if (result.isValid()) {
    // EOF nằm đúng ranh giới record hợp lệ.
} else if (result.isIncompleteTail()) {
    // Chỉ làm dưới exclusive store lock, sau khi writer đã dừng.
    logChannel.truncate(result.lastValidOffset());
    logChannel.force(true);
} else {
    throw new IOException("Log corruption tại offset "
            + result.errorOffset());
}
~~~

Không truncate một log đang được writer sử dụng. Một reader trực tuyến có thể tạm thời thấy EOF giữa record khi writer chưa ghi xong; đó không phải bằng chứng crash.

## 8. Lỗi force và trạng thái commit không rõ

Nếu writeFully() hoàn tất nhưng force() ném IOException, ứng dụng không được gửi ACK durable. Có thể dữ liệu đã được ghi một phần, toàn bộ hoặc chưa xuống thiết bị; kết quả không được xác nhận.

Quy trình an toàn:

1. Đánh dấu writer/store cần recovery.
2. Ngừng append mới để tránh nối dữ liệu sau một tail chưa rõ.
3. Giữ khóa độc quyền.
4. Scan log từ ranh giới đã biết.
5. Xác minh record cuối bằng length, checksum, marker và sequence.
6. Nếu là tail incomplete, truncate theo chính sách rồi force lại.
7. Nếu record hoàn chỉnh, xác định commit theo durable sequence/checkpoint và idempotency.
8. Chỉ tiếp tục writer sau khi trạng thái được xác lập.

Không retry bằng cách append lại cùng record ở EOF trước khi scan. Nếu lần ghi trước thực ra đã hoàn chỉnh, retry mù có thể tạo duplicate.

## 9. Crash khi tạo snapshot bằng tệp tạm

Snapshot mới nên được ghi vào tên generation riêng, không ghi đè trực tiếp snapshot hiện hành.

~~~text
snapshot-0007.dat     <- generation đang dùng
.snapshot-0008.tmp    <- generation đang tạo
~~~

| Điểm crash | Trạng thái có thể có | Recovery |
| --- | --- | --- |
| Trước create temp | Chỉ generation 7 | Dùng generation 7 |
| Sau create temp | Temp rỗng | Bỏ qua temp |
| Trong serialize/write | Temp thiếu byte | Không nạp như snapshot hợp lệ |
| Sau write, trước force | Temp có thể đủ byte nhưng chưa durable | Không công bố |
| Sau force, trước rename | Temp đã được force; generation 7 vẫn chính thức | Dùng 7, kiểm tra 8 như orphan |
| Sau rename sang tên generation | Generation 8 có tên chính thức | Chưa coi là hiện hành nếu manifest chưa trỏ tới |
| Sau manifest publish | Generation 8 được chọn nếu manifest hợp lệ | Xác minh snapshot rồi replay log sau sequence S |

Snapshot phải chứa lastAppliedSequence. Nếu snapshot generation 8 chứa trạng thái đến sequence S, recovery chỉ replay các record sau S.

## 10. Crash khi cập nhật manifest

Manifest/pointer xác định generation nào được xem là hiện hành. Nó phải được ghi theo quy trình riêng:

1. Tạo manifest tạm.
2. Ghi đầy đủ fields và checksum.
3. Force manifest tạm.
4. Atomic move để công bố manifest.
5. Đồng bộ thư mục nếu durability yêu cầu và nền tảng hỗ trợ.
6. Chỉ sau đó mới xác nhận publication.

Trạng thái khi crash:

| Điểm crash | Manifest hiện hành | Hành động |
| --- | --- | --- |
| Trước ghi temp | Manifest cũ | Dùng manifest cũ |
| Trong ghi temp | Temp có thể thiếu byte | Bỏ temp, giữ manifest cũ |
| Sau force temp, trước move | Temp hoàn chỉnh, manifest cũ | Dùng manifest cũ |
| Trong atomic move | Tên cũ hoặc mới theo provider | Đọc lại, xác minh checksum và target |
| Sau move, trước directory sync | Manifest mới nhìn thấy nhưng namespace durability chưa chắc | Kiểm tra sau reboot |
| Sau directory sync | Manifest mới đã được yêu cầu đồng bộ | Nạp generation được trỏ tới |
| Sau publish, trước ACK | Manifest có thể đã commit | Caller retry cần idempotency |

Không chọn snapshot bằng timestamp mới nhất nếu manifest là nguồn commit. Tệp generation mới chưa được manifest tham chiếu chỉ là orphan, không tự động là snapshot hiện hành.

## 11. Crash giữa snapshot và manifest

Snapshot và manifest là hai đối tượng tệp riêng, nên cần một thứ tự commit:

~~~text
Ghi snapshot generation mới
          |
          v
force snapshot
          |
          v
publish snapshot name
          |
          v
sync thư mục (nếu cần)
          |
          v
Ghi manifest tạm trỏ generation mới
          |
          v
force manifest
          |
          v
publish manifest
          |
          v
sync thư mục (nếu cần)
          |
          v
ACK snapshot commit
~~~

Hai trường hợp thường gặp:

- Crash sau khi snapshot được publish nhưng trước manifest: manifest cũ vẫn quyết định generation hiện hành; snapshot mới là orphan có thể xác minh hoặc dọn sau.
- Crash sau khi manifest mới được publish: recovery đọc manifest, xác minh snapshot được trỏ tới và replay log sau sequence snapshot.

Không cập nhật manifest trước khi snapshot đã được ghi, force và xác minh. Nếu manifest trỏ đến snapshot thiếu byte, recovery có thể mất đường phục hồi.

## 12. Crash khi rollover segment

Rollover thường gồm ghi footer, force, rename segment cũ, tạo segment mới và ghi header.

~~~text
segment-0042.open
    |
    v
Ghi footer/seal
    |
    v
force(true)
    |
    v
rename thành segment-0042.log
    |
    v
sync directory nếu cần
    |
    v
CREATE_NEW segment-0043.open
    |
    v
Ghi header + force(true)
    |
    v
sync directory nếu cần
    |
    v
tiếp tục append
~~~

| Điểm crash | Dấu vết có thể còn | Recovery |
| --- | --- | --- |
| Trong footer | .open có footer dở | Scan record và tail; không coi sealed |
| Sau force footer, trước rename | .open có footer hợp lệ | Xác minh rồi hoàn tất rename |
| Sau rename, trước directory sync | .log có thể hiện diện | Scan tên, footer và sequence sau khởi động |
| Sau rename, trước tạo segment mới | Có .log, chưa có .open | Tạo ID kế tiếp sau recovery |
| Trong header mới | .open mới thiếu header | Không append; quarantine hoặc tái tạo theo quy tắc |
| Sau force header, trước directory sync | Header được force, tên có thể chưa bền | Quét lại thư mục |
| Sau khi mở segment mới | Có .log cũ và .open mới | Kiểm tra sequence rồi tiếp tục |

Không xóa hoặc thay thế lock file trong rollover. Khóa phải nằm trên tệp riêng, ổn định; không khóa trực tiếp segment sẽ bị rename.

## 13. Crash trong merge/compaction

Merge đọc input và ghi output mới. Input phải được giữ cho đến khi output được xác minh và publication hoàn tất.

~~~text
input A + input B
       |
       v
ghi .output.tmp
       |
       v
force output
       |
       v
verify checksum/sequence
       |
       v
publish output generation
       |
       v
update manifest
       |
       v
chờ reader nhả input
       |
       v
xóa input theo retention
~~~

| Điểm crash | Trạng thái | Recovery |
| --- | --- | --- |
| Trước merge | Chỉ input | Dùng input |
| Trong output write | Output temp dở | Giữ input; bỏ hoặc quarantine temp |
| Sau write, trước force | Output chưa được xác nhận durable | Không publish |
| Sau force, trước verify | Output có thể bền nhưng chưa được chấp nhận | Verify lại |
| Sau verify, trước manifest | Output orphan; manifest cũ còn hiệu lực | Dùng input; có thể tiếp tục publish sau kiểm tra |
| Sau manifest publish, trước xóa input | Cả input và output tồn tại | Dùng output; input là dữ liệu dư cần giữ cho reader/backup |
| Trong xóa input | Một phần input đã xóa | Kiểm tra manifest và tập input còn lại; không rollback bằng cách đoán |
| Sau xóa input | Output là nguồn chính | Xác minh output và metadata |

Nếu manifest mới đã commit nhưng input cũ chưa xóa, đây thường là trạng thái an toàn nhưng tốn dung lượng. Ngược lại, xóa input trước khi manifest/output được commit có thể làm mất dữ liệu.

## 14. Crash trong retention và xóa dữ liệu cũ

Xóa tệp cũng là một thay đổi trạng thái cần thứ tự rõ. Nếu manifest là nguồn sự thật, quy trình thường là:

1. Xác minh snapshot/checkpoint mới đã commit.
2. Tạo manifest mới không còn tham chiếu các segment hết hạn.
3. Force và publish manifest mới.
4. Đồng bộ thư mục nếu yêu cầu durability cần.
5. Chờ reader/backup nhả các tệp cũ.
6. Xóa các segment cũ.
7. Đồng bộ thư mục sau delete nếu cần.

Nếu crash sau bước 3 nhưng trước bước 6, các tệp cũ còn sót là orphan; có thể dọn sau. Nếu xóa tệp trước bước 3, manifest cũ có thể trỏ đến tệp đã mất.

Không xóa segment chỉ dựa vào tuổi. Phải xác minh snapshot/checkpoint đủ để replay và các reader/backup không còn phụ thuộc segment đó.

## 15. Crash trong backup và restore

Backup thường gồm đọc dữ liệu nguồn, copy sang đích, xác minh và công bố bộ backup.

| Điểm crash | Trạng thái | Recovery |
| --- | --- | --- |
| Trước copy | Không có backup mới | Giữ backup cũ |
| Trong copy | Tệp backup thiếu byte | Đánh dấu incomplete, không publish |
| Sau copy, trước verify | Tệp có thể đủ byte nhưng chưa xác minh | Chạy checksum/manifest verification |
| Sau verify, trước manifest backup | Bộ file chưa được công bố | Giữ làm orphan hoặc dọn |
| Sau manifest backup | Backup generation được công bố | Có thể dùng sau khi kiểm tra restore |
| Trong restore | Thư mục đích có thể chứa dữ liệu một phần | Restore vào thư mục staging, không trộn với live store |
| Sau restore, trước switch | Staging đã đủ nhưng chưa active | Live store cũ vẫn hoạt động |
| Sau switch, trước xác minh cuối | Đích mới đã được chọn nhưng chưa xác nhận sẵn sàng | Chạy validation trước khi nhận ghi |

Một backup chỉ được coi là tốt khi có thể restore và replay. Copy thành công không chứng minh bộ backup nhất quán nếu các tệp nguồn được sao chép ở những thời điểm logic khác nhau.

## 16. Crash khi cập nhật nhiều tệp liên quan

Một giao dịch có thể tạo nhiều tệp: state, index, metadata và manifest. Nếu công bố từng tệp riêng, crash có thể để lại generation pha trộn.

Ví dụ:

~~~text
state.dat       generation 12
index.dat       generation 11
manifest        generation 12
~~~

Mỗi tệp riêng lẻ có thể hợp lệ nhưng tổng thể không nhất quán.

Cách tổ chức an toàn hơn:

- Ghi tất cả thành phần vào thư mục/generation bất biến mới.
- Ghi generation ID và sequence vào metadata từng thành phần.
- Force và xác minh từng tệp.
- Công bố một manifest/pointer duy nhất sau cùng.
- Reader chỉ nạp các thành phần cùng generation mà manifest chỉ định.

Nếu crash trước pointer commit, generation mới là orphan. Nếu crash sau pointer commit, recovery xác minh mọi thành phần của generation đó. Không cập nhật pointer nếu một tệp thành phần chưa hoàn chỉnh.

## 17. Khóa và trạng thái sau process crash

FileLock phối hợp các process cùng tuân thủ giao thức. Khi process chết và các file handle được OS đóng, khóa thường được giải phóng theo cơ chế nền tảng. Nhưng tệp lock trên đĩa vẫn có thể tồn tại.

Do đó:

- Sự tồn tại của store.lock không chứng minh có process đang giữ khóa.
- PID được ghi trong lock file chỉ là metadata chẩn đoán, không phải quyền sở hữu.
- Recovery phải lấy được FileLock độc quyền trước khi sửa log, truncate tail hoặc cập nhật manifest.
- Không xóa lock file để biểu thị unlock.
- Mọi writer phải dùng cùng lock path và thứ tự lấy khóa.

Trong cùng JVM, dùng ReentrantLock dùng chung trước FileLock để tránh OverlappingFileLockException giữa các thread. Sau khi lấy khóa, recovery mới được phép thay đổi trạng thái trên đĩa.

## 18. ACK bị mất và retry tạo bản ghi trùng

Một tình huống phổ biến:

~~~text
Client gửi command
      |
      v
Server append record
      |
      v
force() thành công
      |
      v
Process crash trước khi gửi ACK
      |
      v
Client timeout và gửi lại command
~~~

Record đầu đã durable nhưng client không biết. Nếu server xử lý retry như command mới, dữ liệu có thể bị áp dụng hai lần.

Cần có idempotency key hoặc request ID được lưu trong record. Khi retry, server tra cứu ID đã commit và trả lại kết quả cũ thay vì append một thao tác nghiệp vụ mới.

Không thể giải quyết tình huống này chỉ bằng cách đặt ACK ngay sau write. ACK phải theo durability policy, còn retry phải có tính idempotent.

## 19. Thuật toán recovery tổng quát

Một quy trình khởi động lại có thể gồm:

1. Mở store lock và lấy khóa độc quyền.
2. Đọc manifest/checkpoint có checksum và version hợp lệ.
3. Liệt kê snapshot/segment theo ID hoặc generation, không dựa riêng timestamp.
4. Xác minh snapshot được manifest tham chiếu.
5. Scan log/segment từ ranh giới snapshot đến committed tail.
6. Phân biệt EOF hợp lệ, tail incomplete và corruption.
7. Kiểm tra sequence liên tục, không trùng hoặc đi lùi.
8. Phân loại tệp tạm, orphan, generation mới chưa publish và dữ liệu cũ chưa xóa.
9. Chỉ truncate tail incomplete nếu chính sách cho phép và đang giữ khóa độc quyền.
10. Không tự động bỏ qua checksum sai hoặc manifest trỏ đến dữ liệu thiếu.
11. Dựng lại index/manifest nếu chúng được định nghĩa là cache có thể tái tạo.
12. Ghi và force metadata recovery nếu cần.
13. Xác minh trạng thái sau recovery.
14. Mở writer và cho phép traffic sau khi kho nhất quán.

Recovery nên có thể chạy lại nhiều lần. Nếu process lại crash giữa recovery, lần khởi động tiếp theo phải nhận diện được các bước đã hoàn tất và tiếp tục mà không làm mất dữ liệu.

## 20. Phân loại kết quả recovery

Nên trả về trạng thái rõ ràng thay vì chỉ true/false:

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| CLEAN | Không phát hiện trạng thái dở dang | Cho phép mở writer |
| RECOVERED_TAIL | Đã xử lý tail incomplete theo policy | Ghi metric và tiếp tục |
| ORPHANS_FOUND | Có temp/generation chưa được publish | Giữ hoặc dọn sau khi xác minh |
| FALLBACK_USED | Phải dùng snapshot/manifest generation cũ | Cảnh báo và kiểm tra retention |
| CORRUPTION | Checksum/sequence/format không hợp lệ | Dừng ghi, giữ bằng chứng, phục hồi từ backup |
| INSUFFICIENT_SPACE | Không đủ dung lượng để recovery/replace | Không xóa nguồn; giải phóng hoặc mở rộng storage |
| LOCK_UNAVAILABLE | Chưa lấy được quyền recovery độc quyền | Chờ hoặc báo kho đang được sử dụng |

Không biến CORRUPTION thành CLEAN bằng cách bỏ qua record lỗi. Nếu không thể xác định trạng thái hợp lệ, giữ kho ở chế độ không cho ghi và yêu cầu xử lý có kiểm soát.

## 21. Fault injection tại từng điểm gián đoạn

Một bài test crash recovery tốt cần chủ động dừng process tại các ranh giới đã định:

- Sau khi tạo tệp tạm.
- Sau khi ghi header.
- Sau một phần payload.
- Sau checksum/commit marker.
- Sau writeFully nhưng trước force.
- Sau force nhưng trước rename.
- Sau atomic move nhưng trước directory sync.
- Sau publish manifest nhưng trước ACK.
- Sau manifest mới nhưng trước delete input.
- Trong lúc truncate tail.
- Trong lúc restore backup.

Có thể thêm hook trong test để process ghi một marker ra kênh điều khiển rồi chờ test harness kill process. Marker test chỉ dùng để đồng bộ kịch bản; nó không phải dữ liệu commit của kho.

Sau mỗi lần kill:

1. Khởi động recovery trên cùng thư mục dữ liệu.
2. Kiểm tra record/snapshot đã ACK trước crash vẫn tồn tại.
3. Kiểm tra record chưa ACK được xử lý theo commit policy.
4. Kiểm tra không có sequence trùng hoặc thiếu ngoài quy tắc.
5. Kiểm tra recovery có thể chạy lại nếu bị kill lần nữa.

Kill process không mô phỏng mất điện. Power-loss test cần VM/device reset hoặc môi trường fault-injection ở tầng lưu trữ.

## 22. Invariant cần kiểm tra sau recovery

Một kho dữ liệu chỉ nên được mở cho writer khi các invariant chính được thỏa mãn:

- Manifest trỏ tới generation tồn tại và có checksum hợp lệ.
- Snapshot có lastAppliedSequence hợp lệ.
- Log bắt đầu replay đúng từ sequence kế tiếp.
- Mọi record được chấp nhận có framing và checksum hợp lệ.
- Không có hai segment cùng ID hoặc hai active segment trái quy tắc.
- Segment sealed có footer hợp lệ.
- Không có manifest trỏ tới input đã bị retention xóa.
- Index và state thuộc cùng generation hoặc index có thể rebuild.
- Durable sequence không vượt quá sequence đã xác minh.
- Các request đã ACK không bị mất theo loại sự cố mà hệ thống cam kết chịu được.

Nếu một invariant không thỏa, recovery phải báo trạng thái lỗi cụ thể thay vì tự sửa theo phỏng đoán.

## 23. Quan sát và chẩn đoán

Các metric và log nên giúp biết recovery dừng ở đâu:

| Metric/log | Mục đích |
| --- | --- |
| recovery_started_total | Số lần recovery được chạy |
| recovery_duration_ms | Thời gian phục hồi |
| recovery_last_valid_offset | Offset cuối hợp lệ của log |
| recovery_last_valid_sequence | Sequence cuối đã xác minh |
| recovery_truncated_bytes | Byte tail bị truncate theo policy |
| recovery_orphan_files | Số tệp tạm/orphan được phát hiện |
| recovery_fallback_generation | Generation cũ được dùng |
| recovery_corruption_offset | Vị trí corruption |
| recovery_lock_wait_ms | Thời gian chờ khóa |
| recovery_failure_total | Số lần recovery thất bại |

Log chẩn đoán nên ghi operation ID, segment/generation ID, sequence và offset. Tránh ghi payload nhạy cảm hoặc toàn bộ dữ liệu nghiệp vụ vào log vận hành.

## 24. Checklist thiết kế crash recovery

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã liệt kê từng điểm write/force/move/delete chưa? | Có crash-state matrix |
| Đã phân biệt process crash và power loss chưa? | Test và cam kết riêng |
| Record có framing và checksum không? | Scan nhận biết record hoàn chỉnh |
| Tail incomplete khác corruption thế nào? | Chỉ truncate theo policy rõ |
| ACK được gửi sau mốc nào? | Khớp durability contract |
| Retry có idempotency key không? | Không tạo duplicate sau ACK loss |
| Snapshot có sequence không? | Replay bắt đầu đúng ranh giới |
| Manifest được publish theo thứ tự nào? | Không trỏ tới generation chưa sẵn sàng |
| Atomic move có được hỗ trợ không? | Provider đã được kiểm thử |
| Directory metadata được xử lý không? | Có cơ chế nền tảng khi cần |
| Input cũ được giữ đến khi nào? | Không xóa trước publish hoặc reader release |
| Recovery có exclusive lock không? | Không sửa dữ liệu khi writer đang hoạt động |
| Orphan được phân loại thế nào? | Không tự chọn theo timestamp |
| Recovery có idempotent không? | Có thể chạy lại sau crash |
| Đã fault-inject từng điểm chưa? | Có bằng chứng phục hồi |
| Đã thử power loss chưa? | Đúng môi trường và thiết bị mục tiêu |

Crash recovery đáng tin cậy bắt đầu bằng việc biết chính xác mỗi thao tác đã đi đến bước nào khi bị gián đoạn. Hãy phân biệt byte đã ghi, byte đã force, generation đã publish và thao tác đã được ACK; sau đó dùng framing, checksum, sequence, manifest và khóa độc quyền để xác minh trạng thái trước khi sửa. Khi recovery phân loại được tail incomplete, orphan, fallback và corruption, hệ thống có thể tiếp tục từ dữ liệu hợp lệ mà không vô tình công bố hoặc xóa mất trạng thái cần thiết.
