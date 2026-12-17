# Sao lưu cơ sở dữ liệu, dữ liệu tệp và kiểm thử phục hồi

> **Trọng tâm bài học:** Đánh giá một bộ phục hồi ứng dụng Python bằng quan hệ cơ sở dữ liệu–tệp, bằng chứng tương thích và kết quả đối chiếu nghiệp vụ, thay vì chỉ nhìn nhãn sao lưu hoàn tất. **Nguyên tắc cốt lõi:** Chỉ chấp nhận kết luận trong phạm vi bằng chứng đã có; phải dừng khi không chứng minh được tính nhất quán, quyền phê duyệt hoặc mục tiêu RPO/RTO, không sửa nguồn hay bỏ cổng xác thực để làm kết quả đạt.

## Mục tiêu học tập

- Phân biệt bản sao hoàn tất, dữ liệu tái dựng được và nghiệp vụ phục hồi đúng bằng từng loại bằng chứng tương ứng.
- Lập danh mục bộ phục hồi liên kết đúng mốc DB, phiên bản tệp, lược đồ và bản phát hành Python.
- Tính cửa sổ mất dữ liệu tiềm năng và thời gian gián đoạn từ mốc đã cho, rồi đối chiếu với RPO/RTO.
- Kiểm chứng hồ sơ tổng hợp qua các lớp toàn vẹn, quan hệ, phân quyền và giới hạn tác dụng phụ.
- Soạn kết luận có điều kiện dừng và vai trò phê duyệt, phân biệt đạt hồ sơ trên giấy với kiểm thử phục hồi thực tế.

Một ứng dụng Python có thể trả về trang web bình thường nhưng vẫn chưa phục hồi đúng: bản ghi tồn tại mà tệp đính kèm thiếu, tệp có mặt nhưng sai phiên bản, hoặc tác vụ nền gửi lại một thông báo đã gửi trước sự cố. Vì vậy, mục tiêu không phải là có một tệp mang tên “backup”, mà là chứng minh có thể tái lập **một trạng thái nghiệp vụ nhất quán**, trong giới hạn mất dữ liệu và thời gian đã thống nhất.

Bài thuộc phần **Vận hành và bảo trì** của ứng dụng Python, áp dụng về mặt thiết kế cho công cụ dòng lệnh, API và dịch vụ web WSGI/ASGI. Người học sẽ lập phạm vi bảo vệ, ghép bộ sao lưu cơ sở dữ liệu với dữ liệu tệp, tính RPO/RTO và đánh giá hồ sơ kiểm thử phục hồi.

> **Phạm vi an toàn:** Đây là bài lập kế hoạch và đối chiếu hồ sơ trên giấy. Mọi mã định danh, nội dung, dung lượng và thời điểm bên dưới đều là dữ liệu tổng hợp vô hại do nhóm học tập tự sở hữu. Không có cơ sở dữ liệu, tệp hay dịch vụ thật được sao lưu hoặc phục hồi. Không chạy lệnh, mở kết nối, nhập thông tin đăng nhập, dùng đường dẫn hệ thống, thay đổi máy chủ hoặc xóa/ghi đè dữ liệu. Các khối JSON và văn bản chỉ là hồ sơ tĩnh để đọc.

## 1. Xác định thế nào là phục hồi đúng

Phân biệt ba mức bằng chứng:

- **Tạo bản sao thành công:** Có hiện vật, kích thước hợp lý và trạng thái công việc hoàn tất. Chưa chứng minh đọc lại được.
- **Tái dựng được dữ liệu:** Định dạng đọc được, cấu trúc hợp lệ và các hiện vật cần thiết đầy đủ. Chưa chứng minh ứng dụng diễn giải đúng dữ liệu.
- **Phục hồi được nghiệp vụ:** Phiên bản ứng dụng tương thích; quan hệ bản ghi–tệp đúng; quyền truy cập đúng; các luồng quan trọng đáp ứng tiêu chí; khoảng mất dữ liệu và thời gian nằm trong mục tiêu.

Trong bài này, chỉ hồ sơ tĩnh được đánh giá. Cụm từ “đạt kiểm tra hồ sơ” **không đồng nghĩa** đã kiểm thử phục hồi thực tế hoặc sẵn sàng đưa dịch vụ vào hoạt động.

Một kế hoạch tốt trả lời được: bảo vệ gì, bảo vệ đến mốc nào, bằng chứng nào xác nhận bộ dữ liệu đồng nhất, ai có quyền quyết định, điều kiện nào buộc dừng và cách bảo toàn dữ liệu gốc khi có sai lệch.

### Bản sao dự phòng không thay thế mọi cơ chế khác

Nhân bản giúp duy trì một bản dữ liệu khác, nhưng thay đổi sai có thể được truyền sang bản đó. Lịch sử trong kho mã giúp tái lập mã nguồn, nhưng không tự chứa dữ liệu người dùng. Bộ nhớ đệm có thể tái tạo khi nguồn gốc còn đủ, nhưng không nên mặc định mọi hàng đợi đều là bộ nhớ đệm. Sao lưu phải có các thế hệ và điểm phục hồi độc lập với trạng thái đang hoạt động.

## 2. Kiểm kê trạng thái cần bảo vệ

Đừng bắt đầu bằng việc chọn công cụ. Trước hết, lập bản đồ dữ liệu của ứng dụng.

| Thành phần | Câu hỏi cần ghi trong kế hoạch | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| Cơ sở dữ liệu | Những bảng, quan hệ, ràng buộc và dữ liệu nghiệp vụ nào là nguồn chính? | Mất bản ghi hoặc phục hồi thiếu miền dữ liệu |
| Tệp do người dùng tạo | Mỗi bản ghi tham chiếu đến đối tượng và phiên bản nào? | Có bản ghi nhưng không mở được nội dung |
| Danh mục tệp | Ai sở hữu, kích thước, dấu kiểm toàn vẹn, trạng thái và quyền truy cập được lưu ở đâu? | Tệp đúng nhưng gán sai người hoặc sai phiên bản |
| Phiên bản ứng dụng | Bản phát hành, phiên bản Python, danh sách phụ thuộc đã khóa và phiên bản lược đồ nào tương thích? | Mã đọc sai dữ liệu hoặc tự thay đổi cấu trúc ngoài dự kiến |
| Hàng đợi và tác vụ nền | Công việc nào có thể tái tạo, công việc nào có tác dụng phụ, bằng chứng hoàn tất ở đâu? | Bỏ sót hoặc lặp gửi thư, lặp ghi nhận nghiệp vụ |
| Tệp sinh lại được | Có nguồn gốc và công thức tái tạo đầy đủ không? | Đánh giá sai thời gian phục hồi |
| Chính sách truy cập | Người phục hồi được đọc gì, ứng dụng sau phục hồi được phép làm gì? | Lộ dữ liệu hoặc quyền quá rộng |
| Phụ thuộc bảo vệ dữ liệu | Cần cơ chế giải mã và phê duyệt truy cập nào? | Có bản sao nhưng không đọc được khi cần |

