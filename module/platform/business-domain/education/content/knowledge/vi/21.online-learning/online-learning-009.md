# Đối soát sinh viên đã rút học phần còn trong lớp trực tuyến

> **Trọng tâm bài học:** Đối soát quyền trực tuyến của đúng lần đăng ký đã rút, theo cơ sở, chương trình áp dụng cho khóa và phiên bản chính sách tại thời điểm đánh giá. **Nguyên tắc cốt lõi:** Chỉ kết thúc phần quyền không còn căn cứ hợp lệ, bảo toàn bằng chứng học tập và xác minh quyền thực tế ở đích trước khi đóng hồ sơ.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi khi xác định phạm vi thu hồi quyền.
- Xác định quyền mong đợi từ quyết định rút, thời điểm hiệu lực và các căn cứ quyền độc lập còn hạn.
- Phân loại thừa quyền, thiếu quyền, không sai lệch và chưa đủ bằng chứng từ dữ liệu SIS/LMS có phiên bản.
- Thiết kế quy trình kiểm tra lại trước hành động, thu hồi đúng phạm vi và xác minh các cửa truy cập liên quan.
- Lập hồ sơ đối soát có bằng chứng đóng, trách nhiệm xử lý ngoại lệ và chỉ số độ trễ không làm thay đổi quyết định học vụ.

## 1. Vấn đề nghiệp vụ và kết quả cần đạt

Một sinh viên đã rút học phần trong hệ thống quản lý đào tạo nhưng vẫn xuất hiện trong lớp trên hệ thống quản lý học tập trực tuyến (LMS). Nếu chỉ xóa tên khỏi danh sách LMS, cơ sở đào tạo có thể vô tình xóa bài nộp cần lưu, chặn một lần đăng ký mới hợp lệ hoặc bỏ sót phiên truy cập đang còn hiệu lực. Ngược lại, nếu chỉ chờ đồng bộ lại, sinh viên có thể tiếp tục xem tài liệu, tham gia buổi học hoặc nộp bài ngoài phạm vi được phép.

Bài toán cần giải không phải là “hai danh sách có bằng nhau không”, mà là:

> Tại một thời điểm xác định, theo chương trình và chính sách đang áp dụng, sinh viên còn căn cứ nào để có quyền gì trên từng tài nguyên trực tuyến? Quyền thực tế có đúng căn cứ đó không?

Một quy trình đối soát đạt yêu cầu phải:

- Nhận diện đúng **lần đăng ký** đã rút, lớp học phần, kỳ học và lớp LMS liên quan.
- Phân biệt rút đã có hiệu lực với đơn xin rút còn chờ, rút có hiệu lực trong tương lai và quyết định bị thu hồi.
- Thu hồi đúng quyền phát sinh từ lần đăng ký đã rút, không cắt các quyền hợp lệ khác.
- Giữ lại bằng chứng học tập và lịch sử học vụ theo chính sách; không coi thu hồi quyền là xóa hồ sơ.
- Có bằng chứng xác nhận quyền đã thay đổi ở đích, thay vì chỉ có thông báo “đã gửi yêu cầu”.
- Chỉ rõ ai xử lý ngoại lệ và khi nào hồ sơ đối soát được đóng.

Đây là nội dung phân tích nghiệp vụ giáo dục thuộc `BUSINESS_DOMAIN_EDUCATION`, không trình bày lại kỹ thuật BA cơ bản. Các mã, thời hạn và quy định minh họa dưới đây là **giả định cho một cơ sở đào tạo hư cấu**, không phải quy định học vụ chung.

## 2. Định danh đúng trước khi so sánh

### 2.1. Những đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ minh họa |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình | `HP-DL201`: Cơ sở dữ liệu |
| Lớp học phần | Một lần mở dạy học phần, có giảng viên, lịch, chỉ tiêu | `LHP-DL201-01` |
| Kỳ học | Phạm vi thời gian tổ chức đào tạo | `HK-2027-2` |
| Lần đăng ký | Quan hệ đăng ký cụ thể của sinh viên với lớp học phần | `DK-041`, có trạng thái và phiên bản riêng |
| Lớp trực tuyến | Không gian trên LMS dùng để tổ chức hoạt động học | `LMS-880` |
| Lần thi | Một lượt dự thi/đánh giá được định danh riêng | `LT-041-1`; không phải `DK-041` |
| Chương trình áp dụng | Phiên bản chương trình được giao cho sinh viên/khóa | `CT-CNTT-K26.1` |
| Căn cứ cấp quyền | Lý do hợp lệ để được sử dụng một phạm vi tài nguyên | Đăng ký còn hiệu lực, vai trò trợ giảng, ngoại lệ có hạn |

Một học phần có thể mở nhiều lớp trong cùng kỳ. Một sinh viên có thể có lần đăng ký đã rút rồi đăng ký lại, hoặc học lại ở kỳ sau. Một lớp LMS có thể ghép nhiều lớp học phần. Vì vậy, khóa đối soát không được chỉ là `mã sinh viên + mã học phần` hoặc tên hiển thị của lớp.

Khóa nghiệp vụ tối thiểu để truy vết thường gồm:

`cơ sở đào tạo + mã sinh viên + mã lần đăng ký + mã lớp học phần + mã kỳ học`.

Sau đó mới tra ánh xạ tới `LMS + mã lớp LMS + nhóm/hoạt động được cấp quyền`. Một lần đăng ký có thể cấp quyền tới nhiều tài nguyên; nhiều lần đăng ký có thể góp quyền vào cùng một không gian LMS. Định danh tài khoản LMS cũng cần gắn với định danh sinh viên đã được xác minh, không ghép chỉ bằng email hoặc họ tên.

### 2.2. “Còn trong lớp” có nhiều nghĩa

| Quan sát | Có đủ kết luận sai lệch không? | Cần kiểm tra thêm |
|---|---|---|
| Tên vẫn nằm trong báo cáo lịch sử thành viên | Không | Đây là danh sách lịch sử hay danh sách đang có quyền? |
| Thành viên bị vô hiệu hóa nhưng bài nộp vẫn còn | Không nhất thiết | Có còn đăng nhập, xem, nộp bài hoặc truy cập buổi học được không? |
| Thành viên hiện trạng thái đang hoạt động | Có dấu hiệu | Có lần đăng ký khác hoặc vai trò độc lập còn hợp lệ không? |
| Không còn tên trong danh sách lớp nhưng mở liên kết bài học vẫn được | Có thể còn sai lệch quyền | Phiên đang mở, liên kết công khai, quyền nhóm hoặc hệ thống tích hợp |
| Có tên với vai trò trợ giảng | Không tự động là lỗi | Vai trò này được cấp độc lập hay phát sinh từ đăng ký đã rút? |

Đầu ra đối soát phải nói rõ phạm vi: quyền xem nội dung, nộp bài, dự buổi học trực tuyến, tham gia đánh giá hay chỉ còn hồ sơ lưu trữ. Không dùng một trường `isMember` để thay cho toàn bộ quyền truy cập.

## 3. Đặt chính sách vào bối cảnh cơ sở đào tạo

### 3.1. Bộ chính sách giả định để xuyên suốt ví dụ

Cơ sở đào tạo A áp dụng cho sinh viên khóa K26 chương trình `CT-CNTT-K26.1`. Để phân tích tình huống trong bài, giả định có các tài liệu đã được phê duyệt sau:

| Tài liệu giả định | Quy tắc dùng trong bài |
|---|---|
| `HV-A-2027.1`, hiệu lực từ 01/01/2027 | Chỉ quyết định rút được phê duyệt, chưa bị thu hồi và đã đến thời điểm hiệu lực mới làm kết thúc quyền học từ lần đăng ký đó |
| `LMS-A-2027.1`, hiệu lực từ 01/01/2027 | Từ thời điểm rút có hiệu lực, dừng quyền học và quyền nộp mới do lần đăng ký đó cấp; không tự động xóa dữ liệu học tập |
| `LMS-A-2027.1` | Ngưỡng xử lý kỹ thuật cho thu hồi quyền là 10 phút; vượt ngưỡng phải mở sự cố. Đây không phải thời gian được phép học thêm |
| `LT-A-2027.1` | Giữ bài nộp, điểm thành phần và nhật ký liên quan theo lịch lưu trữ được cơ sở phê duyệt; tài khoản sinh viên không còn quyền sửa sau mốc rút |
| `KT-A-2027.1` | Quyền thi, quyền phúc khảo và quyền tra cứu kết quả được xét riêng theo hồ sơ; ngoại lệ cần người có thẩm quyền phê duyệt, có phạm vi và ngày hết hạn |

