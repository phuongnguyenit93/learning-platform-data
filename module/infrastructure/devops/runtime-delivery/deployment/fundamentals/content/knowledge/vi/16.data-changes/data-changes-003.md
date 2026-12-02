# Thêm thuộc tính hoặc cấu trúc mới trước khi mã bắt đầu sử dụng

Một thay đổi dữ liệu thường bắt đầu từ nhu cầu bổ sung một trường, bảng, loại bản ghi hoặc thuộc tính mới. Ví dụ, dịch vụ đơn hàng cần lưu hướng dẫn giao hàng; dịch vụ thanh toán cần lưu nhiều lần thử cho một giao dịch; một sự kiện cần thêm mã nguồn phát sinh. Nếu triển khai mã mới trước khi cấu trúc lưu trữ hoặc hợp đồng dữ liệu sẵn sàng, ứng dụng có thể truy vấn một cột chưa tồn tại, ghi vào bảng chưa được tạo hoặc gửi thông điệp mà consumer cũ không hiểu.

Cách an toàn là **mở rộng cấu trúc dữ liệu trước, sau đó mới triển khai mã sử dụng cấu trúc đó**. Đây là bước mở rộng (expand) trong chiến lược expand-and-contract. Cấu trúc mới được bổ sung theo cách vẫn tương thích với phiên bản ứng dụng đang chạy. Sau khi migration hoàn tất và được xác minh, phiên bản ứng dụng mới mới bắt đầu đọc hoặc ghi thuộc tính đó. Các bước làm cho thuộc tính bắt buộc và loại bỏ cấu trúc cũ được thực hiện sau, trong những lần thay đổi riêng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, thứ tự này đặc biệt quan trọng khi rolling deployment khiến phiên bản cũ và mới cùng hoạt động trong một khoảng thời gian. Database, message broker và các consumer có thể được dùng đồng thời bởi nhiều phiên bản. Vì vậy, một migration chỉ được coi là an toàn khi các phiên bản cần cùng tồn tại đều có thể làm việc với cấu trúc dữ liệu trong giai đoạn chuyển tiếp.

## 1. Vì sao phải bổ sung cấu trúc trước khi mã sử dụng?

Ứng dụng và cấu trúc dữ liệu có quan hệ phụ thuộc. Mã có thể tham chiếu tới cột, bảng, index, kiểu dữ liệu hoặc field trong message schema. Nếu cấu trúc chưa tồn tại, thao tác tương ứng sẽ thất bại.

Ví dụ, phiên bản mới của orders-api muốn lưu delivery_note vào bảng orders. Nếu code mới được rollout trước migration, request tạo đơn hàng có thể chạy câu lệnh INSERT hoặc UPDATE chứa delivery_note trong khi database chưa có cột này. Kết quả là lỗi truy vấn và giao dịch không hoàn tất.

Nếu migration được thực hiện trước theo cách tương thích:

- Phiên bản cũ vẫn tiếp tục đọc và ghi các cột hiện có.
- Cột mới tồn tại nhưng có thể để NULL hoặc chưa được sử dụng.
- Phiên bản mới được triển khai sau đó có thể bắt đầu ghi thuộc tính mới.
- Các instance cũ và mới có thể cùng truy cập database trong giai đoạn rolling update.

Việc bổ sung trước giúp tách thay đổi schema khỏi thay đổi code. Nó tạo một khoảng chuyển tiếp mà cấu trúc đã sẵn sàng nhưng hành vi mới chưa được kích hoạt.

## 2. Nguyên tắc mở rộng tương thích ngược

Một thay đổi được xem là tương thích trong giai đoạn chuyển tiếp khi các phiên bản ứng dụng đang được hỗ trợ có thể tiếp tục hoạt động với cấu trúc mới.

Các nguyên tắc thường dùng:

- Thêm cột mới dưới dạng nullable trước khi yêu cầu mọi bản ghi phải có giá trị.
- Thêm bảng mới mà không làm thay đổi ý nghĩa hoặc ràng buộc của bảng cũ.
- Bổ sung field tùy chọn vào message hoặc API schema theo quy tắc tương thích.
- Giữ nguyên tên, kiểu và ý nghĩa của các trường hiện có.
- Không xóa hoặc đổi tên trường đang được phiên bản cũ sử dụng.
- Không thay đổi constraint theo cách làm dữ liệu cũ hoặc code cũ không còn hợp lệ.
- Xác định rõ giá trị mặc định và hành vi khi trường mới chưa có dữ liệu.

Một migration bổ sung vẫn có thể gây gián đoạn nếu nó cần khóa bảng lâu, viết lại toàn bộ dữ liệu hoặc tạo index theo cách chặn thao tác ghi. Do đó, “chỉ thêm” không tự động có nghĩa là “không rủi ro”. Cần xem xét cách database engine thực hiện DDL, kích thước bảng và tải production.