Hồ sơ chỉ ghi **tham chiếu quản lý và vai trò chịu trách nhiệm**, không ghi mật khẩu, khóa giải mã hay chuỗi kết nối. Việc quản lý khóa cần độc lập với quyền đọc bản sao; khả năng có được quyền giải mã đúng lúc phải là một điều kiện của kế hoạch. Không sao chép bí mật vào tài liệu học tập.

Với ứng dụng Python, môi trường ảo đang chạy không nên là bằng chứng duy nhất cho khả năng tái lập phần mềm. Kế hoạch cần mô tả bản phát hành, phụ thuộc, cấu hình cần thiết ở mức tên/ý nghĩa, khả năng tương thích lược đồ và các dịch vụ ngoài. Một bản sao dữ liệu cũ không nên được đánh giá bằng giả định rằng “mã mới nhất chắc chắn đọc được”.

## 3. RPO và RTO: tách mục tiêu khỏi kết quả

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa chấp nhận được, biểu diễn bằng khoảng thời gian. **RTO (Recovery Time Objective)** là thời gian gián đoạn tối đa mục tiêu để khôi phục khả năng phục vụ đã định nghĩa.

Quy ước của tình huống trong bài:

```text
Khoảng mất dữ liệu tiềm năng = thời điểm sự cố − mốc dữ liệu nhất quán được bảo vệ
Thời gian phục hồi của kịch bản = thời điểm sẵn sàng được chấp thuận − thời điểm sự cố
```

Hai đại lượng bên phải là kết quả đánh giá, không phải tự thân mục tiêu RPO/RTO. Để dễ đối chiếu, ta hỏi “khoảng mất dữ liệu có đáp ứng RPO không?” và “thời gian phục hồi có đáp ứng RTO không?”.

- Không lấy thời điểm hoàn tất sao chép làm mốc dữ liệu được bảo vệ nếu ảnh chụp phản ánh trạng thái sớm hơn.
- Không chỉ tính thời gian nạp dữ liệu vào RTO. Phát hiện, quyết định, chuẩn bị, xác thực và chấp thuận đều mất thời gian.
- Nếu sự cố là lỗi dữ liệu được phát hiện muộn, bản sao gần nhất chưa chắc sạch. Phải xác định khoảng dữ liệu đã bị ảnh hưởng; tính mới không thay thế tính đúng.
- Tần suất lịch sao lưu chưa phải RPO được bảo đảm. Công việc thất bại, sao chép chậm hoặc chuỗi nhật ký thiếu có thể làm khoảng mất dữ liệu lớn hơn lịch dự kiến.
- Một phép tính trên giấy chỉ cho biết tính khả thi của kế hoạch. Nó không đo được băng thông, dung lượng, thời gian chờ phê duyệt hay hiệu năng thực tế.

## 4. Chọn phương pháp theo loại dữ liệu

Bảng dưới là khung ra quyết định, không phải hướng dẫn thực thi.

| Hình thức | Ý nghĩa trong kế hoạch | Bằng chứng phải có |
| --- | --- | --- |
| Bản sao logic | Biểu diễn dữ liệu và cấu trúc ở mức logic | Phạm vi đối tượng, mốc nhất quán, định dạng, tương thích phiên bản |
| Bản sao vật lý | Bảo vệ trạng thái lưu trữ theo cơ chế của hệ quản trị | Tập thành phần đầy đủ, cơ chế nhất quán, tương thích môi trường |
| Bản nền kèm nhật ký | Cho phép nhắm tới một mốc dữ liệu khi chuỗi phục hồi đầy đủ | Bản nền phù hợp, chuỗi nhật ký liên tục, đích phục hồi được xác định |
| Bộ tệp có phiên bản | Bảo vệ nội dung bên ngoài cơ sở dữ liệu | Danh sách đối tượng, phiên bản, kích thước, dấu toàn vẹn, liên kết tới mốc nghiệp vụ |

Một số giới hạn đã đối chiếu với tài liệu gốc:

- **PostgreSQL 17:** Tài liệu phân biệt bản sao logic, mức hệ thống tệp và lưu trữ nhật ký liên tục. Không coi chúng là các định dạng có thể thay thế trực tiếp cho nhau. [Tài liệu Backup and Restore PostgreSQL 17](https://www.postgresql.org/docs/17/backup.html).
- **Bản sao logic PostgreSQL 17:** `pg_dump` tạo ảnh nhất quán trong phạm vi cơ sở dữ liệu; điều đó không bảo đảm các tệp do ứng dụng quản lý ngoài cơ sở dữ liệu cùng mốc. Phần sau của bài là thiết kế phối hợp ở tầng ứng dụng, không phải bảo đảm của công cụ. [Tài liệu SQL Dump PostgreSQL 17](https://www.postgresql.org/docs/17/backup-dump.html).
- **Phục hồi theo thời điểm của PostgreSQL 17:** Cần bản nền và chuỗi WAL cần thiết liên tục. Bản sao logic không thể đóng vai bản nền để phát lại WAL. WAL là nhật ký ghi trước của hệ quản trị. [Tài liệu Continuous Archiving PostgreSQL 17](https://www.postgresql.org/docs/17/continuous-archiving.html).
- **SQLite và Python 3.13:** Tài liệu Python mô tả `sqlite3.Connection.backup` có thể làm việc khi cơ sở dữ liệu đang được truy cập đồng thời. Đây là một năng lực cần xem xét khi lập kế hoạch, không phải lời mời gọi API trong bài. [Tài liệu sqlite3 của Python 3.13](https://docs.python.org/3.13/library/sqlite3.html#sqlite3.Connection.backup).
- **SQLite:** Sao chép tùy tiện tệp cơ sở dữ liệu khi giao dịch đang diễn ra có thể tạo bản không nhất quán; tệp nhật ký liên quan cũng có thể cần thiết. Không suy ra rằng chỉ cần một tệp có cùng tên là đủ. [Cảnh báo chính thức của SQLite về sao lưu khi giao dịch đang hoạt động](https://www.sqlite.org/howtocorrupt.html#_backup_or_restore_while_a_transaction_is_active).

Những điểm trên không cung cấp quy trình tương thích cho mọi phiên bản. Với một kế hoạch triển khai được cấp phép riêng, người phụ trách phải chốt phiên bản hệ quản trị, thư viện, phương thức sao lưu và bằng chứng kiểm thử tương ứng. Bài này không thiết lập môi trường hay thực hiện thao tác nào.

## 5. Ghép cơ sở dữ liệu với tệp thành một bộ phục hồi

### Ranh giới nhất quán của ứng dụng

Giả sử cơ sở dữ liệu lưu thẻ nội dung và mã tệp minh họa. Nếu bản sao cơ sở dữ liệu tham chiếu phiên bản tệp V2 nhưng bộ tệp chỉ có V1, cả hai hiện vật có thể “đọc được” riêng lẻ mà ứng dụng vẫn sai.

Một thiết kế cần chứng minh được bốn quan hệ:

1. Mỗi tham chiếu tệp bắt buộc trong cơ sở dữ liệu được giải quyết tới đúng mã đối tượng **và đúng phiên bản**.
2. Nội dung, kích thước và dấu toàn vẹn khớp danh mục tin cậy của bộ đã chọn.
3. Các bản ghi và tệp thuộc cùng trạng thái nghiệp vụ được công bố, không phải hai lần sao chép gần giờ nhau.
4. Bộ dữ liệu đi cùng phiên bản lược đồ và bản phát hành ứng dụng đã xác định tương thích.

Có thể thiết kế một **mốc phối hợp** để liên kết cơ sở dữ liệu và danh mục tệp. Tên mốc giống nhau chỉ là dấu nhận diện: vẫn phải có bằng chứng quy trình tạo mốc bao trùm toàn bộ nguồn ghi, giao dịch đang dở và tác vụ nền. Bản thân việc ghi cùng một nhãn không tạo ra giao dịch phân tán.

Một hướng thiết kế là dùng phiên bản đối tượng bất biến: bản ghi chỉ tham chiếu phiên bản đã hoàn tất và phiên bản ấy được giữ trong thời hạn cần phục hồi. Cách khác là một ranh giới ghi được phối hợp theo quy trình được duyệt. Cả hai đều cần chính sách xử lý công việc chưa hoàn tất và bằng chứng, không thể thay bằng giả định “đã dừng một worker thì hết mọi nguồn ghi”.

```text
Mốc nghiệp vụ đã chứng minh
    ├── Ảnh dữ liệu DB + phiên bản lược đồ
    ├── Danh mục phiên bản tệp + bằng chứng toàn vẹn
    └── Bản phát hành ứng dụng + tiêu chí chấp nhận
                      ↓
          Một bộ ứng viên phục hồi có danh tính riêng
```

Các trường tối thiểu trong danh mục bộ: mã bộ, mốc dữ liệu được bảo vệ, thời điểm hoàn tất hiện vật, danh tính DB, danh tính danh mục tệp, phiên bản phần mềm/lược đồ, dấu toàn vẹn, phạm vi dữ liệu, trạng thái xác minh, người chịu trách nhiệm và giới hạn đã biết.

### Luồng quyết định khi đọc hồ sơ

Sơ đồ chỉ mô tả việc duyệt bằng chứng tổng hợp; không có bước thao tác với dữ liệu hoặc dịch vụ thật.

```mermaid
flowchart TD
    A["Tiếp nhận danh mục bộ ứng viên"] --> B["Đối chiếu nguồn gốc và mốc phối hợp"]
    B --> C{"Đủ bằng chứng DB và phiên bản tệp?"}
    C -->|Không| D["Dừng, bảo toàn hồ sơ và ghi phần thiếu"]
    C -->|Có| E["Đối chiếu lược đồ, bản phát hành và ca quyền đọc"]
    E --> F{"Các cổng dữ liệu và nghiệp vụ đều đạt?"}
    F -->|Không| D
    F -->|Có| G["Tính cửa sổ mất dữ liệu và tổng thời gian"]
    G --> H{"Đáp ứng RPO và RTO đã thống nhất?"}
    H -->|Không| D
    H -->|Có| I["Trình kết luận hồ sơ cho vai trò được duyệt"]
    I --> J["Ghi đạt trên giấy cùng giới hạn, không cho phép vận hành"]
```

### Tệp thừa và tệp thiếu không giống nhau

Tệp được tham chiếu nhưng thiếu là lỗi tính đầy đủ. Tệp không được tham chiếu có thể là dữ liệu đang dở hoặc phiên bản cũ cần giữ cho một bộ khác. **Không tự xóa tệp thừa để làm cho số lượng khớp.** Hãy ghi nhận chênh lệch, bảo toàn hiện vật và yêu cầu phân loại theo chính sách đã có. Tổng số tệp đúng cũng không chứng minh quan hệ đúng: hai tệp có thể bị tráo phiên bản.

## 6. Sản phẩm mẫu: tình huống tổng hợp chọn bộ phù hợp

Nhóm học tập sở hữu một bộ thẻ mô tả thiên nhiên, không chứa dữ liệu cá nhân. Mọi thời điểm thuộc cùng **ngày giả định D**, dùng UTC. Không có nơi lưu trữ hay hệ thống thật tương ứng với các mã trong bài.

### Mục tiêu và các bộ ứng viên

- Thời điểm sự cố giả định: **D 10:30 UTC**.
- Mục tiêu: **RPO không quá 15 phút**, **RTO không quá 60 phút**.
- “Sẵn sàng” trong kịch bản nghĩa là đọc đúng thẻ và tệp theo quyền đã định; không bao gồm việc gửi thông báo hay xử lý hàng đợi.
- Hồ sơ cho biết B6 và B7 được hình thành bằng ranh giới nghiệp vụ đã đối chiếu. Đây là giả định đầu vào của bài, không phải kết quả tạo bản sao trong buổi học.

| Bộ | Mốc dữ liệu được bảo vệ | Hoàn tất hiện vật | Mốc DB | Mốc bộ tệp | Dữ kiện đánh giá |
| --- | --- | --- | --- | --- | --- |
| B6 | D 10:00 UTC | D 10:04 UTC | C6 | C6 | Hồ sơ nhất quán; hai thẻ và đúng phiên bản tệp của C6 |
| B7 | D 10:20 UTC | D 10:24 UTC | C7 | C7 | Chi tiết đầy đủ bên dưới |
| B8 | Chưa chứng minh; DB ghi mốc D 10:25 UTC | D 10:28 UTC | C8 | C7 | DB có thêm D-03 tham chiếu O-303/V1, danh mục tệp không có phiên bản này |

Cả ba nhãn công việc trong hồ sơ đều ghi “hoàn tất”. Nhãn đó không quyết định bộ nào có thể chấp nhận.

### Danh mục B7

Khối sau là hồ sơ tĩnh. Các nhãn bắt đầu bằng `H-` chỉ tượng trưng cho dấu toàn vẹn trong mô hình; **không phải SHA-256 đã tính** và không chứng minh tính toàn vẹn của hiện vật thật.

```json
{
  "bundle_id": "B7",
  "data_boundary": "C7",
  "protected_through": "D 10:20 UTC",
  "artifacts_completed_at": "D 10:24 UTC",
  "database_artifact": "DB-B7",
  "database_fingerprint_label": "H-DB7",
  "file_manifest": "FILES-B7",
  "application_release": "R4",
  "schema_revision": "S4",
  "expected_card_count": 2,
  "expected_required_file_count": 2,
  "expected_required_bytes": 32
}
```

Trong tình huống này, hồ sơ tương thích xác nhận R4 đọc S4. Không suy ra rằng một bản phát hành khác cũng tương thích.

**Bản ghi cơ sở dữ liệu C7:**

| Mã thẻ | Tên | Trạng thái | Đối tượng tệp | Phiên bản tệp | Quy tắc đọc |
| --- | --- | --- | --- | --- | --- |
| D-01 | Bản đồ cây xanh | Công khai | O-101 | V2 | Người đọc hợp lệ của mô hình được xem |
| D-02 | Ghi chú mây | Bản nháp | O-202 | V1 | Chỉ tác giả U-02 được xem |

**Danh mục tệp FILES-B7:**

| Đối tượng | Phiên bản | Dung lượng quy ước | Nhãn toàn vẹn kỳ vọng | Nhãn trong bản ghi quan sát |
| --- | --- | --- | --- | --- |
| O-101 | V2 | 20 byte | H-101-V2 | H-101-V2 |
| O-202 | V1 | 12 byte | H-202-V1 | H-202-V1 |

Dung lượng chỉ là số liệu tổng hợp của đề. Không yêu cầu tạo nội dung tệp tương ứng. Bản ghi quan sát cho biết DB mang C7, lược đồ S4 và nhãn H-DB7; hai đối tượng mang đúng phiên bản trên, đúng dung lượng, không có đối tượng ngoài danh mục. Tất cả là dữ kiện tĩnh đã cho, không phải phép đo máy tính.

**Bản ghi kiểm tra hành vi dự kiến:**

| Ca | Điều kiện của mô hình | Kết quả kỳ vọng | Kết quả ghi sẵn trong hồ sơ |
| --- | --- | --- | --- |
| A | Người đọc hợp lệ xem D-01 | Đúng tên, trạng thái công khai, O-101/V2 | Khớp |
| B | U-02 xem D-02 | Đúng bản nháp, O-202/V1 | Khớp |
| C | Người khác U-03 xem D-02 | Từ chối truy cập | Từ chối truy cập |
| D | Người đọc hợp lệ hỏi mã D-99 không tồn tại | Không tìm thấy, không trả nội dung của thẻ khác | Khớp |

Không có yêu cầu web, lệnh SQL hay kiểm tra quyền truy cập thật nào được thực hiện.

### Sản phẩm đầu ra hoàn chỉnh: phiếu quyết định B7

Phiếu dưới tổng hợp đầu vào B6–B8, đối chiếu C7 và bảng thời lượng ở phần Bài thực hành thành một kết quả đầu-cuối. Trong mô hình học tập, **nhóm sở hữu dữ liệu tổng hợp** xác nhận phạm vi và các điều kiện dừng; **người rà soát hồ sơ** đối chiếu bằng chứng; **người duyệt kết luận mô hình** chỉ duyệt kết luận trên giấy sau khi các cổng đạt. Các vai trò này không cấp quyền thao tác lên bất kỳ hệ thống thật nào.

```json
{
  "review_id": "REVIEW-B7",
  "evidence_type": "owned_synthetic_offline_records",
  "scope": "two_nature_cards_and_required_file_versions",
  "incident_at": "D 10:30 UTC",
  "selected_bundle": "B7",
  "protected_through": "D 10:20 UTC",
  "boundary": "C7",
  "database": "DB-B7",
  "files": "FILES-B7",
  "application_release": "R4",
  "schema_revision": "S4",
  "card_count": 2,
  "required_file_count": 2,
  "required_bytes": 32,
  "required_relations": ["D-01:O-101/V2", "D-02:O-202/V1"],
  "integrity_label_comparison": "matches_given_records_only",
  "access_cases": {"A": "match", "B": "match", "C": "denied_as_expected", "D": "match"},
  "rpo_target_minutes": 15,
  "potential_loss_minutes": 10,
  "rto_target_minutes": 60,
  "projected_interruption_minutes": 56,
  "projected_ready_at": "D 11:26 UTC",
  "decision": "paper_record_review_pass_only",
  "approval_scope": "model_conclusion_only_after_all_evidence_gates_pass",
  "approval_role": "model_conclusion_reviewer",
  "agreed_stop_conditions": [
    "required_version_missing_or_mismatched",
    "boundary_or_compatibility_unproven",
    "side_effect_isolation_or_approval_scope_unproven",
    "rpo_or_rto_target_not_met"
  ],
  "excluded": ["real_backup", "real_restore", "external_calls", "queue_resumption", "service_activation"]
}
```

Trường vai trò và phạm vi phê duyệt là quy tắc của phiếu mẫu, không phải bằng chứng một người thật đã chấp thuận. Kết luận chỉ xác nhận các bản ghi tổng hợp khớp giả định; không tuyên bố đã đo thời gian hoặc kiểm chứng dấu băm thật.

**Phân tích thiết kế:**

1. **Chọn cả bộ B7, không ghép hiện vật mới nhất:** C7 liên kết DB và hai phiên bản tệp; chọn riêng DB của B8 sẽ để D-03 thiếu O-303/V1. Đây là lý do tính nhất quán phải được xét trước độ mới.
2. **Tách mục tiêu và kết quả trong phiếu:** Các cặp 15/10 phút và 60/56 phút cho phép kiểm tra tiêu chí mà không nhầm mốc hoàn tất hiện vật với mốc dữ liệu hoặc nhầm thời lượng giả định với thời gian đo thực.
3. **Giữ quan hệ và ca quyền đọc, không chỉ giữ tổng số:** Hai tệp với 32 byte vẫn có thể sai phiên bản; ca C còn chứng minh hồ sơ mong đợi từ chối người không được phép xem bản nháp.
4. **Giới hạn kết luận và thẩm quyền:** Đạt hồ sơ không tự cho phép tác vụ nền hoạt động. Phiếu ghi rõ phần loại trừ và người duyệt kết luận để không biến một bài đối chiếu thành phê duyệt vận hành.

**Nhánh ngoại lệ:** Với B8, hồ sơ thiếu phiên bản bắt buộc và chưa chứng minh ranh giới chung, nên dừng kết luận đạt và ghi đúng phần thiếu; không lấy giờ DB để tính RPO cho cả bộ. Với biến thể B7 có thêm chín phút chờ, kết quả là 65 phút, vượt RTO: ghi không đạt mục tiêu thời gian dù dữ liệu khớp. Cả hai trường hợp đều giữ nguyên các bản ghi, không vá, xóa hoặc thực hiện phục hồi.

## 7. Thiết kế kiểm thử phục hồi theo nhiều lớp

Một cuộc kiểm thử phục hồi thực tế cần môi trường cô lập và thẩm quyền riêng. Trong bài, ta chỉ lập ma trận và đối chiếu bằng chứng đã cho. Các cổng dưới đây là **điều kiện đánh giá**, không phải chuỗi thao tác trên máy chủ.

| Lớp | Điều cần chứng minh | Tiêu chí chấp nhận trong mô hình B7 |
| --- | --- | --- |
| Nguồn gốc | Đúng bộ, đúng phạm vi, đúng mốc | B7, C7, không ghép thành phần từ B8 |
| Toàn vẹn hiện vật | Danh tính và nội dung không sai lệch so với chuẩn tin cậy | Nhãn DB và hai nhãn tệp khớp hồ sơ |
| Cấu trúc DB | Bản ghi đọc được, khóa và ràng buộc hợp lệ | Hai mã thẻ duy nhất, đủ trường bắt buộc, trạng thái hợp lệ |
| Quan hệ DB–tệp | Mọi tham chiếu bắt buộc giải quyết đúng phiên bản | D-01 → O-101/V2; D-02 → O-202/V1 |
| Số liệu đối soát | Không thiếu/trùng bản ghi hay đối tượng bắt buộc | Hai thẻ; hai tệp; tổng 32 byte; một công khai, một bản nháp |
| Tương thích | Mã ứng dụng hiểu lược đồ | R4 với S4 theo hồ sơ đã cho |
| Nghiệp vụ và phân quyền | Đúng nội dung, đúng người, đúng trường hợp không có dữ liệu | Bốn ca A–D khớp kỳ vọng |
| Tác dụng phụ | Không phát sinh hành động ngoài phạm vi | Không gửi thư, không gọi dịch vụ ngoài, không xử lý hàng đợi |
| Thời gian và độ mới | Đáp ứng các mục tiêu đã công bố | Khoảng mất dữ liệu ≤ 15 phút; thời gian kịch bản ≤ 60 phút |

**Toàn vẹn không đồng nghĩa đúng nghiệp vụ.** Dấu băm khớp một bản sao đã sai thì vẫn sai. Dấu băm cũng không tự xác minh nguồn gốc: danh mục chuẩn phải đáng tin cậy và được bảo vệ khỏi sửa đổi cùng hiện vật. Trong mô hình, các nhãn chỉ giúp học cách đối chiếu; thực tế còn cần bằng chứng nguồn gốc và phương pháp kiểm tra phù hợp.

Không kết luận chỉ từ tổng số hàng hoặc trạng thái “ứng dụng khởi động được”. Khi một lớp không có bằng chứng, ghi **chưa đủ bằng chứng**, không tự chuyển thành đạt. Bằng chứng sai lệch ở dữ liệu bắt buộc là không đạt. Không sửa dữ liệu đầu vào để khiến bảng kiểm chuyển xanh.

### Hàng đợi, lịch chạy và tác dụng phụ

Một tác vụ có thể đã tạo hiệu ứng ở hệ thống ngoài sau mốc DB được bảo vệ. Do đó, kế hoạch phải chỉ rõ cách đối soát dấu hoàn tất, khả năng chạy lặp an toàn và người phê duyệt việc xử lý tiếp. Trạng thái DB lùi về trước không có nghĩa tác dụng phụ ngoài ứng dụng cũng lùi theo.

Đối với bài này, mọi hành vi bên ngoài đều ngoài phạm vi. Ghi “không đánh giá khả năng tiếp tục tác vụ nền” là đúng hơn việc giả định hàng đợi có thể chạy lại ngay sau khi hồ sơ dữ liệu đạt.

## 8. Bảo toàn dữ liệu và thiết kế thời hạn lưu

Kế hoạch phục hồi phải bảo vệ cả bằng chứng còn lại sau sự cố, không chỉ bản sao được chọn.

- **Nguồn không phải đích thử nghiệm:** Hồ sơ thiết kế phải yêu cầu bản gốc và các thế hệ sao lưu được giữ nguyên; một lần thử không được làm thay đổi nguồn.
- **Không tự trộn các thế hệ:** Bộ mới bị thiếu không được “vá” bằng tệp bất kỳ từ bộ cũ chỉ vì tên giống nhau. Mọi đề xuất kết hợp phải có chứng minh phiên bản và ranh giới nhất quán riêng.
- **Tách miền lỗi:** Bản sao chịu cùng rủi ro thiết bị, quyền ghi hoặc lỗi quản trị với nguồn chưa đem lại mức độc lập cần thiết. Kế hoạch cần mô tả bản độc lập và quyền truy cập giới hạn.
- **Giữ thế hệ đủ lâu:** Thời gian phát hiện lỗi có thể dài hơn một chu kỳ sao lưu. Cần giữ đủ lịch sử để còn điểm sạch khi phát hiện lỗi muộn.
- **Giữ phụ thuộc của bộ:** Không coi từng phần trong chuỗi bản nền–nhật ký là độc lập; thời hạn lưu phải bao trùm toàn bộ những gì cần để phục hồi mốc được quảng bá.
- **Không dọn theo kết quả học tập:** Việc B7 được chọn không cho phép xóa B6, B8 hoặc phiên bản tệp cũ. B8 vẫn có thể chứa bằng chứng cần phân tích.
- **Bảo vệ nội dung nhạy cảm:** Trong hệ thống thật, quyền đọc bản sao và chính sách lưu phải phù hợp dữ liệu gốc. Bài không đưa dữ liệu thật vào ví dụ và không yêu cầu thu thập nó.

Một chính sách lưu cần nêu số thế hệ hoặc khoảng thời gian theo mục tiêu nghiệp vụ, dung lượng dự kiến, độ trễ phát hiện lỗi, thời hạn bắt buộc và người có thẩm quyền quyết định. Không có một số ngày duy nhất phù hợp mọi ứng dụng Python.

## 9. Phiếu kế hoạch và điều kiện dừng

Mẫu dưới đây chỉ dùng để ghi quyết định thiết kế. Không chứa câu lệnh hoặc hướng dẫn tác động lên dịch vụ.

```text
Mã kịch bản:
Phạm vi dữ liệu tổng hợp được phép đánh giá:
Sự cố giả định và thời điểm bắt đầu tính:
Mục tiêu RPO / RTO:
Bộ ứng viên và mốc dữ liệu đã chứng minh:
Bằng chứng ghép DB – tệp – lược đồ – bản phát hành:
Điều kiện cô lập và bảo toàn nguồn cần có nếu thử nghiệm được duyệt riêng:
Các cổng xác minh và tiêu chí đạt:
Giới hạn tác dụng phụ / phần ngoài phạm vi:
Thời lượng dự kiến từng giai đoạn và dự phòng:
Người chịu trách nhiệm dữ liệu / người phê duyệt kết luận:
Điều kiện dừng và bằng chứng cần bổ sung:
Kết luận: đạt hồ sơ / không đạt / chưa đủ bằng chứng:
```

Ví dụ điều kiện dừng: nguồn gốc không rõ; thiếu phiên bản tệp bắt buộc; mốc DB và tệp không giải thích được; không có bằng chứng tương thích; không bảo đảm cô lập tác dụng phụ; hoặc không đáp ứng mục tiêu thời gian. Dừng đánh giá và nêu điều cần bổ sung thay vì chọn một bộ không đáng tin chỉ để đạt RTO.

Nếu kế hoạch phục hồi có vấn đề, hướng an toàn là giữ nguyên các hiện vật, ghi rõ sai lệch và chuyển quyết định cho người có trách nhiệm. Không hứa rằng có thể hoàn tác mọi thay đổi sau khi dịch vụ đã nhận dữ liệu mới; chính vì vậy, việc đưa vào phục vụ cần cổng phê duyệt riêng, ngoài phạm vi bài.

## Bài thực hành

Chỉ dùng dữ kiện trong bài, trả lời bằng văn bản. Không tạo cơ sở dữ liệu hoặc tệp thực hành.

1. B6, B7 và B8 có phù hợp làm ứng viên theo hồ sơ đã cho không? Với bộ có mốc nhất quán, tính khoảng mất dữ liệu và so với RPO. **Đầu ra:** bảng ba dòng gồm bộ, tính nhất quán, cửa sổ mất dữ liệu có thể tính và kết luận so với mục tiêu 15 phút.
2. Vì sao không dùng D 10:24 UTC để tính độ mới của B7? Có biết chính xác số bản ghi bị mất không? **Đầu ra:** hai phép tính dùng hai mốc 10:20/10:24, chỉ rõ phép tính đúng và một câu nêu giới hạn suy luận từ cửa sổ thời gian.
3. Đối chiếu B7: số thẻ, số tệp bắt buộc, tổng byte, trạng thái thẻ, quan hệ tệp và bốn ca quyền đọc có khớp không? **Đầu ra:** phiếu đối soát các mục trên, ghi bằng chứng và đạt/không đạt cho từng nhóm.
4. Một bản ghi quan sát khác ghi O-101/V1, 20 byte, thay cho O-101/V2; tổng tệp vẫn bằng hai. Lớp kiểm tra nào phát hiện? Có được ghi đè nhãn kỳ vọng để chấp nhận không? **Đầu ra:** biên bản sai lệch gồm quan hệ bị vi phạm, cổng dừng và cách bảo toàn bằng chứng trên giấy.
5. Kịch bản thời gian dự kiến sau đây có đáp ứng RTO không? Nếu chờ bổ sung bằng chứng thêm chín phút thì kết luận thay đổi thế nào? **Đầu ra:** tổng thời lượng, giờ sẵn sàng, biên so với 60 phút cho từng kịch bản và kết luận chấp nhận hoặc dừng duyệt đạt mục tiêu.
6. Viết kết luận ngắn, phân biệt đạt hồ sơ với kiểm thử phục hồi thực tế, đồng thời nêu phần tác vụ nền chưa được đánh giá. **Đầu vào:** B7 và kịch bản thời gian ban đầu. **Đầu ra:** kết luận kèm vai trò duyệt trong mô hình và ít nhất hai điều kiện dừng từ phiếu mẫu, không đề nghị thao tác thật.

**Thời lượng dự kiến, liên tiếp không chồng lấn:**

| Giai đoạn trong mô hình | Khoảng thời gian UTC ngày D | Số phút |
| --- | --- | --- |
| Nhận diện, đánh giá, chọn bộ | 10:30–10:37 | 7 |
| Chuẩn bị điều kiện theo kế hoạch | 10:37–10:47 | 10 |
| Tái dựng theo giả định kịch bản | 10:47–11:05 | 18 |
| Xác thực và đối soát | 11:05–11:20 | 15 |
| Đánh giá chấp thuận sẵn sàng | 11:20–11:26 | 6 |

Đây là bảng giả định để làm phép tính, không phải nhật ký một lần khôi phục đã chạy.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án sáu bài thực hành sau khi đã tự đối chiếu</summary>

### Chọn bộ và tính độ mới

**Bài 1 — Chọn bộ.**

- **B6:** Hồ sơ nhất quán nhưng khoảng mất dữ liệu tiềm năng là 30 phút, vượt mục tiêu 15 phút. Có thể ghi nhận là phương án cũ hơn, không được tuyên bố đáp ứng RPO đã đặt.
- **B7:** Hồ sơ C7 đầy đủ; khoảng mất dữ liệu tiềm năng là 10 phút, nằm trong mục tiêu. Đây là ứng viên phù hợp với dữ kiện của bài.
- **B8:** Chưa đủ một bộ nhất quán, có tham chiếu tệp bắt buộc không được giải quyết và mốc không đồng bộ. Không dùng giờ DB riêng lẻ để quảng bá một RPO cho cả ứng dụng. Nhãn “hoàn tất” không khắc phục lỗi này.

**Bài 2 — Chọn đúng mốc.**

B7 hoàn tất hiện vật lúc 10:24 nhưng bảo vệ trạng thái đến 10:20. Lấy 10:24 sẽ cho kết quả sai là sáu phút. Không có lịch giao dịch sau 10:20 nên không thể tính chính xác số hàng hoặc nội dung bị mất; mười phút là cửa sổ mất dữ liệu tiềm năng, không phải số giao dịch đã mất.

Phép tính đúng: 10:30 − 10:20 = 10 phút; phép tính dùng nhầm mốc hoàn tất: 10:30 − 10:24 = 6 phút. Chênh lệch này cho thấy thời gian tạo hiện vật không chứng minh được độ mới của dữ liệu bên trong.

### Kiểm tra tính đúng của B7

**Bài 3 — Đối soát đầy đủ.**

Hai mã thẻ khác nhau; một công khai và một bản nháp. Hai tham chiếu giải quyết tới O-101/V2 và O-202/V1. Tổng dung lượng là **20 + 12 = 32 byte**. Nhãn toàn vẹn, lược đồ S4, bản phát hành R4 và các ca A–D khớp hồ sơ. Kết luận là **đạt đối chiếu hồ sơ theo giả định đã cho**.

**Bài 4 — Sai phiên bản dù đủ số lượng.**

Trường hợp O-101/V1 bị phát hiện ở lớp quan hệ DB–tệp và so khớp phiên bản trong danh mục, dù số lượng tệp và tổng byte có thể không đổi. Không được thay nhãn kỳ vọng hoặc sửa dữ liệu nguồn để biến sai lệch thành đạt. Cần ghi nhận không đạt và bảo toàn bằng chứng.

Biên bản phải nêu D-01 yêu cầu O-101/V2 nhưng quan sát là O-101/V1, dừng tại cổng quan hệ DB–tệp; giữ nguyên cả nhãn kỳ vọng lẫn bản ghi quan sát để truy vết nguyên nhân, không sửa cho chúng giống nhau.

### Kiểm tra thời gian

**Bài 5 — Đối chiếu RTO.**

```text
Tổng dự kiến = 7 + 10 + 18 + 15 + 6 = 56 phút
Biên so với RTO = 60 − 56 = 4 phút
Nếu phát sinh thêm 9 phút: 56 + 9 = 65 phút > 60 phút
```

Kịch bản ban đầu dự kiến sẵn sàng lúc D 11:26 UTC, nằm trong RTO với biên bốn phút. Kịch bản thêm chín phút dự kiến sẵn sàng lúc 11:35, không đáp ứng mục tiêu. Không bỏ xác thực hay phê duyệt để làm số liệu đẹp hơn. Cần điều chỉnh kế hoạch và kiểm chứng riêng, không sửa lại mục tiêu sau khi biết kết quả mà vẫn gọi là đạt mục tiêu ban đầu.

Biên của biến thể chờ thêm là 60 − 65 = −5 phút, tức vượt mục tiêu năm phút; đây không phải lý do bỏ bớt một cổng đánh giá.

**Bài 6 — Kết luận có giới hạn và điều kiện dừng.**

**Kết luận mẫu:** “B7 đạt đối chiếu hồ sơ tổng hợp C7 với cửa sổ mất dữ liệu tiềm năng 10 phút. Thời gian phục hồi theo giả định là 56 phút, đáp ứng các mục tiêu 15/60 phút trên giấy. Chưa thực hiện sao lưu hoặc phục hồi thực tế; chưa đo hiệu năng, chưa đánh giá khả năng tiếp tục tác vụ nền và không có quyết định đưa dịch vụ thật vào hoạt động.”

Người duyệt kết luận mô hình chỉ xem xét phạm vi trên giấy. Hai điều kiện dừng có thể chọn là thiếu/sai phiên bản tệp bắt buộc và chưa chứng minh cô lập tác dụng phụ hoặc phạm vi phê duyệt; cả hai đã có trong phiếu mẫu vì tính đầy đủ và giới hạn thẩm quyền không được suy ra từ thời gian đạt.

</details>

## Lỗi thường gặp và cách sửa

| Nhận định dễ mắc | Vì sao không đủ | Cách ghi kết luận đúng hơn |
| --- | --- | --- |
| “Công việc hoàn tất nên bản sao dùng được” | Chưa có bằng chứng cấu trúc và nghiệp vụ | “Hiện vật có mặt; chờ xác minh các lớp còn lại” |
| “Chọn DB mới nhất và tệp mới nhất” | Có thể ghép sai trạng thái | “Chọn bộ có ranh giới phối hợp đã chứng minh” |
| “Cùng tên tệp là cùng dữ liệu” | Nội dung và phiên bản có thể khác | “Đối chiếu mã, phiên bản và toàn vẹn” |
| “Có hai tệp nên đủ hai tham chiếu” | Có thể thiếu một tệp và thừa tệp khác | “Kiểm tra từng quan hệ bắt buộc” |
| “Dấu toàn vẹn khớp là ứng dụng đúng” | Không chứng minh quyền truy cập hay quy tắc nghiệp vụ | “Kiểm tra cả cấu trúc và hành vi theo tiêu chí” |
| “Thử trên nguồn sẽ nhanh hơn” | Có thể mất dữ liệu còn lại và bằng chứng | “Nguồn được giữ nguyên; chỉ lập kế hoạch cho môi trường tách biệt” |
| “Tính RTO từ lúc bắt đầu nạp dữ liệu” | Bỏ quên thời gian đã gián đoạn trước đó | “Tính từ mốc sự cố theo quy ước đã công bố” |
| “Đạt một lần là bảo đảm mãi mãi” | Phiên bản, dung lượng và phụ thuộc thay đổi | “Gắn bằng chứng với phiên bản, quy mô, thời điểm và giới hạn cụ thể” |

Kế hoạch cần được xem lại khi thay đổi lược đồ, cách lưu tệp, bản phát hành Python hoặc phụ thuộc, cơ chế hàng đợi, mã hóa, dung lượng và mục tiêu nghiệp vụ. Điều cần duy trì không chỉ là lịch sao lưu, mà là **khả năng chứng minh một bộ dữ liệu đầy đủ, nhất quán, được bảo toàn và có thể phục hồi trong mục tiêu đã thống nhất**.

## Câu hỏi tự kiểm tra

1. Vì sao nhân bản và lịch sử mã nguồn không tự thay thế một bộ sao lưu dữ liệu ứng dụng?
2. Mốc phối hợp giống tên nhau trong DB và danh mục tệp đã đủ chứng minh nhất quán chưa? Cần thêm loại bằng chứng nào?
3. Phân biệt mục tiêu RPO/RTO với cửa sổ mất dữ liệu và thời gian phục hồi của một kịch bản. Tại sao phải ghi cả hai nhóm?
4. Vì sao dấu toàn vẹn khớp vẫn chưa chứng minh đúng nghiệp vụ hoặc đúng nguồn gốc?
5. Điều gì có thể xảy ra nếu coi hàng đợi là bộ nhớ đệm và mặc định cho phép tác vụ nền tiếp tục sau khi DB đã đối chiếu đạt?
6. Khi phát hiện tệp không có tham chiếu hoặc chưa có bằng chứng tương thích R4–S4, người rà soát được kết luận gì và không được tự làm gì?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. **Không thay thế:** Nhân bản có thể truyền cả thay đổi sai, còn kho mã không tự chứa dữ liệu người dùng. Cần điểm dữ liệu độc lập cùng lịch sử đủ lâu và bằng chứng đầy đủ của cả bộ.
2. **Chưa đủ:** Nhãn chỉ nhận diện mốc. Cần bằng chứng ranh giới nghiệp vụ bao trùm nguồn ghi, giao dịch dở và tác vụ nền, cùng đối chiếu từng đối tượng/phiên bản, vì hai nhãn giống nhau không tự tạo giao dịch phân tán.
3. **Mục tiêu là ngưỡng chấp nhận; kết quả là giá trị đối chiếu:** RPO so với cửa sổ mất dữ liệu, RTO so với thời gian gián đoạn tính theo quy ước. Ghi riêng giúp không đổi mục tiêu sau khi biết kết quả và không quảng bá dự tính thành kết quả đo.
4. **Toàn vẹn không chứng minh mọi lớp:** Một bản đã sai nghiệp vụ vẫn có dấu băm khớp; một danh mục chuẩn bị sửa cùng hiện vật cũng không đáng tin. Do đó phải đánh giá nguồn gốc chuẩn đối chiếu, quan hệ dữ liệu và các ca nghiệp vụ/quyền đọc riêng biệt.
5. **Có thể lặp hoặc bỏ sót tác dụng phụ:** Hệ thống ngoài không lùi trạng thái cùng DB nên một thông báo đã gửi có thể bị coi là chưa gửi. Bài chỉ ghi phần này chưa đánh giá và ngoài phạm vi; cần bằng chứng đối soát và phê duyệt riêng, không cho phép thực thi từ hồ sơ đạt.
6. **Phân biệt chênh lệch với thiếu bằng chứng:** Tệp chưa được tham chiếu cần được ghi nhận và phân loại, không tự xóa; thiếu bằng chứng tương thích phải ghi chưa đủ bằng chứng, không mặc định đạt. Giữ nguyên dữ kiện giúp người có trách nhiệm quyết định mà không mất dấu vết.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ mọi dữ kiện là tổng hợp tự sở hữu, hoạt động chỉ đọc/đối chiếu trên giấy và không có đích lưu trữ hay kết nối thật.
- [ ] Liệt kê đủ DB, danh mục phiên bản tệp, lược đồ và bản phát hành thuộc cùng bộ được chọn.
- [ ] Chỉ ra bằng chứng ranh giới nhất quán, không dùng nhãn giống nhau hoặc giờ hoàn tất để thay thế.
- [ ] Đối chiếu từng tham chiếu bắt buộc theo cả mã đối tượng và phiên bản; phát hiện được biến thể O-101/V1.
- [ ] Đối chiếu nhãn toàn vẹn với chuẩn tin cậy trong mô hình và nêu rõ nhãn H- không phải dấu băm thật đã tính.
- [ ] Kiểm tra hai thẻ, hai tệp bắt buộc, 32 byte và trạng thái một công khai/một bản nháp thay vì chỉ nhìn tổng tệp.
- [ ] Đối chiếu đủ ca A–D, gồm từ chối truy cập và mã thẻ không tồn tại; không suy diễn từ việc dữ liệu đọc được.
- [ ] Tính 10 phút từ mốc 10:20, đối chiếu RPO 15 phút và không suy ra số giao dịch mất khi thiếu lịch giao dịch.
- [ ] Tính đủ năm giai đoạn thành 56 phút, đối chiếu RTO 60 phút và ghi biến thể 65 phút không đạt.
- [ ] Ghi điều kiện dừng, vai trò duyệt kết luận mô hình và phần tác vụ nền/tác dụng phụ ngoài phạm vi; không coi là phê duyệt vận hành.
- [ ] Giữ nguyên nguồn và mọi thế hệ trong hồ sơ; ghi chênh lệch thay vì xóa, vá bộ hoặc sửa nhãn kỳ vọng để đạt.
- [ ] Chỉ kết luận đạt đối chiếu hồ sơ tổng hợp, không khẳng định đã sao lưu, phục hồi, đo hiệu năng hoặc cho dịch vụ thật hoạt động.

## Tài liệu tham khảo

- [PostgreSQL 17 — Backup and Restore](https://www.postgresql.org/docs/17/backup.html): Tra cứu phạm vi các phương thức sao lưu và yêu cầu phục hồi ở mức hệ quản trị.
- [PostgreSQL 17 — SQL Dump](https://www.postgresql.org/docs/17/backup-dump.html): Tra cứu tính nhất quán và phạm vi bản sao logic, tránh suy rộng sang dữ liệu tệp ngoài DB.
- [PostgreSQL 17 — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/17/continuous-archiving.html): Tra cứu quan hệ bản nền–WAL và điều kiện chuỗi nhật ký phục vụ mốc phục hồi.
- [Python 3.13 — sqlite3.Connection.backup](https://docs.python.org/3.13/library/sqlite3.html#sqlite3.Connection.backup): Tra cứu năng lực và giới hạn API sao lưu SQLite ở tầng thư viện Python; không yêu cầu gọi API trong bài.
- [SQLite — How To Corrupt An SQLite Database File](https://www.sqlite.org/howtocorrupt.html#_backup_or_restore_while_a_transaction_is_active): Tra cứu cảnh báo sao lưu/phục hồi khi giao dịch hoạt động để đánh giá rủi ro sao chép tệp tùy tiện.