Các thời điểm trong tình huống dùng múi giờ `Asia/Ho_Chi_Minh` (UTC+07:00). Hệ thống có thể lưu UTC nhưng phải trình bày rõ múi giờ cho người xử lý. Quy tắc so sánh thời điểm cũng phải rõ: với bộ chính sách này, quyền đăng ký kết thúc khi `thời điểm đánh giá >= thời điểm rút có hiệu lực`.

Trong triển khai thực tế, phải thay bộ giả định bằng tài liệu của đúng cơ sở, bậc/hệ đào tạo, khóa và kỳ học. Nếu chưa rõ chính sách nào áp dụng, đưa hồ sơ vào hàng cần xác minh, không tự chọn quy định của cơ sở khác hoặc mặc định bản mới nhất.

### 3.2. Không suy ra hậu quả học vụ từ trạng thái LMS

Rút học phần khác với hủy lớp học phần, thôi học, tạm dừng học, chuyển lớp và hủy một đơn xin rút. Mỗi loại có phạm vi khác nhau. Trong bài này, đối tượng chính là **rút một lần đăng ký**.

- Rút `DK-041` không có nghĩa là xóa `HP-DL201` khỏi chương trình của sinh viên.
- Mất quyền trên LMS không chứng minh học phí đã được hoàn hoặc nghĩa vụ tài chính đã hết.
- Bài nộp còn lưu không có nghĩa là sinh viên được công nhận hoàn thành học phần.
- Kết quả ở lần thi cũ hoặc quyết định công nhận tín chỉ không tự động mất hiệu lực vì rút một lần đăng ký mới.
- Việc một sinh viên có phải học lại hay đã đáp ứng điều kiện tiên quyết phải được xác định theo chương trình được áp dụng cho người đó và hồ sơ học vụ chính thức, không dựa vào tên có còn trong LMS.

Quy trình đối soát quyền không được tự sửa điểm, công nhận tín chỉ, nghĩa vụ học phí hay kết quả xét tốt nghiệp. Nếu phát hiện xung đột ở các miền này, tạo việc cần phối hợp với đơn vị sở hữu hồ sơ tương ứng.

## 4. Nguồn sự thật và dữ liệu phải có

### 4.1. Mỗi nguồn chịu trách nhiệm một phần

| Thông tin | Nguồn có thẩm quyền trong mô hình giả định | Vai trò của LMS |
|---|---|---|
| Lần đăng ký và quyết định rút có hiệu lực | Hệ thống quản lý đào tạo (SIS) | Nhận và phản ánh quyền học |
| Chương trình áp dụng cho sinh viên | Hồ sơ chương trình/học vụ trong SIS | Không tự quyết điều kiện tiên quyết |
| Ánh xạ lớp học phần sang lớp, nhóm LMS | Danh mục ánh xạ được đơn vị đào tạo xác nhận | Cung cấp mã lớp, nhóm thực tế |
| Quyền và thành viên hiện tại trên LMS | LMS | Nguồn quan sát trạng thái đích |
| Vai trò trợ giảng hoặc quyền đặc biệt | Hồ sơ phân quyền có phê duyệt | Thực thi trong phạm vi được cấp |
| Bài nộp, nhật ký học tập | LMS hoặc kho lưu trữ theo quy định | Lưu bằng chứng, không quyết định trạng thái đăng ký |
| Lần thi, phúc khảo, công nhận tín chỉ | Phân hệ khảo thí/học vụ có thẩm quyền | Có thể là nơi tổ chức một phần hoạt động |

Không chọn một hệ thống làm nguồn đúng cho mọi trường. Ví dụ: SIS biết sinh viên đã rút; LMS mới cho biết quyền thực tế đã bị chặn hay chưa.

### 4.2. Hồ sơ đối soát tối thiểu

**Phía học vụ:** cơ sở đào tạo, mã sinh viên, lần đăng ký, lớp học phần, kỳ học, trạng thái đăng ký, mã quyết định, thời điểm phê duyệt, thời điểm có hiệu lực, phiên bản bản ghi và chương trình áp dụng.

**Phía quyền trực tuyến:** định danh tài khoản LMS, lớp/nhóm/hoạt động, vai trò, căn cứ cấp quyền, thời điểm bắt đầu/kết thúc quyền, trạng thái thực tế, thời điểm quan sát và hệ thống tích hợp liên quan.

**Phía đối soát:** mã hồ sơ, thời điểm đánh giá, phiên bản chính sách, phiên bản ánh xạ, độ mới của dữ liệu, sai lệch, tác động, người phụ trách, hành động dự kiến, kết quả thực thi và bằng chứng xác minh.

**Phía tích hợp:** mã sự kiện, phiên bản lần đăng ký mà sự kiện đại diện, thời điểm phát sinh/nhận/xử lý, lần thử và lỗi gần nhất. Thời điểm nhận không thay thế thời điểm hiệu lực; một sự kiện đến muộn không được làm đảo ngược quyết định mới hơn.

Không cần sao chép toàn bộ bài nộp hoặc hồ sơ tài chính vào báo cáo quyền. Mặc định chỉ dùng mã nội bộ và thông tin đủ để xử lý; danh sách chứa thông tin sinh viên phải giới hạn cho người có nhiệm vụ.

## 5. Xây dựng trạng thái mong đợi

### 5.1. Tách trạng thái học vụ khỏi trạng thái đồng bộ

Hai trục trạng thái phải độc lập:

| Trục | Các trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Học vụ | Đang học, chờ duyệt rút, rút được duyệt chưa hiệu lực, đã rút, được khôi phục | Thể hiện quyết định học vụ |
| Thực thi quyền | Chưa đến hạn, chờ thu hồi, đang thử lại, đã thu hồi và xác minh, cần xử lý thủ công | Thể hiện tình trạng ở đích |

Sinh viên có thể đã rút về mặt học vụ nhưng đang chờ xử lý quyền. Không đổi trạng thái học vụ về “đang học” chỉ để làm cho báo cáo hai hệ thống hết lệch. Ngược lại, yêu cầu thu hồi được xếp hàng thành công chưa đủ để đánh dấu “đã thu hồi”.

### 5.2. Quyền mong đợi là hợp của các căn cứ còn hiệu lực

Với sinh viên `s`, tài nguyên `r` và thời điểm `t`:

```text
Căn cứ hợp lệ(s, r, t)
  = các căn cứ đã được phê duyệt, đúng đối tượng/phạm vi,
    đã bắt đầu hiệu lực, chưa kết thúc và chưa bị thu hồi tại t.

Quyền mong đợi(s, r, t)
  = hợp các quyền mà từng căn cứ hợp lệ cấp cho r.

Rút một lần đăng ký
  = kết thúc căn cứ do lần đăng ký đó tạo ra,
    không mặc nhiên kết thúc mọi căn cứ khác của sinh viên.
```

Việc lấy hợp phải làm ở mức quyền và tài nguyên cụ thể. Một quyền phúc khảo chỉ cho phép xem bài và gửi yêu cầu phúc khảo, không tự bao gồm quyền học hoặc nộp bài mới. Vai trò trợ giảng cũng phải được xét theo quyết định cấp vai trò độc lập, không được giữ chỉ vì tài khoản đang có nhãn “trợ giảng” trên LMS.

### 5.3. Bảng quyết định rút gọn

| Học vụ tại thời điểm đánh giá | Căn cứ khác trên cùng tài nguyên | Quyền mong đợi |
|---|---|---|
| Đơn rút còn chờ duyệt | Không | Giữ quyền của đăng ký nếu đăng ký vẫn hiệu lực |
| Rút đã duyệt, thời điểm hiệu lực chưa đến | Không | Chưa thu hồi trước hạn; lên lịch xử lý đúng mốc |
| Rút đã hiệu lực | Không | Không còn quyền học từ lần đăng ký đó; giữ hồ sơ theo chính sách |
| Rút đã hiệu lực | Lần đăng ký khác đang học cùng lớp LMS ghép | Giữ phần quyền do lần đăng ký còn hiệu lực; bỏ nhóm/quyền chỉ thuộc đăng ký đã rút |
| Rút đã hiệu lực | Ngoại lệ phúc khảo còn hạn | Chỉ giữ quyền phục vụ phúc khảo trong phạm vi phê duyệt |
| Có quyết định khôi phục đã hiệu lực | Đăng ký được khôi phục hợp lệ | Tính lại quyền theo quyết định mới, không dùng lệnh rút cũ |
| Không xác minh được lần đăng ký hoặc ánh xạ | Chưa rõ | Chưa đủ căn cứ tự động sửa; chuyển xác minh với mức ưu tiên theo rủi ro |