## 3. Ma trận tương thích giữa schema và phiên bản ứng dụng

Trong rolling deployment, các instance không được thay cùng một thời điểm. Vì vậy, cần kiểm tra từng tổ hợp có thể xuất hiện.

| Phiên bản ứng dụng | Schema cũ | Schema đã mở rộng |
|---|---|---|
| Code cũ | Hoạt động trước thay đổi | Phải tiếp tục hoạt động |
| Code mới có dùng field mới | Có thể lỗi nếu triển khai sai thứ tự | Hoạt động sau khi migration hoàn tất |

Thứ tự an toàn là:

1. Database được mở rộng.
2. Xác minh cấu trúc mới đã sẵn sàng trên các database hoặc shard liên quan.
3. Triển khai code mới có thể sử dụng cấu trúc đó.
4. Theo dõi quá trình chuyển phiên bản và dữ liệu.

Tổ hợp code mới với schema cũ thường không được hỗ trợ nếu code đã truy cập field mới. Pipeline cần ngăn code mới được triển khai trước migration tương ứng.

Cũng cần xét phiên bản worker, cron job, consumer, báo cáo và công cụ quản trị. Một API có thể đã được cập nhật trong khi một batch job cũ vẫn đọc schema theo giả định trước đó.

## 4. Quy trình expand-and-contract

Expand-and-contract chia thay đổi phá vỡ tương thích thành nhiều giai đoạn nhỏ. Phần mở rộng tạo cấu trúc mới mà code cũ vẫn dùng được. Phần chuyển đổi cập nhật code và dữ liệu. Phần thu hẹp (contract) chỉ diễn ra khi không còn consumer nào cần cấu trúc cũ.

Một chu trình điển hình:

1. **Expand:** thêm cột, bảng, field hoặc cấu trúc mới theo cách tương thích.
2. **Deploy compatibility code:** triển khai code hiểu cấu trúc mới nhưng vẫn xử lý được trạng thái dữ liệu cũ.
3. **Backfill:** điền dữ liệu lịch sử nếu yêu cầu nghiệp vụ cần.
4. **Switch usage:** chuyển dần thao tác đọc hoặc ghi sang cấu trúc mới.
5. **Verify:** xác minh dữ liệu, consumer và workload đã chuyển đổi.
6. **Contract:** ở một lần phát hành sau, áp dụng constraint bắt buộc hoặc xóa cấu trúc cũ khi đã an toàn.

~~~mermaid
flowchart TD
    A["Đánh giá cấu trúc và consumer hiện tại"] --> B["Expand: thêm cấu trúc mới tương thích"]
    B --> C["Xác minh migration trên database đích"]
    C --> D["Deploy code có khả năng tương thích"]
    D --> E["Backfill dữ liệu nếu cần"]
    E --> F["Chuyển đọc/ghi sang cấu trúc mới"]
    F --> G["Xác minh mọi consumer đã chuyển"]
    G --> H["Contract ở lần phát hành riêng"]
~~~

Không nên gộp expand, backfill, chuyển đọc/ghi và contract vào một migration duy nhất. Khi mỗi bước có thể quan sát và dừng độc lập, nhóm dễ xác định nguyên nhân lỗi và khôi phục hơn.

## 5. Thiết kế thuộc tính mới trước khi tạo migration

Trước khi thêm một field, cần làm rõ ý nghĩa dữ liệu và cách nó được sử dụng. Một tên trường hợp lệ về cú pháp chưa đủ để bảo đảm dữ liệu đúng.

Cần xác định:

- Tên field và định nghĩa nghiệp vụ.
- Kiểu dữ liệu, độ dài, độ chính xác và đơn vị đo.
- Field có thể không có giá trị hay không.
- Giá trị mặc định có ý nghĩa nghiệp vụ hay chỉ là giá trị kỹ thuật.
- Ai là nguồn dữ liệu chuẩn (source of truth).
- Thành phần nào đọc và ghi field.
- Dữ liệu lịch sử có cần được backfill không.
- Field có chứa thông tin nhạy cảm hoặc dữ liệu cá nhân không.
- Cách kiểm tra hợp lệ và xử lý giá trị không hợp lệ.
- Thời điểm có thể chuyển field thành bắt buộc.

Ví dụ, trường delivery_note có thể là văn bản tùy chọn. Nếu người dùng không nhập hướng dẫn giao hàng, NULL có thể mang ý nghĩa “chưa cung cấp”. Không nên tự động thay NULL bằng chuỗi rỗng nếu hai trạng thái có ý nghĩa khác nhau đối với nghiệp vụ.

Với số tiền, thời gian, tọa độ hoặc đơn vị đo, cần xác định quy ước biểu diễn trước khi tạo field. Chẳng hạn, amount cần đi cùng currency; timestamp cần xác định múi giờ hoặc quy ước UTC. Thay đổi kiểu dữ liệu sau khi đã có nhiều consumer thường phức tạp hơn việc thiết kế đúng ngay từ đầu.

## 6. Thêm cột nullable trước khi bắt buộc có giá trị

Một cách phổ biến là thêm cột mới ở trạng thái nullable. Code cũ không cần cung cấp giá trị và các bản ghi hiện có vẫn hợp lệ.

Ví dụ minh họa:

~~~sql
ALTER TABLE orders
ADD COLUMN delivery_note TEXT NULL;
~~~

Câu lệnh trên chỉ minh họa ý tưởng. Cú pháp và tác động khóa phụ thuộc database engine và phiên bản. Trước khi chạy production, cần kiểm tra tài liệu của hệ quản trị đang dùng, kích thước bảng, thời gian DDL và khả năng ghi trong lúc migration.

Sau khi cột được tạo:

- Code cũ không tham chiếu tới cột mới vẫn có thể hoạt động.
- Code mới có thể đọc giá trị NULL và xử lý theo quy tắc đã định.
- Code mới có thể bắt đầu ghi giá trị khi người dùng cung cấp.
- Dữ liệu lịch sử vẫn giữ NULL cho tới khi có kế hoạch backfill.

Nếu field thực sự bắt buộc, chưa nên thêm NOT NULL ngay khi tạo cột trên bảng có dữ liệu. Hãy tạo cấu trúc tương thích, điền và xác minh dữ liệu trước, rồi mới thêm constraint ở bước sau.

### Vì sao NULL thường an toàn hơn default tùy tiện?

Một default có thể làm mọi bản ghi cũ nhận cùng một giá trị, dù giá trị đó không phản ánh sự thật. Ví dụ, đặt delivery_note thành “Không có” có thể khiến hệ thống không phân biệt được người dùng đã xác nhận không cần hướng dẫn với bản ghi chưa từng thu thập thông tin.

Nếu cần default cho các bản ghi mới, hãy xác định rõ default có ý nghĩa nghiệp vụ hay không. Cũng cần kiểm tra database engine có thực hiện rewrite bảng hoặc khóa dài khi thêm cột kèm default hay không.

## 7. Thêm bảng hoặc cấu trúc quan hệ mới

Không phải mọi thay đổi đều là thêm cột. Một nghiệp vụ mới có thể cần bảng riêng để lưu dữ liệu có vòng đời độc lập.

Ví dụ, một đơn hàng có thể có nhiều lần thử giao hàng. Thay vì thêm nhiều cột như attempt_1, attempt_2, attempt_3 vào bảng orders, nhóm có thể tạo bảng delivery_attempts.

~~~sql
CREATE TABLE delivery_attempts (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    attempted_at TIMESTAMP NOT NULL,
    status VARCHAR(32) NOT NULL
);
~~~

Ví dụ này chưa thể hiện toàn bộ index, khóa ngoại, kiểu sinh ID hoặc chiến lược partition cần thiết. Các chi tiết phải được xác định theo database và tải thực tế.

Khi thêm bảng mới:

- Bảng cũ vẫn tồn tại và tiếp tục được code cũ sử dụng.
- Bảng mới được tạo trước khi code mới ghi vào đó.
- Quy tắc liên kết với bản ghi cha cần rõ ràng.
- Index cần phục vụ các truy vấn dự kiến.
- Chính sách xóa, lưu trữ và retention cần được xác định.
- Quyền đọc/ghi của ứng dụng và migration role cần phù hợp.
- Consumer mới chỉ được kích hoạt sau khi bảng và các phụ thuộc đã sẵn sàng.

Nếu thêm foreign key trên bảng lớn, thao tác xác minh constraint có thể tốn thời gian hoặc gây khóa tùy database. Một số hệ quản trị hỗ trợ tạo constraint chưa validate rồi xác minh riêng; cách làm cụ thể phải dựa trên engine đang sử dụng.

## 8. Index và constraint cũng là một phần của thay đổi cấu trúc

Một cột mới có thể được tạo nhanh nhưng truy vấn dùng cột đó lại chậm nếu thiếu index. Ngược lại, tạo index trên bảng lớn có thể làm tăng I/O, CPU hoặc khóa ghi.

Trước khi tạo index, cần biết:

- Truy vấn nào sẽ lọc, join hoặc sắp xếp theo field mới?
- Cardinality và phân bố dữ liệu dự kiến ra sao?
- Index có làm tăng chi phí ghi đáng kể không?
- Database hỗ trợ tạo index online hoặc concurrent không?
- Tác vụ tạo index có thể tiếp tục sau khi bị gián đoạn không?
- Có đủ dung lượng tạm và I/O headroom không?

Không nên tạo index cho mọi field theo thói quen. Index phải gắn với truy vấn và được xác minh bằng execution plan hoặc kiểm thử phù hợp.