“Không xác minh được” không phải “không có căn cứ”. Đây là khác biệt quan trọng để tránh khóa nhầm quyền của một sinh viên đang học hợp lệ.

## 6. Quy trình đối soát đầu cuối

```mermaid
flowchart TD
    A["Chốt cơ sở, kỳ học và mốc đánh giá"] --> B["Kiểm tra độ mới, độ đầy đủ và ánh xạ"]
    B --> C{"Dữ liệu đủ tin cậy?"}
    C -->|Không| D["Chuyển xác minh; không sửa hàng loạt"]
    C -->|Có| E["Tính hợp các căn cứ quyền còn hiệu lực"]
    E --> F["So với quyền thực tế theo tài nguyên"]
    F --> G{"Có sai lệch cần sửa?"}
    G -->|Không| H["Ghi nhận phù hợp hoặc ngoại lệ có hạn"]
    G -->|Có| I["Đọc lại học vụ và căn cứ ngay trước hành động"]
    I --> J{"Có thay đổi làm khác quyền mong đợi?"}
    J -->|Có| E
    J -->|Không| K["Sửa đúng phạm vi; giữ bằng chứng học tập"]
    K --> L["Xác minh LMS và công cụ tích hợp trong phạm vi"]
    L --> M{"Quyền đúng và hồ sơ cần giữ còn nguyên?"}
    M -->|Có| N["Đóng ca với bằng chứng và thời điểm"]
    M -->|Không| O["Giữ ca mở; giao đầu mối khắc phục phần còn lỗi"]
```

Nhánh xác minh dữ liệu không đồng nghĩa với kết luận sinh viên không có quyền. Vòng tính lại bảo vệ quyết định khôi phục hoặc lần đăng ký mới xuất hiện trước khi thu hồi.

### Bước 1: Chốt phạm vi và độ mới của dữ liệu

Chọn cơ sở, kỳ học, các lớp học phần và thời điểm đánh giá. Ghi lại thời điểm chụp dữ liệu mỗi phía. Nếu hệ thống có mốc đồng bộ, lấy thêm mốc gần nhất mà hệ thống xác nhận đã xử lý hết thay đổi.

Không kết luận từ một ảnh SIS lúc 10:00 và danh sách LMS lúc 09:00 như thể chúng cùng thời điểm. Có hai cách làm rõ:

- Dựng trạng thái của hai phía về cùng mốc khi hệ thống có lịch sử đáng tin cậy.
- Nếu chỉ có hiện trạng, dùng lần đọc gần nhau, kiểm tra các thay đổi phát sinh ở giữa và đọc lại từng ca nghi lệch trước khi sửa.

Nguồn quá cũ, thiếu trang dữ liệu hoặc lỗi truy xuất phải được ghi thành vấn đề dữ liệu. Một bản trích xuất trả về không dòng do lỗi không được coi là mọi sinh viên đều đã rút.

### Bước 2: Ghép định danh và xác định căn cứ

Ghép lần đăng ký với lớp LMS qua danh mục ánh xạ đã xác nhận. Tra các căn cứ còn hiệu lực cho cùng sinh viên trên tài nguyên đó, bao gồm đăng ký khác, vai trò độc lập và ngoại lệ được phê duyệt.

Nếu LMS ghép hai lớp học phần vào một lớp, phải xác định nhóm riêng của mỗi lớp và tài nguyên dùng chung. Nếu lớp LMS đã bị tái sử dụng sai cho kỳ khác, không suy diễn theo tên: tạm dừng sửa tự động với ánh xạ đó để đơn vị đào tạo xác minh.

### Bước 3: Phân loại chênh lệch

| Loại phát hiện | Ví dụ | Hướng xử lý |
|---|---|---|
| Thừa quyền | Đã rút, không còn căn cứ khác, vẫn nộp bài được | Thu hồi đúng quyền và kiểm tra các cửa truy cập liên quan |
| Thiếu quyền | Quyết định khôi phục hợp lệ nhưng LMS vẫn chặn | Cấp lại theo trạng thái mới sau kiểm tra |
| Không sai lệch | Còn tên trong lịch sử nhưng quyền học đã chặn | Giữ hồ sơ, ghi nhận phù hợp |
| Chưa đủ bằng chứng | Ánh xạ thiếu, tài khoản trùng, ảnh dữ liệu cũ | Xác minh dữ liệu; không sửa hàng loạt |
| Ngoại lệ hợp lệ | Chỉ còn quyền xem bài phục vụ phúc khảo có hạn | Giữ đúng phạm vi, theo dõi ngày hết hạn |
| Lỗi thực thi | Yêu cầu thu hồi được nhận nhưng quyền chưa đổi | Thử lại có kiểm soát hoặc xử lý thủ công |

Trong mỗi loại thừa quyền, ghi thời điểm rút có hiệu lực và thời gian lệch. Một ca còn quyền trong 3 phút và một ca còn quyền 3 ngày đều cần khắc phục; ca sau có thể đã vượt ngưỡng vận hành và cần điều tra phạm vi ảnh hưởng.

### Bước 4: Kiểm tra lần cuối trước hành động

Ngay trước khi thu hồi, đọc lại quyết định học vụ và các căn cứ quyền liên quan. Nếu phiên bản đã đổi, phải tính lại thay vì áp dụng kết quả đối soát cũ.

Điều kiện cho hành động tự động cần đủ cụ thể:

```text
Đúng cơ sở + đúng tài khoản + ánh xạ được xác nhận
VÀ rút đã được phê duyệt và có hiệu lực
VÀ quyết định không bị thay thế/thu hồi
VÀ căn cứ cần kết thúc vẫn thuộc lần đăng ký đang xét
VÀ không xóa quyền do căn cứ khác đang cấp
VÀ chính sách cho phép cách thu hồi dự kiến.
```

Nếu chính sách không quy định cách xử lý một ca, chuyển người có thẩm quyền, không biến giả định kỹ thuật thành quy định học vụ.

### Bước 5: Thu hồi quyền, bảo toàn bằng chứng

Ưu tiên kết thúc hoặc vô hiệu hóa căn cứ/quyền theo đăng ký, thay vì xóa tài khoản sinh viên. Nếu LMS chỉ hỗ trợ thao tác trên thành viên lớp, cần xác nhận thao tác có giữ bài nộp, điểm và lịch sử không, đồng thời có ảnh hưởng đến các nhóm/vai trò khác không.

Các điểm cần kiểm tra tùy kiến trúc thực tế:

- Thành viên lớp và nhóm con; quyền xem học liệu, tải tệp, nộp bài và gửi diễn đàn.
- Liên kết lớp học trực tuyến, công cụ thi hoặc dịch vụ tích hợp đang cấp quyền riêng.
- Phiên đăng nhập, bộ nhớ đệm quyền và liên kết trực tiếp. Cách vô hiệu hóa phải theo khả năng hệ thống và tránh đăng xuất toàn bộ tài khoản nếu chỉ cần chặn một lớp.
- Đường truy cập học liệu công khai ngoài LMS. Tài liệu đã được tải xuống không thể mặc nhiên thu hồi từ thiết bị sinh viên; không báo cáo “đã xóa mọi bản sao”.

Nếu có bài nộp sau thời điểm rút, giữ bằng chứng về thời điểm và nguồn tạo, đánh dấu cần xem xét theo chính sách. Không âm thầm xóa, đổi thời gian hay chấp nhận vào điểm chính thức chỉ để làm sạch dữ liệu.

### Bước 6: Xác minh trạng thái đích

Sau khi LMS phản hồi nhận yêu cầu, đọc lại quyền thực tế. Kiểm tra cả quyền qua liên kết trực tiếp hoặc phiên còn mở nếu đây là rủi ro đã xác định và có phương thức kiểm thử được phép. Không cần đăng nhập bằng mật khẩu của sinh viên; có thể dùng báo cáo quyền hiệu lực, chức năng mô phỏng vai trò được kiểm soát hoặc tài khoản kiểm thử đúng phạm vi.

Một hồ sơ chỉ được đánh dấu hoàn tất khi:

1. Quyền thực tế khớp quyền mong đợi theo quyết định học vụ mới nhất.
2. Dữ liệu cần giữ chưa bị mất ngoài chính sách.
3. Các tích hợp trong phạm vi đã có kết quả hoặc ngoại lệ được ghi nhận rõ, không bị che bởi trạng thái thành công của LMS chính.
4. Lưu được bằng chứng gồm thời điểm, phiên bản, kết quả và người/hệ thống thực hiện.

Nếu chỉ thu hồi được một phần, trạng thái là “khắc phục một phần”, không phải “hoàn tất”.

### Bước 7: Phối hợp và đóng hồ sơ