Constraint như NOT NULL, UNIQUE, CHECK hoặc foreign key cũng cần được áp dụng theo thứ tự. Với dữ liệu lịch sử chưa được chuẩn hóa, thêm constraint ngay có thể thất bại hoặc làm thao tác ghi bị chặn. Có thể cần kiểm tra dữ liệu trước, xử lý vi phạm rồi mới bật constraint.

## 9. Thêm field vào API và message schema

Cấu trúc dữ liệu không chỉ nằm trong database. Nó còn có thể là JSON API, event, message broker, file trao đổi hoặc schema trong data warehouse.

Khi thêm field vào API response, cần xem consumer cũ có chấp nhận field chưa biết hay không. Nhiều client bỏ qua field lạ, nhưng một số client dùng parser nghiêm ngặt hoặc ánh xạ vào kiểu cố định có thể từ chối payload.

Với API request, field mới nên là tùy chọn trong giai đoạn đầu nếu client cũ chưa gửi nó. Server cần có hành vi xác định khi field vắng mặt.

Với event hoặc message:

- Producer mới có thể phát field mới theo schema tương thích.
- Consumer cũ phải có khả năng bỏ qua field không biết nếu định dạng và thư viện hỗ trợ.
- Consumer mới cần xử lý message cũ không có field mới.
- Schema registry cần áp dụng compatibility mode phù hợp.
- Không tái sử dụng định danh field đã bị xóa trong định dạng có field number.
- Cần kiểm thử cả producer mới với consumer cũ và producer cũ với consumer mới.

Ví dụ, thêm delivery_zone vào event OrderCreated có thể là thay đổi additive. Consumer mới phải xử lý sự kiện cũ không có delivery_zone; consumer cũ phải không bị lỗi khi nhận sự kiện mới có field này. Nếu field mới là bắt buộc để xử lý một luồng, cần triển khai consumer tương thích trước khi producer bắt đầu phát dữ liệu phụ thuộc vào nó.

## 10. Triển khai migration độc lập với code

Migration nên có thể chạy và được xác minh như một bước riêng trong pipeline. Điều này giúp pipeline kiểm soát thứ tự và tránh code mới chạy trước schema.

Một quy trình migration thường gồm:

1. Kiểm tra migration ID đã chạy hay chưa.
2. Xác minh môi trường và database đích.
3. Kiểm tra quyền và trạng thái phụ thuộc.
4. Thực hiện DDL theo chiến lược phù hợp.
5. Xác minh cột, bảng, index hoặc schema version đã xuất hiện.
6. Ghi nhận migration ID, thời điểm và kết quả.
7. Chỉ cho phép giai đoạn triển khai code tiếp tục khi điều kiện đạt.

Migration cần có tính lặp an toàn hoặc cơ chế quản lý lịch sử migration để pipeline không chạy lại thao tác không phù hợp. Không nên giả định mọi câu lệnh DDL đều idempotent. Nếu migration chạy một phần rồi thất bại, cần xác định trạng thái database trước khi retry.

Tài khoản chạy migration nên có quyền cần thiết nhưng giới hạn trong phạm vi schema phù hợp. Ứng dụng runtime không nên dùng quyền quản trị schema chỉ để đọc và ghi dữ liệu thông thường.

## 11. Kiểm tra tác động DDL trước production

Một câu lệnh thêm cột hoặc bảng có thể có tác động khác nhau theo database engine, phiên bản và kích thước dữ liệu. Cần đánh giá:

- DDL có yêu cầu khóa độc quyền không?
- Khóa có thể kéo dài và chặn request ghi không?
- Có rewrite toàn bộ bảng hoặc index không?
- Có tiêu thụ nhiều WAL, transaction log hoặc dung lượng tạm không?
- Replication lag có thể tăng không?
- Migration có thể bị hủy an toàn không?
- Nếu kết nối bị ngắt, trạng thái DDL được xác định thế nào?
- Có thể chạy trong giờ thấp điểm hoặc theo từng shard không?

Thử migration trên database có kích thước và phân bố dữ liệu gần production sẽ cho thông tin tốt hơn một database rỗng. Cần đo thời gian thực thi, lock wait, I/O và ảnh hưởng tới workload đang chạy.

Nếu migration có thể khóa lâu, hãy tìm cách dùng DDL online hoặc chia nhỏ thao tác theo khả năng của engine. Không nên dùng cú pháp “online” theo tên gọi mà không kiểm tra giới hạn và điều kiện của phiên bản database.

## 12. Backfill dữ liệu lịch sử

Sau khi thêm field, dữ liệu mới và dữ liệu cũ có thể ở trạng thái khác nhau. Nếu nghiệp vụ yêu cầu field mới có giá trị cho bản ghi lịch sử, cần backfill.