Đơn vị đào tạo xác nhận sự thật học vụ; đơn vị vận hành LMS xử lý quyền; đơn vị khảo thí giải quyết quyền đánh giá/phúc khảo; đơn vị tài chính xử lý học phí nếu có tác động. Một đầu mối đối soát chịu trách nhiệm theo dõi tới khi các phần bắt buộc đã hoàn tất.

Thông báo cho sinh viên nên chỉ rõ lần đăng ký/lớp bị ảnh hưởng, thời điểm và cách phản hồi nếu bị khóa nhầm. Giảng viên chỉ nhận thông tin cần cho tổ chức lớp; không phát tán danh sách lý do rút hoặc dữ liệu học vụ nhạy cảm trong kênh chung.

## 7. Ví dụ hoàn chỉnh: sự kiện đến sai thứ tự

### 7.1. Dữ kiện

Theo bộ chính sách giả định ở mục 3:

- Sinh viên `SV-014` thuộc chương trình `CT-CNTT-K26.1`.
- `DK-041` đăng ký `HP-DL201` trong `LHP-DL201-01`, kỳ `HK-2027-2`; lớp này ánh xạ duy nhất đến `LMS-880`.
- Không có vai trò độc lập, đăng ký khác hoặc ngoại lệ cho `SV-014` trên lớp này.
- Quyết định rút `QR-041`, phiên bản đăng ký `v7`, được duyệt lúc 09:58 ngày 08/03/2027, có hiệu lực lúc 10:00 cùng ngày.
- LMS nhận và xử lý yêu cầu thu hồi `v7` lúc 10:11. Sau đó, một thông điệp cấp quyền cũ `v6` bị xử lý lúc 10:12.
- Đối soát lúc 10:20 đọc lại SIS vẫn là `v7`, đã rút; trên LMS, thành viên đang hoạt động và có quyền nộp bài. Dữ liệu quan sát đủ mới, ánh xạ đã xác nhận.

### 7.2. Phân tích

Quyền học mong đợi của `SV-014` trên `LMS-880` đã kết thúc lúc 10:00. Tại 10:20, việc còn nộp bài được là thừa quyền và đã vượt ngưỡng xử lý 10 phút. Sự kiện `v6` không trở thành đúng chỉ vì được xử lý sau `v7`.

Hành động đúng:

1. Xác nhận `QR-041` và `v7` vẫn là quyết định hiện hành trước khi sửa.
2. Kết thúc căn cứ cấp quyền từ `DK-041`, bảo toàn bài nộp và lịch sử.
3. Xác minh quyền xem/nộp và các tích hợp thuộc phạm vi đã bị chặn theo chính sách.
4. Lưu lỗi thứ tự sự kiện, mở sự cố vượt ngưỡng và ngăn thông điệp cũ tái cấp quyền.
5. Nếu có hoạt động trong khoảng 10:00 đến lúc thực sự chặn, lập danh sách bằng chứng tối thiểu cho người có thẩm quyền xử lý; không tự sửa kết quả học tập.

Biện pháp phòng ngừa về mặt yêu cầu nghiệp vụ: mỗi lần đăng ký phải có phiên bản tăng theo thay đổi được chấp nhận; xử lý lại cùng một yêu cầu không tạo tác động lặp; cập nhật cũ không được ghi đè quyết định mới; sau lỗi phải khôi phục về **trạng thái mong đợi hiện tại**, không phát lại mù quáng mọi lệnh cũ.

Nếu sau đó có quyết định khôi phục `v8` hợp lệ, quyền phải được tính lại theo `v8`. Nếu sinh viên đăng ký lại bằng `DK-099`, đây là căn cứ mới; không được so `v1` của `DK-099` với `v7` của `DK-041` như thể chúng thuộc cùng một chuỗi phiên bản.

### 7.3. Sản phẩm đầu ra và điều kiện đóng ca

Bảng sau là hồ sơ mẫu `HS-DS-041`. **Bổ sung diễn biến giả định:** sau phát hiện 10:20, vận hành đọc lại SIS lúc 10:23 vẫn là `v7`, thực hiện khắc phục và xác minh lúc 10:24 cùng ngày; không có thay đổi chen giữa. Những mốc bổ sung này minh họa đầu ra hoàn chỉnh, không phải kết quả đã có sẵn từ ảnh dữ liệu 10:20.

| Trường hồ sơ | Giá trị/kết quả mẫu |
|---|---|
| Phạm vi | Cơ sở A; `SV-014`; `CT-CNTT-K26.1`; `HK-2027-2`; `DK-041`; `LHP-DL201-01` → `LMS-880` |
| Căn cứ quyết định | `QR-041`, đăng ký `v7`, hiệu lực 10:00; chính sách `HV-A-2027.1`, `LMS-A-2027.1`, `LT-A-2027.1`, `KT-A-2027.1` |
| Quyền mong đợi | Không còn xem/nộp mới hoặc dự hoạt động do `DK-041` cấp; không có căn cứ độc lập khác; dữ liệu học tập được giữ cho người có thẩm quyền |
| Sai lệch tại 10:20 | Vẫn nộp bài được; đã qua 20 phút từ hiệu lực rút, vượt ngưỡng xử lý 10 phút |
| Kiểm tra cuối | 10:23: SIS vẫn `v7`, ánh xạ đúng mã, không phát sinh căn cứ khác |
| Hành động | Kết thúc quyền của `DK-041`; không xóa tài khoản, bài nộp, điểm hoặc nhật ký cần lưu; ngăn thông điệp `v6` tái cấp quyền |
| Bằng chứng đích lúc 10:24 | Báo cáo quyền hiệu lực cho thấy không còn quyền xem/nộp mới; kiểm tra được phép qua liên kết/phiên cũ và công cụ tích hợp trong phạm vi đều bị chặn; hồ sơ học tập vẫn truy xuất được bởi cán bộ được phép |
| Kết quả độ trễ | 24 phút từ hiệu lực rút đến xác minh; không dùng thời điểm nhận yêu cầu 10:11 làm thời điểm hoàn tất |
| Trách nhiệm và trạng thái | Vận hành LMS đóng phần khắc phục sai lệch quyền của `HS-DS-041` lúc 10:24; sự cố sai thứ tự sự kiện vẫn theo dõi riêng đến khi xác minh biện pháp phòng ngừa |
| Việc cần chuyển | Đào tạo/giảng viên được giao xem xét bằng chứng hoạt động sau 10:00 nếu có; chưa tự kết luận hủy bài hoặc sửa điểm |

Các tiêu chí chấp nhận cho sản phẩm này:

- **Cho** `v7` còn hiện hành và không có căn cứ khác, **khi** xử lý lại thông điệp `v6`, **thì** quyền học không được mở lại, vì bản cũ không thay thế quyết định mới.
- **Cho** yêu cầu thu hồi đã được tiếp nhận nhưng quyền nộp còn mở, **khi** lập báo cáo, **thì** ca vẫn mở và có đầu mối xử lý, không ghi “đã thu hồi”.
- **Cho** quyền đã chặn đúng và hồ sơ cần lưu còn nguyên, **khi** có đủ bằng chứng xác minh tại 10:24, **thì** được đóng phần khắc phục sai lệch quyền, đồng thời ghi nhận vi phạm ngưỡng và các việc học vụ còn tách riêng.

### 7.4. Vì sao chọn thiết kế này?

1. **Định danh theo lần đăng ký:** kết quả gắn với `DK-041`, kỳ học và ánh xạ mã để không thu hồi nhầm lần học lại hay lớp cùng tên.
2. **Lấy trạng thái hiện hành thay cho thứ tự đến:** đọc lại `v7` trước hành động và kiểm soát bản cũ ngăn quyền đã rút bị hồi sinh do xử lý chậm.
3. **Tách thu hồi quyền khỏi xóa dữ liệu:** sinh viên mất quyền nộp mới nhưng bằng chứng vẫn phục vụ học vụ, khiếu nại và lưu trữ đúng chính sách.
4. **Đóng bằng bằng chứng đích, không bằng phản hồi nhận lệnh:** cho phép nhận diện lỗi một phần ở công cụ tích hợp và đo đúng độ trễ thực tế.

**Nhánh ngoại lệ:** nếu lần kiểm tra 10:23 phát hiện quyết định khôi phục `v8` đã có hiệu lực, không tiếp tục đầu ra “thu hồi theo `v7`”. Hồ sơ phải ghi phiên bản mới, tính lại quyền và xác minh quyền được khôi phục đúng phạm vi; nếu thông điệp rút cũ đã chặn nhầm thì mở ca thiếu quyền, không sửa lùi quyết định học vụ.

## 8. Các tình huống biên cần kiểm chứng

### 8.1. Lớp LMS ghép và nhiều căn cứ quyền

`DK-051` của sinh viên ở lớp học phần 01 đã rút, nhưng `DK-072` ở lớp học phần 02 vẫn còn hiệu lực; cả hai cùng dùng `LMS-901`.

- Bỏ quyền vào nhóm 01 và các hoạt động chỉ cấp cho `DK-051`.
- Giữ nhóm 02 và tài nguyên dùng chung mà `DK-072` có quyền sử dụng.
- Nếu LMS không phân tách được quyền nhóm như chính sách yêu cầu, ghi nhận hạn chế cấu hình và cần phương án được duyệt, không xóa thành viên toàn lớp cho nhanh.

### 8.2. Đổi lớp, tranh suất cuối và danh sách chờ

Khi đổi lớp, việc rút lớp cũ có thể phụ thuộc vào việc nhận được chỗ ở lớp mới. Nếu mới chỉ có yêu cầu đổi đang chờ vì lớp mới hết chỗ, không được coi đó là quyết định rút đã có hiệu lực. Chỉ trạng thái cam kết chính thức trong SIS mới điều khiển quyền.

Sau rút, việc giải phóng suất và mời người trong danh sách chờ do phân hệ đăng ký điều phối. LMS không phải nơi xác nhận còn chỗ hay chọn người nhận suất cuối. Thành viên LMS còn sót không được chiếm suất trong SIS; xóa thành viên LMS cũng không tự tạo một suất học hợp lệ. Người được nhận từ danh sách chờ chỉ được cấp quyền khi đã có căn cứ đăng ký hiệu lực theo chính sách.

Điều kiện tiên quyết, giới hạn tín chỉ và trùng lịch phải được SIS kiểm tra theo chương trình áp dụng và chính sách đăng ký của sinh viên trước khi chấp nhận đăng ký mới. Quy trình đồng bộ LMS không tự bỏ qua hoặc chạy lại các điều kiện này bằng dữ liệu điểm cục bộ.

### 8.3. Học lại, đăng ký lại và công nhận tín chỉ

Không thu hồi mọi lớp có cùng mã học phần. Rút lớp ở kỳ hiện tại không đụng vào quyền lưu trữ kỳ trước hoặc lần học lại kỳ sau. Mỗi quyền phải có kỳ học và lần đăng ký rõ ràng.

Nếu có quyết định công nhận tín chỉ mới khiến sinh viên không cần học tiếp, vẫn cần quyết định xử lý lần đăng ký theo chính sách. Công nhận tín chỉ không tự động đồng nghĩa với rút đăng ký hay hoàn học phí. Đối soát không lấy một cờ “đã có tín chỉ” để xóa thành viên LMS.

### 8.4. Lần thi và phúc khảo

Đã rút học phần không đủ để tự suy luận về mọi lần thi. Cần tra đúng `mã lần thi`, trạng thái đủ điều kiện và chính sách khảo thí áp dụng. Nếu quyết định rút làm mất quyền dự một lần thi sắp tới, phân hệ khảo thí phải xác nhận và xử lý quyền tương ứng; không chỉ bỏ tên khỏi lớp học.

Nếu sinh viên được phép phúc khảo bài thi đã diễn ra, quyền xem bài/gửi phúc khảo có thể được cấp riêng đến một ngày hết hạn. Không dùng quyền phúc khảo để giữ mở toàn bộ lớp và các bài đánh giá mới. Điểm gốc, kết quả phúc khảo và quan hệ với lần thi vẫn phải được lưu đúng hồ sơ.

### 8.5. Học phí và khôi phục sau khóa nhầm

Thu hồi quyền không phải giao dịch hoàn tiền. Các mốc tính học phí/hoàn phí có thể khác mốc quyền LMS và phải lấy từ chính sách tài chính của cơ sở. Báo cáo quyền chỉ chuyển mã quyết định rút và thông tin liên quan cần thiết cho phân hệ tài chính.

Khi xác nhận đã khóa nhầm, phục hồi theo căn cứ hợp lệ hiện tại, ghi lịch sử sự cố và chuyển giảng viên/đào tạo xử lý cơ hội nộp bài hoặc bù hoạt động nếu chính sách cho phép. Không sửa lùi thời điểm bài nộp hoặc tự nâng điểm để “bù” sự cố.

## 9. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu

| Mã | Yêu cầu | Bằng chứng nghiệm thu |
|---|---|---|
| BR-01 | Chỉ rút đã duyệt và đã hiệu lực mới kết thúc căn cứ quyền đăng ký | Đơn chờ duyệt và rút tương lai không bị xử lý sớm |
| BR-02 | Đối soát theo lần đăng ký, kỳ học và ánh xạ xác nhận | Ca cùng học phần khác kỳ/lớp không bị thu hồi nhầm |
| BR-03 | Kiểm tra mọi căn cứ quyền còn hiệu lực trước hành động | Rút một đăng ký không làm mất nhóm/vai trò độc lập hợp lệ |
| BR-04 | Không xóa bằng chứng học tập chỉ vì thu hồi quyền | Bài nộp, điểm và nhật ký cần lưu vẫn truy xuất được bởi người được phép |
| BR-05 | Thông điệp cũ và thông điệp lặp không làm sai trạng thái hiện hành | Xử lý lại rút không tạo tác động thêm; cấp quyền cũ không hồi sinh quyền đã kết thúc |
| BR-06 | Trạng thái hoàn tất cần xác minh quyền ở đích | Chỉ có phản hồi nhận yêu cầu chưa đóng hồ sơ |
| BR-07 | Ngoại lệ có chủ sở hữu, phạm vi và thời hạn | Hết hạn ngoại lệ được tính lại quyền; không mở cả lớp ngoài phạm vi |
| BR-08 | Dữ liệu thiếu/cũ hoặc ánh xạ mơ hồ không kích hoạt sửa hàng loạt | Hồ sơ được đưa vào hàng xác minh, có lý do cụ thể |
| BR-09 | Mỗi quyết định xử lý truy vết được chính sách và phiên bản dữ liệu | Báo cáo chỉ ra được tại sao quyền bị giữ hoặc thu hồi tại mốc đánh giá |

### Một số kịch bản chấp nhận

**Kịch bản A: rút hợp lệ, không còn căn cứ khác**

- Cho `DK-041` đã rút có hiệu lực, đúng ánh xạ và không có quyền độc lập.
- Khi đối soát thấy quyền nộp bài còn mở và đọc lại học vụ không đổi.
- Thì thu hồi quyền từ đăng ký, giữ bằng chứng học tập, xác minh ở LMS và chỉ đóng hồ sơ khi quyền đúng kỳ vọng.

**Kịch bản B: đăng ký khác xuất hiện giữa lúc đối soát và thu hồi**

- Cho kết quả đối soát cũ cho rằng sinh viên không còn quyền vào lớp ghép.
- Khi kiểm tra cuối phát hiện một lần đăng ký khác đã có hiệu lực trên cùng lớp LMS.
- Thì tính lại quyền; không xóa toàn bộ thành viên dựa trên kết quả cũ.

**Kịch bản C: đích chỉ xử lý được một phần**

- Cho thành viên LMS đã vô hiệu hóa nhưng công cụ buổi học trực tuyến vẫn cho vào bằng quyền riêng.
- Khi xác minh sau hành động phát hiện quyền đó còn hiệu lực và không có căn cứ khác.
- Thì hồ sơ vẫn mở ở trạng thái khắc phục một phần, có đầu mối và hạn xử lý cho công cụ liên quan.

**Kịch bản D: lỗi nguồn dữ liệu**

- Cho truy vấn SIS lỗi hoặc kết quả chưa đầy đủ.
- Khi công việc đối soát chạy.
- Thì không diễn giải dữ liệu thiếu thành danh sách đăng ký rỗng và không thu hồi hàng loạt; ghi lỗi nguồn và xử lý lại sau khi dữ liệu đủ tin cậy.

## 10. Vận hành và đo lường

Đối soát nên có cả xử lý theo thay đổi học vụ và đợt rà soát định kỳ. Xử lý theo sự kiện giúp giảm độ trễ; rà soát giúp tìm sự kiện bị mất, sửa tay trên LMS, quyền ở công cụ phụ và sai ánh xạ. Trước kỳ thi hoặc sau đợt rút học phần tập trung, có thể tăng tần suất theo kế hoạch vận hành được cơ sở duyệt.

Các chỉ số hữu ích, với tập đo và thời điểm chốt rõ ràng:

| Chỉ số | Cách hiểu |
|---|---|
| Số ca thừa quyền chưa khắc phục | Đếm theo sinh viên–tài nguyên–phạm vi quyền; không đếm lặp mỗi lần quét |
| Thời gian từ hiệu lực rút đến xác minh thu hồi | Đo độ trễ thực tế, không chỉ thời gian gửi thông điệp |
| Tỷ lệ thu hồi đúng ngưỡng | Số ca hoàn tất trong ngưỡng / tổng ca đến hạn có đủ bằng chứng để đánh giá; báo riêng các ca không đo được |
| Số ca khóa nhầm | Ca bị mất quyền dù vẫn có căn cứ hợp lệ; cần phân tích nguyên nhân |
| Số ca thiếu ánh xạ/dữ liệu quá cũ | Cho thấy độ tin cậy đầu vào, không trộn với ca thu hồi thất bại |
| Tuổi ca tồn lâu nhất và phân bố tuổi ca | Giúp ưu tiên ca kéo dài thay vì chỉ nhìn số trung bình |
| Số ngoại lệ hết hạn chưa xử lý | Phát hiện quyền tạm thời biến thành quyền tồn tại vô hạn |

Một hồ sơ sự cố nên có mã ca, mã đăng ký/tài nguyên, sai lệch, thời điểm hiệu lực, thời điểm phát hiện, phiên bản áp dụng, chủ sở hữu và bằng chứng đóng. Nhật ký phải đủ giải thích hành động nhưng không chứa mật khẩu, mã phiên đăng nhập hay toàn văn bài làm nếu không cần thiết.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Xóa thành viên và bài nộp chỉ để danh sách không còn tên sinh viên | Đánh đồng hồ sơ lịch sử với quyền đang hoạt động; mất bằng chứng cần cho học vụ/phúc khảo | Sai: xóa mọi dữ liệu. Đúng: kết thúc quyền từ lần đăng ký, kiểm tra quyền hiệu lực và xác nhận dữ liệu cần lưu còn nguyên |
| Ghép bằng mã học phần hoặc tên lớp | Bỏ qua kỳ học, lớp học phần, lần đăng ký và lớp ghép; khóa nhầm lần học lại/đăng ký mới | Dùng mã lần đăng ký, cơ sở, kỳ học và ánh xạ lớp/nhóm đã xác nhận; đối chiếu mọi căn cứ còn hiệu lực trước khi sửa |
| Thu hồi ngay khi có đơn xin rút hoặc quyết định hiệu lực tương lai | Không tách yêu cầu, phê duyệt và hiệu lực; sinh viên đang học hợp lệ bị chặn sớm | Chỉ kết thúc căn cứ khi quyết định hợp lệ đã tới mốc hiệu lực; đơn chờ duyệt giữ quyền, rút tương lai có lịch xử lý đúng mốc |
| Cho thông điệp nhận sau cùng thắng, kể cả bản cũ | Nhầm thời điểm nhận với thứ tự quyết định; `v6` có thể mở lại quyền đã rút ở `v7` | So phiên bản trong cùng lần đăng ký, đọc lại quyết định hiện hành và tính lại quyền khi có thay đổi; không so phiên bản giữa hai mã đăng ký |
| Đóng ca khi LMS trả về “đã nhận yêu cầu” | Nhầm tiếp nhận với thực thi; phiên cũ hoặc công cụ phụ vẫn cho nộp bài | Giữ ca mở đến khi có kiểm tra quyền hiệu lực ở LMS và các tích hợp trong phạm vi; lỗi một phần phải có chủ sở hữu và hạn xử lý |
| Coi bản trích xuất SIS rỗng/thiếu trang là toàn bộ sinh viên đã rút | Không kiểm tra độ đầy đủ/độ mới; dễ thu hồi hàng loạt sai | Chặn sửa tự động khi nguồn lỗi, ghi số trang/mốc dữ liệu và yêu cầu bản đủ; chỉ xét từng ca sau khi xác minh nguồn và ánh xạ |
| Giữ nguyên quyền học toàn lớp vì còn quyền phúc khảo | Không tách phạm vi quyền và ngày hết hạn; sinh viên tiếp tục nộp bài mới không hợp lệ | Cấp riêng quyền xem bài/gửi phúc khảo cho đúng lần thi và hạn; thu hồi quyền học từ đăng ký đã rút, tính lại khi ngoại lệ hết hạn |

## Bài thực hành

### Bài 1. Phân loại quyền theo căn cứ và thời điểm

Sử dụng toàn bộ bộ chính sách giả định ở mục 3. Đối soát tại **10:20 ngày 08/03/2027, UTC+07:00**. Trừ khi ghi khác, dữ liệu SIS và LMS đã được đọc lại sát mốc này, ánh xạ xác nhận, không có thay đổi chen giữa và không có căn cứ quyền nào khác ngoài dữ kiện dưới đây.

| Ca | Trạng thái học vụ/căn cứ | Quan sát LMS |
|---|---|---|
| T1 | `DK-A`, đã rút hiệu lực 10:00, không có căn cứ khác | Vẫn xem và nộp bài được |
| T2 | `DK-B`, đơn xin rút chờ duyệt; đăng ký đang học | Vẫn xem và nộp bài được |
| T3 | `DK-C1` đã rút hiệu lực 09:00; `DK-C2` đang học ở lớp khác cùng dùng lớp LMS ghép | Có quyền nhóm C1, nhóm C2 và nội dung chung |
| T4 | `DK-D` đã rút hiệu lực 09:30 | Tên còn trong lịch sử; quyền xem/nộp và quyền tích hợp đã chặn, bài nộp cũ được giữ |
| T5 | `DK-E` đã rút hiệu lực 09:00; có ngoại lệ xem bài và gửi phúc khảo đến 17:00 ngày 10/03/2027 | Được xem bài và gửi phúc khảo, đồng thời vẫn nộp bài tập mới của lớp được |
| T6 | `DK-F` đã duyệt rút, hiệu lực 11:00 ngày 08/03/2027 | Đang học bình thường |
| T7 | `DK-G` đã rút hiệu lực 09:00 | Một lớp LMS có tên giống lớp học phần đang chứa tài khoản sinh viên, nhưng chưa xác minh được mã ánh xạ |
| T8 | `DK-H` đã rút hiệu lực 10:00; không có căn cứ khác | Không còn trong danh sách lớp, nhưng kiểm tra được phép xác nhận phiên cũ vẫn nộp bài thành công |

Với từng ca, hãy xác định:

1. Quyền mong đợi và loại kết luận: đúng, thừa quyền hay chưa đủ bằng chứng.
2. Hành động cần làm, phần không được làm và bằng chứng để đóng ca.
3. Ca nào đã vượt ngưỡng 10 phút; ca nào chưa đến hạn thu hồi.
4. Có cần chuyển học vụ, khảo thí hoặc vận hành LMS không? Vì sao?

Không suy ra hoàn học phí hoặc xóa điểm từ bất kỳ dòng nào trong bảng.

### Bài 2. Kiểm tra quyết định mới trước hành động

Theo chính sách ở mục 3, `DK-J` của `SV-J` là căn cứ duy nhất trên `LMS-J`. Lúc 10:20 ngày 08/03/2027, ảnh SIS là `v4`, đã rút hiệu lực 10:00; LMS vẫn cho xem/nộp. Lúc 10:21, quyết định khôi phục hợp lệ `v5` được duyệt và có hiệu lực ngay. Trước khi thực thi lúc 10:22, vận hành đọc được `v5`. Tuy nhiên một yêu cầu thu hồi cũ theo `v4` bị xử lý lúc 10:23; lúc 10:24 LMS chặn xem/nộp, SIS vẫn là `v5`. Ánh xạ đã xác nhận và không có căn cứ khác.

**Đầu ra:** lập dòng thời gian tại 10:20, 10:22 và 10:24; ghi quyền mong đợi, sai lệch đã biết và hành động. Nêu điều kiện đóng ca thiếu quyền và cách xử lý yêu cầu `v4` đến lại. Không tự đặt thời hạn khôi phục quyền vì bộ chính sách chưa quy định ngưỡng đó.

### Bài 3. Nguồn thiếu trang và nguy cơ thu hồi hàng loạt

Lúc 10:20 ngày 08/03/2027, bản trích xuất SIS chỉ có 40/50 trang do lỗi. Mười hai tài khoản `A1`–`A12` đang hoạt động trên LMS không xuất hiện trong 40 trang này; mỗi tài khoản thuộc một lớp đối soát riêng. Ánh xạ `A1`–`A9` đã xác nhận, `A10`–`A12` chỉ trùng tên lớp nên chưa xác nhận được. Không có bằng chứng rút nào ngoài bản trích xuất thiếu.