Backfill là quá trình cập nhật dữ liệu đã tồn tại theo quy tắc mới. Nó nên được xem là một tác vụ dữ liệu riêng, có tiến độ, giới hạn tải và khả năng tiếp tục sau khi bị gián đoạn.

Một quy trình an toàn:

1. Xác định nguồn dữ liệu dùng để tạo giá trị mới.
2. Kiểm tra dữ liệu mẫu và quy tắc chuyển đổi.
3. Chạy thử trên bản sao hoặc một tập nhỏ.
4. Chia dữ liệu thành batch có kích thước giới hạn.
5. Chỉ cập nhật bản ghi chưa được xử lý hoặc chưa có giá trị.
6. Ghi checkpoint để biết batch cuối đã hoàn thành.
7. Giới hạn tốc độ để không tranh hết tài nguyên với traffic production.
8. Đếm số bản ghi đã xử lý, bỏ qua và lỗi.
9. Có thể chạy lại mà không tạo kết quả khác hoặc ghi đè dữ liệu mới hơn.
10. Đối soát tổng số và kiểm tra chất lượng sau khi hoàn tất.

### Idempotency và tránh ghi đè dữ liệu mới

Backfill có thể chạy lại sau lỗi. Vì vậy, thao tác cần idempotent hoặc có điều kiện cập nhật rõ ràng. Nếu ứng dụng đã ghi giá trị mới cho một bản ghi, backfill không được ghi đè bằng giá trị suy ra từ dữ liệu cũ.

Một câu lệnh minh họa có thể cập nhật chỉ khi cột mới vẫn NULL:

~~~sql
UPDATE orders
SET delivery_note = legacy_delivery_instruction
WHERE id > :last_id
  AND id <= :batch_end
  AND delivery_note IS NULL;
~~~

Đây là pseudocode SQL để giải thích nguyên tắc; cú pháp tham số và hiệu năng phụ thuộc database. Nếu dữ liệu nguồn thay đổi đồng thời, cần quy tắc xác định nguồn nào có quyền ưu tiên và cách xử lý xung đột.

### Không chạy backfill lớn trong transaction duy nhất

Một transaction kéo dài có thể giữ lock, tạo log lớn, làm replication lag và khiến rollback tốn kém. Nên chia batch, commit theo từng phần và theo dõi ảnh hưởng. Kích thước batch cần được đo, không nên chọn quá lớn chỉ để hoàn thành nhanh.

## 13. Đọc và ghi trong giai đoạn chuyển tiếp

Trong thời gian rolling deployment, code cũ và mới có thể cùng chạy. Cần thiết kế hành vi để hai phiên bản không làm mất dữ liệu của nhau.

Một mẫu thường dùng:

- Code cũ tiếp tục đọc các field cũ.
- Code mới có thể đọc field mới nếu đã có giá trị, hoặc fallback sang field cũ trong giai đoạn chuyển đổi.
- Code mới ghi field mới theo quy tắc đã định.
- Backfill điền dữ liệu lịch sử.
- Sau khi dữ liệu được xác minh, code mới có thể chuyển hẳn sang field mới.

Cần cẩn thận với ORM hoặc câu lệnh cập nhật toàn bộ bản ghi. Một instance cũ đọc row trước khi code mới ghi field mới rồi lưu toàn bộ row có thể vô tình ghi đè field mới bằng NULL hoặc giá trị cũ. Nên ưu tiên partial update chỉ thay các cột mà thao tác thực sự sở hữu, và kiểm tra hành vi của ORM khi có schema mới.

### Dual-write có thể tạo ra hai nguồn dữ liệu

Một cách chuyển đổi là ghi đồng thời field cũ và field mới. Cách này có thể giúp duy trì tương thích, nhưng tạo ra rủi ro nếu một lần ghi thành công và lần còn lại thất bại.

Nếu cần dual-write, cần xác định:

- Thứ tự ghi và hành vi khi một phía lỗi.
- Cách retry mà không tạo dữ liệu trùng.
- Nguồn dữ liệu chuẩn trong trường hợp lệch.
- Cách phát hiện và sửa sai lệch.
- Thời điểm dừng ghi field cũ.

Không nên dùng dual-write chỉ vì tiện. Nếu có thể, hãy chọn một nguồn dữ liệu chuẩn và dùng transaction, outbox hoặc một cơ chế đồng bộ có thể kiểm soát để tránh trạng thái nửa hoàn tất.

## 14. Khi nào chuyển field mới thành bắt buộc?

Sau khi field mới đã được thêm, code đã sử dụng và dữ liệu lịch sử được backfill, nhóm có thể muốn áp dụng NOT NULL hoặc constraint khác.

Trước khi làm vậy, cần xác nhận:

- Tất cả bản ghi hiện có đã có giá trị hợp lệ.
- Tất cả writer đang hoạt động đều ghi field mới.
- Không còn worker hoặc batch job cũ tạo bản ghi thiếu field.
- Các replica và consumer đã chạy phiên bản tương thích.
- Không còn quy trình import hoặc công cụ quản trị bỏ qua field.
- Kiểm tra dữ liệu không còn phát hiện NULL hoặc giá trị sai.
- Cách thêm constraint không gây khóa hoặc downtime vượt mức cho phép.

Có thể chia thành hai lần thay đổi: trước tiên triển khai code luôn ghi giá trị mới; sau đó kiểm tra dữ liệu và thêm constraint. Với một số database, có thể thêm constraint ở trạng thái chưa xác minh rồi validate riêng, nhưng cách làm cụ thể phụ thuộc engine.

Không nên biến field thành NOT NULL chỉ vì backfill đã chạy xong một lần. Một writer cũ còn hoạt động có thể tạo lại bản ghi thiếu field ngay sau khi kiểm tra.

## 15. Kiểm thử tương thích trước và trong rollout

Kiểm thử cần bao phủ các tổ hợp phiên bản, không chỉ code mới trên schema mới.

Các trường hợp quan trọng:

- Code cũ chạy với schema đã mở rộng.
- Code mới chạy với schema đã mở rộng.
- Code mới xử lý bản ghi cũ chưa được backfill.
- Code mới xử lý field NULL hoặc thiếu.
- Consumer cũ nhận payload mới có field bổ sung.
- Consumer mới nhận payload cũ không có field.
- Backfill chạy đồng thời với traffic ghi.
- Migration được retry sau khi bị gián đoạn.
- Rollback ứng dụng sau khi code mới đã ghi dữ liệu vào field mới.

Nếu field mới có ảnh hưởng tới logic nghiệp vụ, cần kiểm thử giá trị biên, dữ liệu không hợp lệ và các trạng thái không có giá trị. Kiểm thử chỉ với một bản ghi mới tạo thường không đủ.

## 16. Quan sát tiến trình migration và chuyển đổi dữ liệu

Cần có tín hiệu để biết cấu trúc đã được thêm, dữ liệu đã được chuyển đổi và code đã bắt đầu sử dụng field mới tới đâu.

Các chỉ số hữu ích:

- Migration version và trạng thái hoàn tất.
- Thời gian chạy DDL và lock wait.
- Số batch backfill đã hoàn thành.
- Số bản ghi còn thiếu field mới.
- Số bản ghi bị bỏ qua hoặc lỗi chuyển đổi.
- Replication lag và database load.
- Tỷ lệ request đọc fallback sang field cũ.
- Tỷ lệ ghi field mới thành công.
- Số lỗi schema hoặc lỗi truy vấn.
- Tỷ lệ consumer từ chối payload mới.

Metric và log cần gắn migration revision, application version hoặc schema version khi phù hợp. Tránh ghi nội dung dữ liệu nhạy cảm vào log chỉ để debug migration.

Trước khi chuyển bước, nên có truy vấn đối soát hoặc báo cáo xác nhận số bản ghi đã xử lý. “Job hoàn tất” chưa đủ nếu một phần dữ liệu bị bỏ qua hoặc chuyển đổi sai.

## 17. Rollback khi cấu trúc mới đã được thêm

Một ưu điểm của migration additive là thường có thể rollback code mà không phải xóa cấu trúc mới. Nếu phiên bản mới có lỗi, nhóm có thể đưa ứng dụng về phiên bản cũ trong khi cột hoặc bảng mới vẫn tồn tại và chưa được dùng.

Đây thường là lựa chọn an toàn hơn việc lập tức drop column hoặc table. Việc xóa cấu trúc có thể làm mất dữ liệu mới mà code mới đã ghi, đồng thời khiến một instance còn chạy phiên bản mới lỗi ngay.

Cần phân biệt:

- **Rollback code:** đưa artifact hoặc routing về phiên bản ổn định.
- **Rollback dữ liệu:** khôi phục hoặc chuyển đổi dữ liệu đã thay đổi.
- **Rollback schema:** xóa hoặc đảo ngược cấu trúc database.

Ba việc này không đồng nghĩa. Với thay đổi additive, thường có thể rollback code mà giữ schema. Nếu field mới đã nhận dữ liệu, không nên drop field chỉ để “đưa database về như cũ”. Giữ cấu trúc chưa dùng thường ít rủi ro hơn.

Nếu cần xóa cấu trúc, hãy đợi tới khi xác minh không còn code, job, consumer, báo cáo hoặc công cụ nào sử dụng nó; sau đó thực hiện contract trong một lần thay đổi riêng.

## 18. Ví dụ: thêm hướng dẫn giao hàng vào đơn hàng

Giả sử nhóm muốn bổ sung trường delivery_note để người mua nhập hướng dẫn giao hàng. Bảng orders hiện tại chưa có trường này. Dịch vụ đang chạy nhiều replica và cần rolling deployment.

**Bước 1 — Expand schema**