Lúc 10:35 nhận đủ 50/50 trang và dữ liệu hiện hành: `A1`–`A4` đã rút hiệu lực 10:00, không có căn cứ quyền khác; `A5`–`A12` có đăng ký đang học. LMS vẫn cho cả 12 tài khoản xem/nộp. Ba ánh xạ chưa rõ vẫn chưa được giải quyết; các ca khác không có thay đổi chen giữa.

**Đầu ra:** lập quyết định có được sửa lúc 10:20 không và lý do; phân loại đủ 12 ca lúc 10:35 thành nhóm kèm số lượng; xác định ca nào chứng minh được đã quá ngưỡng thu hồi và đầu mối xử lý. Không biến “không thấy trong 40 trang” thành trạng thái đã rút.

### Bài 4. Thiết kế quyền cho lớp ghép và ngoại lệ hết hạn

Tại cơ sở A, `SV-P` có `DK-P1` đã rút hiệu lực 08:00 ngày 08/03/2027 và `DK-P2` vẫn đang học; hai lớp học phần cùng dùng `LMS-700`. `DK-P1` trước đây cấp quyền học nhóm G1, `DK-P2` cấp quyền học nhóm G2 và tài nguyên chung. Không căn cứ nào ngoài `DK-P1` cấp quyền học/nộp mới ở G1. Ngoại lệ `EX-P` cho đúng lần thi `LT-P1` chỉ cấp xem bài thi và gửi phúc khảo, hết hạn lúc 17:00 ngày 10/03/2027; giả định hết hiệu lực khi thời điểm đánh giá **bằng hoặc sau** mốc này. `LT-P1` không thuộc quyền do `DK-P2` cấp.

Quan sát lúc 16:59 ngày 10/03: còn đủ quyền G1, G2, tài nguyên chung và phúc khảo. Dữ liệu nguồn/ánh xạ đều đã xác nhận, không có thay đổi khác. Giả định các quyền học G1 đã bị chặn và xác minh lúc 16:59:30, nhưng đến 17:01 quyền xem bài thi/gửi phúc khảo `LT-P1` vẫn mở.

**Đầu ra:** thiết kế bảng quyền mong đợi cho G1, G2, tài nguyên chung, xem bài thi và gửi phúc khảo tại 16:59 và 17:01; chỉ ra phần thừa quyền ở mỗi mốc. Viết ba tiêu chí chấp nhận cho thu hồi theo phạm vi, hết hạn ngoại lệ và xử lý lại thông điệp rút `DK-P1`; chỉ rõ ai xác nhận quyền phúc khảo và bằng chứng đóng ca mà không làm mất quyền `DK-P2`.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án Bài 1–4 và lý do</summary>

**Bài 1.** Phân loại tám ca như sau:

| Ca | Kết luận và hướng xử lý |
|---|---|
| T1 | Thừa quyền từ 10:00; đến 10:20 đã quá ngưỡng 10 phút. Thu hồi căn cứ `DK-A`, kiểm tra các cửa truy cập, giữ bằng chứng và xác minh trạng thái đích |
| T2 | Chưa có sai lệch quyền theo dữ kiện. Không thu hồi vì mới là đơn chờ duyệt; tiếp tục theo quyết định học vụ chính thức |
| T3 | Thừa quyền nhóm C1, không phải thừa toàn bộ thành viên. Đã quá ngưỡng từ mốc 09:00. Bỏ quyền C1; giữ C2 và quyền chung do `DK-C2` cấp; xác minh ở từng phạm vi |
| T4 | Không sai lệch hiện tại. Tên lịch sử và bài nộp còn lưu là phù hợp. Chưa đủ thời điểm xác minh thu hồi thực tế để kết luận ca này trước đó có đạt ngưỡng 10 phút hay không; không xóa dữ liệu để làm mất tên |
| T5 | Ngoại lệ phúc khảo hợp lệ nhưng quyền nộp bài tập mới là thừa và đã quá ngưỡng tính từ 09:00. Giữ đúng quyền phúc khảo, thu hồi phần quyền học còn sót; phối hợp khảo thí nếu phạm vi ngoại lệ chưa được cấu hình đúng |
| T6 | Chưa đến mốc rút có hiệu lực. Không thu hồi lúc 10:20; bảo đảm xử lý từ 11:00 và xác minh sau đó. Không coi 10 phút là quyền học thêm sau 11:00 |
| T7 | Chưa đủ bằng chứng về tài nguyên đích. Học vụ đã rút nhưng không được thu hồi lớp chỉ dựa trên tên gần giống; xác minh ánh xạ khẩn trương. Chưa đủ bằng chứng để kết luận quyền của đúng lớp đã bị giữ quá ngưỡng, cũng không được báo là đã đạt ngưỡng |
| T8 | Thừa quyền thực tế dù danh sách trông đã sạch; đã vượt ngưỡng 10 phút. Xử lý cơ chế quyền/phiên trong đúng phạm vi lớp, giữ bằng chứng nộp sau mốc rút để xem xét và chỉ đóng khi không còn nộp được |

Các ca T1, T3, T5, T8 cần vận hành LMS xử lý và điều tra nguyên nhân. T7 cần đơn vị quản lý ánh xạ phối hợp đào tạo. T5 có liên hệ khảo thí; nếu ngoại lệ đã rõ thì không cần xin phê duyệt lại chỉ để thực hiện đúng phạm vi đã được duyệt. Các quyết định về bài nộp ngoài hạn và kết quả học tập thuộc người có thẩm quyền theo chính sách, không thuộc công việc làm sạch danh sách.

Bằng chứng đóng T1/T8 phải xác nhận quyền học và các cửa truy cập liên quan đã chặn, dữ liệu cần lưu còn nguyên; T3 còn cần chứng minh C2/nội dung chung không bị khóa; T5 còn cần chứng minh xem bài/gửi phúc khảo vẫn đúng hạn và không còn nộp bài mới. T2/T4 có thể đóng phần kiểm tra hiện trạng bằng quyết định nguồn và báo cáo quyền phù hợp; T4 không được biến thiếu mốc xác minh quá khứ thành báo cáo đạt ngưỡng. T6 chưa có ca thu hồi đến hạn để đóng: giữ lịch xử lý từ 11:00, rồi mới xác minh theo quy trình. T7 chỉ kết thúc hàng xác minh khi có mã ánh xạ được xác nhận, sau đó phân loại lại và xử lý quyền nếu thực sự sai lệch; không coi việc giao đầu mối là đã hoàn tất thu hồi.

**Bài 2.**

| Mốc | Quyền mong đợi và kết luận | Hành động |
|---|---|---|
| 10:20 | Không còn quyền do `v4`; LMS còn xem/nộp nên thừa quyền, quá ngưỡng thu hồi | Chuẩn bị xử lý nhưng phải đọc lại trước thực thi; ghi nhận vi phạm ngưỡng đã xảy ra |
| 10:22 | `v5` đã khôi phục, phải có quyền học; không tiếp tục lệnh rút `v4` | Hủy/thay thế hành động thu hồi đang chờ theo khả năng hệ thống; tính quyền theo `v5`. Chưa đủ quan sát để khẳng định trạng thái LMS ngay mốc này |
| 10:24 | Đăng ký `v5` còn hiệu lực nhưng LMS chặn nên thiếu quyền | Vận hành khôi phục theo `v5`, xác minh LMS và tích hợp trong phạm vi, ghi sự cố khóa nhầm và tác động học tập |

Đóng ca thiếu quyền khi có bằng chứng quyền khớp `v5`, dữ liệu học tập được giữ và việc cần bù hoạt động đã chuyển đúng người phụ trách. Yêu cầu `v4` đến lại không được ghi đè `v5` vì cùng lần đăng ký đã có quyết định mới; xử lý lặp phải không tạo thêm tác động. Không suy diễn ngưỡng 10 phút cho khôi phục vì ngưỡng trong đề chỉ nói về thu hồi.

**Bài 3.** Lúc 10:20, không thu hồi hàng loạt hoặc kết luận 12 sinh viên đã rút: nguồn chưa đủ trang và ba ánh xạ còn mơ hồ. Ghi lỗi nguồn, chuyển đơn vị quản lý SIS hoàn tất dữ liệu và đơn vị quản lý ánh xạ xác minh mã.

Lúc 10:35: **4 ca A1–A4 thừa quyền**, vì đã rút 35 phút mà còn xem/nộp, vượt ngưỡng 10 phút; vận hành LMS thu hồi sau kiểm tra cuối và giữ bằng chứng. **5 ca A5–A9 không sai lệch theo dữ kiện**, vì đăng ký còn hiệu lực và ánh xạ đúng. **3 ca A10–A12 chưa đủ bằng chứng về đích**, vì đăng ký hợp lệ không chứng minh lớp trùng tên là đúng lớp; không thu hồi và cũng không kết luận quyền của đúng lớp đã đầy đủ. Tổng `4 + 5 + 3 = 12`; chỉ bốn ca đầu chứng minh được quá ngưỡng thu hồi, ba ca ánh xạ chưa rõ phải tiếp tục xác minh.