Thêm delivery_note dưới dạng nullable. Xác minh cột tồn tại trên database chính và các replica/shard liên quan. Code cũ vẫn chỉ đọc và ghi các trường hiện có.

**Bước 2 — Deploy code tương thích**

Triển khai phiên bản mới có thể đọc delivery_note khi có giá trị và xử lý NULL khi bản ghi cũ chưa có. Ban đầu có thể giữ tính năng chưa bật bằng feature flag. Code mới chỉ ghi field khi request có hướng dẫn.

**Bước 3 — Backfill nếu cần**

Nếu nghiệp vụ yêu cầu chuyển nội dung hướng dẫn từ một nguồn cũ, chạy backfill theo batch. Nếu không có dữ liệu tương đương trong hệ thống cũ, không tạo giá trị giả chỉ để làm đầy cột.

**Bước 4 — Mở tính năng**

Bật feature flag cho nhóm nội bộ hoặc một tỷ lệ người dùng. Theo dõi lỗi ghi, lỗi đọc, tỷ lệ field NULL và kết quả giao hàng.

**Bước 5 — Xác minh và áp dụng constraint nếu phù hợp**

Nếu field vẫn là tùy chọn, giữ nullable. Nếu yêu cầu nghiệp vụ thay đổi để mọi đơn hàng mới phải có giá trị, triển khai code bảo đảm điều kiện đó trước rồi mới cân nhắc constraint cho dữ liệu tương ứng.

**Bước 6 — Contract**

Nếu trước đây có một field hoặc bảng tạm thời được dùng trong quá trình chuyển đổi, chỉ xóa nó sau khi mọi consumer đã chuyển và dữ liệu đã được đối soát. Không cần xóa field delivery_note chỉ vì rollback code; đây là cấu trúc additive có thể tiếp tục tồn tại.

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant Old as Code cũ
    participant New as Code mới
    participant Ops as Nhóm triển khai
    Ops->>DB: Thêm delivery_note nullable
    DB-->>Ops: Xác minh schema mới
    Old->>DB: Đọc/ghi các field cũ
    Ops->>New: Rolling deploy phiên bản tương thích
    New->>DB: Đọc field mới, xử lý NULL
    New->>DB: Ghi delivery_note khi được cung cấp
    Ops->>Ops: Theo dõi và mở rộng feature flag
    Ops->>DB: Đối soát dữ liệu trước constraint nếu cần
~~~

Ví dụ này minh họa thứ tự phụ thuộc: database được mở rộng trước, code mới bắt đầu sử dụng sau. Trong thời gian rollout, code cũ vẫn có thể hoạt động vì cấu trúc cũ được giữ nguyên.

## 19. Những thay đổi additive vẫn cần thận trọng

Không phải mọi thay đổi được gọi là “thêm mới” đều tương thích với mọi consumer.

### Thêm giá trị enum

Một enum mới có thể khiến code cũ lỗi nếu switch/case xử lý exhaustive và không có nhánh mặc định. Trước khi producer phát giá trị mới, cần cập nhật consumer để chúng xử lý giá trị chưa biết một cách an toàn.

### Thêm field vào JSON

Client dùng parser nghiêm ngặt có thể từ chối field không được khai báo. Cần kiểm tra cách thư viện và schema validation xử lý thuộc tính không biết.

### Thêm field vào event

Consumer cũ có thể không hiểu payload mới. Cần xác minh compatibility mode của schema registry và khả năng bỏ qua field lạ.

### Thêm bảng hoặc cột có trigger

Trigger mới có thể thay đổi hành vi ghi của code cũ dù code không biết cấu trúc mới tồn tại. Cần kiểm tra side effect, thứ tự trigger và tải bổ sung.

### Thêm constraint hoặc index

Constraint có thể làm các thao tác ghi cũ thất bại nếu dữ liệu không đáp ứng. Index có thể làm tăng chi phí ghi hoặc gây lock khi tạo.

Do đó, cần đánh giá tác động tới consumer và hành vi database, không chỉ xem DDL có phải câu lệnh ADD hay không.

## 20. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Deploy code trước migration | Truy vấn field hoặc table chưa tồn tại | Đặt migration gate trước application rollout |
| Thêm NOT NULL ngay trên bảng đang có dữ liệu | DDL thất bại, khóa hoặc yêu cầu rewrite | Thêm nullable, backfill, xác minh rồi thêm constraint |
| Backfill một transaction rất lớn | Log tăng, lock lâu, replication lag | Chia batch, checkpoint và giới hạn tốc độ |
| Backfill ghi đè dữ liệu mới | Mất cập nhật từ ứng dụng | Chỉ cập nhật bản ghi đủ điều kiện và định nghĩa nguồn chuẩn |
| Code mới giả định field luôn có giá trị | Lỗi với bản ghi lịch sử | Xử lý NULL trong giai đoạn chuyển tiếp |
| Consumer cũ không chịu được field mới | Message hoặc API request thất bại | Kiểm thử tương thích hai chiều trước khi phát dữ liệu |
| ORM ghi lại toàn bộ row | Field mới bị ghi đè bởi instance cũ | Dùng partial update và kiểm tra mapping |
| Drop cấu trúc ngay khi rollback code | Mất dữ liệu hoặc code còn chạy bị lỗi | Giữ schema additive và contract sau |
| DDL tạo index chặn traffic | Tăng latency hoặc downtime | Kiểm tra online DDL theo engine và đo trên dữ liệu đại diện |
| Migration chạy một phần rồi retry mù | Schema ở trạng thái không xác định | Quản lý migration ID và kiểm tra trạng thái trước retry |