**Bài 4.**

| Phạm vi | Mong đợi 16:59 | Mong đợi 17:01 |
|---|---|---|
| Quyền học/nộp mới G1 | Không, vì `DK-P1` đã rút | Không; việc đã chặn G1 không kết thúc `DK-P2` |
| Quyền học/nộp mới G2 | Có theo `DK-P2` | Có theo `DK-P2` |
| Tài nguyên chung | Có theo `DK-P2` | Có theo `DK-P2` |
| Xem bài thi `LT-P1` | Có theo `EX-P` | Không vì ngoại lệ hết hạn, không có căn cứ khác |
| Gửi phúc khảo `LT-P1` | Có theo `EX-P` | Không vì ngoại lệ hết hạn |

Tại 16:59, quyền học G1 thừa và đã quá ngưỡng thu hồi từ ngày 08/03; quyền phúc khảo còn đúng. Tại 17:01, G1 đã được xác minh chặn theo đề, nhưng hai quyền phúc khảo còn mở là thừa từ 17:00; không suy ra một ngưỡng xử lý ngoại lệ nếu chính sách chưa nêu.

Ba tiêu chí chấp nhận có thể viết: (1) Cho `DK-P2` còn hiệu lực, khi thu hồi căn cứ `DK-P1`, thì G1 mất quyền học nhưng G2 và tài nguyên chung vẫn truy cập được. (2) Cho `EX-P` hết hiệu lực từ 17:00 và không có căn cứ khác cho `LT-P1`, khi tính lại quyền, thì xem bài thi/gửi phúc khảo bị chặn nhưng bài thi và hồ sơ yêu cầu cũ vẫn lưu đúng chính sách. (3) Cho quyền đã đúng theo các căn cứ hiện hành, khi thông điệp rút `DK-P1` lặp lại, thì không xóa thành viên toàn lớp hoặc thay đổi quyền `DK-P2`.

Khảo thí xác nhận phạm vi/hạn của `EX-P`; vận hành LMS thực thi và xác minh từng quyền với đầu mối đối soát theo dõi. Bằng chứng đóng gồm bản chính sách/ngoại lệ áp dụng, quyền G1 và `LT-P1` đã chặn, G2/tài nguyên chung vẫn dùng được và hồ sơ cần lưu còn nguyên. Không dùng trạng thái thành viên toàn lớp làm bằng chứng duy nhất vì lớp đang ghép hai căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên sinh viên còn trong báo cáo lịch sử không đủ chứng minh thừa quyền?
2. Mốc phê duyệt, mốc hiệu lực rút và mốc LMS xử lý khác nhau thế nào khi đánh giá quyền?
3. Tại sao phải lấy hợp quyền của các căn cứ thay vì chọn một trạng thái thành viên cho toàn lớp?
4. Vì sao không so `v1` của một lần đăng ký mới với `v7` của lần đăng ký đã rút để chọn bản thắng?
5. Công nhận tín chỉ có tự làm kết thúc quyền LMS, hoàn học phí hoặc hủy kết quả lần thi cũ không?
6. Điều gì sai khi diễn giải ngưỡng xử lý thu hồi 10 phút là sinh viên được phép học thêm 10 phút?

<details>
<summary>Xem đáp án 6 câu hỏi tự kiểm tra</summary>

1. Báo cáo lịch sử phản ánh việc từng tham gia, không nhất thiết phản ánh quyền hiện tại. Phải xem quyền hiệu lực trên tài nguyên và các cửa truy cập; giữ tên để lưu dấu vết có thể là yêu cầu đúng.
2. Phê duyệt xác nhận quyết định có thẩm quyền; hiệu lực xác định khi nào căn cứ quyền kết thúc; xử lý LMS phản ánh lúc thực thi kỹ thuật. Quyền mong đợi theo mốc hiệu lực, còn độ trễ đo đến lúc xác minh ở đích, nên không thể thay ba mốc cho nhau.
3. Một đăng ký đã rút có thể cùng tồn tại với đăng ký khác, vai trò độc lập hoặc ngoại lệ giới hạn. Lấy hợp theo từng tài nguyên/quyền giữ phần hợp lệ mà không giữ thừa quyền học chỉ vì còn một quyền phúc khảo.
4. Phiên bản chỉ có thứ tự trong chuỗi thay đổi của cùng một lần đăng ký. Đăng ký mới là căn cứ riêng; so số phiên bản khác chuỗi có thể làm mất quyền học hợp lệ dù `v1` nhỏ hơn `v7`.
5. Không tự động. Mỗi kết quả thuộc hồ sơ/quyết định và chính sách riêng; chỉ khi có quyết định xử lý lần đăng ký thích hợp mới tính lại quyền liên quan, không suy từ một cờ tín chỉ sang tài chính hoặc khảo thí.
6. Quyền học kết thúc ngay tại hiệu lực rút; 10 phút là ngưỡng đánh giá việc thực thi thu hồi. Còn quyền trong khoảng đó vẫn là sai lệch cần khắc phục, không phải hoạt động được cho phép hoặc mặc nhiên tính điểm.

</details>

## Checklist nghiệm thu

- [ ] Đúng cơ sở, kỳ học, chương trình áp dụng và phiên bản chính sách.
- [ ] Đúng lần đăng ký, quyết định rút và thời điểm hiệu lực, không chỉ có đơn yêu cầu.
- [ ] Đúng tài khoản, lớp LMS, nhóm và tài nguyên liên quan; ánh xạ đã xác minh.
- [ ] Dữ liệu đủ mới và đã kiểm tra thay đổi trước hành động.
- [ ] Đã xét các lần đăng ký khác, vai trò độc lập và ngoại lệ còn hiệu lực.
- [ ] Chỉ thu hồi phần quyền không còn căn cứ; không xóa tài khoản hoặc hồ sơ học tập tùy tiện.
- [ ] Không đánh đồng quyền LMS với học phí, điểm, lần thi, công nhận tín chỉ hoặc tốt nghiệp.
- [ ] Có kết quả xác minh ở đích, kể cả các cửa truy cập tích hợp trong phạm vi.
- [ ] Ca lỗi, quá ngưỡng, chưa rõ hoặc khắc phục một phần vẫn có người phụ trách.
- [ ] Báo cáo đủ truy vết và không lộ dữ liệu sinh viên ngoài đối tượng cần biết.

Điểm mấu chốt: **đối soát là khôi phục quyền đúng theo căn cứ học vụ hiện hành, không phải làm cho hai danh sách giống nhau bằng mọi giá**.

## Tài liệu tham khảo

1. **MoodleDocs – Unenrolment và tài liệu quản lý enrolment theo phiên bản Moodle.** Tra hành vi kết thúc/vô hiệu hóa ghi danh, ảnh hưởng tới dữ liệu học tập và khác biệt giữa trạng thái ghi danh với xóa tài khoản; chọn đúng phiên bản và phương thức ghi danh của hệ thống thực tế. Cổng tài liệu chính thức: https://docs.moodle.org/.
2. **1EdTech – OneRoster, các mô hình rostering về users, classes, enrollments và trạng thái bản ghi.** Tra cách định danh/trao đổi quan hệ ghi danh giữa hệ thống quản lý đào tạo với nền tảng học tập; không dùng trạng thái kỹ thuật của chuẩn thay cho quyết định rút và chính sách học vụ tại cơ sở. Tra tiêu chuẩn OneRoster trên cổng chính thức: https://www.1edtech.org/.
3. **1EdTech – Learning Tools Interoperability (LTI), phần ngữ cảnh lớp học và Names and Role Provisioning Services.** Tra việc công cụ bên ngoài nhận ngữ cảnh/thành viên/vai trò để lập phạm vi đối soát tích hợp; kết quả đồng bộ danh sách không tự chứng minh mọi phiên hoặc quyền cục bộ ở công cụ đã bị thu hồi. Tra bộ đặc tả LTI trên cổng chính thức: https://www.1edtech.org/.

Các nguồn này hỗ trợ đối chiếu cơ chế ghi danh và tích hợp trực tuyến, không quy định bộ chính sách giả định ở mục 3. Khi áp dụng, cần kèm văn bản học vụ, khảo thí và lưu trữ đã được phê duyệt của đúng cơ sở/khóa/chương trình, không mặc định sản phẩm LMS quyết định quyền học vụ.