## 21. Đưa thứ tự schema-first vào CI/CD

Pipeline cần biểu diễn rõ dependency giữa migration và application rollout.

Một pipeline tham khảo:

1. Build artifact và chạy kiểm thử code.
2. Kiểm tra migration, schema diff và compatibility.
3. Chạy migration expand trên môi trường đích.
4. Xác minh schema version và cấu trúc mới.
5. Triển khai code tương thích theo rolling hoặc canary.
6. Theo dõi lỗi truy vấn, latency và trạng thái instance.
7. Chạy backfill riêng nếu cần.
8. Đối soát dữ liệu và consumer.
9. Chuyển hành vi đọc/ghi sang cấu trúc mới.
10. Ở một release sau, thực hiện contract nếu cấu trúc cũ không còn cần thiết.

Migration và backfill có thể là hai job riêng. Việc tạo cột thường ngắn hơn nhiều so với điền dữ liệu cho hàng triệu bản ghi; tách chúng giúp giới hạn tài nguyên và có thể tạm dừng backfill mà không chặn rollout code tương thích.

Pipeline nên lưu migration version, artifact digest và schema version để có thể truy vết chính xác tổ hợp đã được triển khai.

## 22. Checklist trước khi cho code sử dụng cấu trúc mới

Trước khi rollout code mới, nhóm nên xác nhận:

- Ý nghĩa nghiệp vụ, kiểu dữ liệu và tính nullable đã được xác định chưa?
- Tất cả database, shard hoặc môi trường đích cần thiết đã được migration chưa?
- Code cũ có tiếp tục hoạt động với schema đã mở rộng không?
- Migration có thể gây khóa, rewrite bảng hoặc tăng replication lag không?
- Index và constraint có được thiết kế theo truy vấn thực tế không?
- Field mới có default đúng nghĩa hay cần để NULL?
- Code mới có xử lý dữ liệu lịch sử chưa được backfill không?
- Consumer cũ có chấp nhận field mới trong API hoặc event không?
- Backfill có idempotent, chia batch và không ghi đè dữ liệu mới không?
- ORM hoặc query builder có thể ghi đè field mới không?
- Có metric để theo dõi migration, backfill và tỷ lệ sử dụng field mới không?
- Có thể rollback code trong khi giữ schema mới không?
- Constraint bắt buộc và cleanup đã được tách thành bước riêng chưa?
- Có người chịu trách nhiệm xác minh trước khi mở rộng rollout không?

Sau khi code bắt đầu sử dụng cấu trúc mới, tiếp tục theo dõi lỗi truy vấn, tỷ lệ bản ghi thiếu field, dữ liệu không hợp lệ và hành vi của các consumer. Chỉ chuyển sang bước tiếp theo khi bằng chứng cho thấy cấu trúc và code đã tương thích.

## 23. Kết nối thay đổi cấu trúc dữ liệu với vòng đời triển khai

Bổ sung thuộc tính hoặc cấu trúc mới trước khi code sử dụng là một quy tắc về thứ tự triển khai. Nó cho phép schema tiến lên trước mà vẫn giữ các phiên bản đang chạy hoạt động. Khi migration được tách khỏi code, nhóm có thể xác minh cấu trúc, triển khai phiên bản tương thích, chuyển đổi dữ liệu và chỉ áp dụng constraint hoặc loại bỏ cấu trúc cũ sau khi các consumer đã sẵn sàng.

Trong rolling deployment, điều quan trọng là duy trì tương thích trong suốt khoảng thời gian phiên bản cũ và mới cùng tồn tại. Cần xem xét cả database, API, event, worker, batch job và công cụ vận hành. Backfill phải có giới hạn và có thể tiếp tục; rollback code không nên tự động kéo theo việc xóa schema đã được mở rộng.

Khi thứ tự expand, deploy, backfill, switch và contract được thực hiện có kiểm soát, thay đổi dữ liệu trở thành một phần có thể quan sát và khôi phục của quy trình phát hành. Nhóm có thể bổ sung khả năng mới mà không buộc toàn bộ hệ thống phải chuyển phiên bản cùng một lúc.

