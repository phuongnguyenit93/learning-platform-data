# Đối chiếu họ tên và thông tin in trên văn bằng

> **Trọng tâm bài học:** Kiểm chứng từng trường in bằng nguồn có thẩm quyền của đúng người học, hồ sơ đào tạo và phiên bản văn bằng. **Nguyên tắc cốt lõi:** Xác nhận của người học, phê duyệt dữ liệu và phê duyệt bản xem trước là các bằng chứng khác nhau; thay đổi có ảnh hưởng phải được đối chiếu lại trước khi chuyển in.

## Mục tiêu học tập

Một văn bằng có thể ghi đúng kết quả đào tạo nhưng vẫn không sử dụng được thuận lợi nếu sai họ tên, ngày sinh, tên ngành hoặc thông tin cấp. Đối chiếu trước khi in là một quy trình kiểm soát: chứng minh bản in thuộc đúng người, đúng hồ sơ tốt nghiệp và đúng phiên bản đã được phê duyệt.

Sau bài học, người học có thể:

- Xác định nguồn có thẩm quyền cho từng trường dữ liệu trên văn bằng.
- Phân biệt sai khác do cách trình bày với sai khác về nhân thân hoặc kết quả đào tạo.
- Thiết kế điểm chặn, luồng xử lý ngoại lệ và dấu vết phê duyệt trước khi chuyển lệnh in.
- Xử lý thay đổi sau khi chốt dữ liệu mà không làm mất lịch sử.
- Viết các tình huống kiểm chứng cho người trùng tên, đổi tên, chương trình theo khóa và bản in song ngữ.

Phạm vi ở đây là từ hồ sơ đủ điều kiện đưa vào đợt cấp bằng đến bộ dữ liệu in đã được chấp thuận. Quy trình không thay thế xét tốt nghiệp, không tự quyết định công nhận tín chỉ và không tự sửa điểm. Khi phát hiện vấn đề học vụ, hồ sơ được trả về quy trình có thẩm quyền, rồi đối chiếu lại sau khi có kết quả.

> Các quy định về tên trên văn bằng, giấy tờ chấp nhận được, chữ ký, ngôn ngữ, sửa đổi hoặc cấp lại phụ thuộc cơ sở đào tạo và văn bản áp dụng. Ví dụ trong bài là chính sách giả định để luyện phân tích, không phải quy định pháp luật hay quy chế dùng chung cho mọi trường.

## 2. Phân biệt các đối tượng thường bị gộp nhầm

| Đối tượng | Ý nghĩa trong đối chiếu | Điều không được suy diễn |
|---|---|---|
| Người học | Chủ thể được định danh ổn định trong hệ thống | Hai người cùng tên là cùng một người |
| Hồ sơ nhân thân | Họ tên, ngày sinh và các thông tin được quản lý theo chứng cứ, thời gian hiệu lực | Giá trị trên cổng tự phục vụ mặc nhiên đã được xác minh |
| Hồ sơ đào tạo | Quá trình học theo chương trình áp dụng cho khóa hoặc quyết định chuyển đổi được duyệt | Ngành đang hiển thị trên trang lớp là ngành phải in |
| Hồ sơ tốt nghiệp | Kết quả được phê duyệt cho một lần xét và phạm vi cấp bằng xác định | Được gửi bản nháp đồng nghĩa đã được công nhận tốt nghiệp |
| Bản dữ liệu in | Ảnh chụp dữ liệu đã chốt cho một phiên bản văn bằng | Luôn thay đổi theo hồ sơ người học hiện tại |
| Bản xem trước | Kết quả kết xuất dữ liệu qua một phiên bản mẫu in | Đúng dữ liệu đầu vào thì bản xem trước chắc chắn không lỗi |
| Văn bằng đã cấp | Chứng thư đã đi qua quy trình cấp có thẩm quyền | Có thể sửa như một dòng thông tin liên hệ |

Không lấy họ tên hiển thị trong lớp học, biệt danh, tên tài khoản hay tên trong email làm họ tên in. Ngược lại, một thay đổi hợp lệ về họ tên không được làm đứt liên kết giữa người học với lịch sử nhập học, đăng ký, dự thi và tốt nghiệp.

Một người có thể có nhiều hồ sơ đào tạo, chẳng hạn hai chương trình hoặc hai đợt hoàn thành khác nhau. Khóa nghiệp vụ cho bản dự kiến cấp phải chỉ đến **người học + hồ sơ đào tạo + hồ sơ tốt nghiệp tương ứng**, không chỉ đến mã người học.

## 3. Lập danh mục trường in và nguồn kiểm chứng

Trước khi so sánh, cần có ma trận nguồn cho từng loại văn bằng. Ma trận trả lời: trường có in không, nguồn được duyệt là gì, đơn vị nào xác nhận, cách trình bày theo mẫu nào và thiếu dữ liệu có được bỏ trống không.

| Nhóm thông tin | Nguồn cần xác định trong quy trình của cơ sở | Điểm cần đối chiếu |
|---|---|---|
| Họ tên | Hồ sơ nhân thân đã xác minh, kèm chứng cứ được chấp nhận | Đúng người, đúng phiên bản, giữ đúng dấu và thành phần tên |
| Ngày sinh và các trường nhân thân khác nếu mẫu có | Hồ sơ nhân thân đã xác minh | Định dạng ngày không làm đổi giá trị; không tự bổ sung nơi sinh hoặc giới tính |
| Tên ngành, chương trình, trình độ, tên văn bằng | Danh mục được phê duyệt và hồ sơ đào tạo áp dụng | Không dùng tên tuyển sinh quảng bá hoặc tên ngành mới nếu chưa có căn cứ áp dụng |
| Hình thức đào tạo, xếp loại hoặc trường học vụ khác nếu mẫu có | Hồ sơ tốt nghiệp đã được phê duyệt | Khớp kết quả có thẩm quyền, không tính lại từ bảng điểm nháp |
| Quyết định, ngày cấp, số hiệu, số vào sổ nếu mẫu có | Quy trình quyết định, quản lý phôi và sổ cấp tương ứng | Đúng loại số, đúng trạng thái; không nhầm ngày in với ngày cấp |
| Người ký, chức danh, cơ sở cấp | Cấu hình được phê duyệt cho đợt cấp | Không tự lấy cấu hình mới nhất cho một hồ sơ đã chốt theo phiên bản khác |
| Nội dung ngôn ngữ thứ hai nếu có | Bản dịch hoặc danh mục tên được cơ sở phê duyệt | Không dịch tự do từ tên ngành hoặc tự đảo thứ tự tên |

Một nguồn có thể đáng tin cho ngày sinh nhưng không có thẩm quyền quyết định tên chương trình. Vì vậy, không định nghĩa quy tắc chung kiểu “bản cập nhật mới nhất luôn thắng”.

Khi các nguồn mâu thuẫn, ghi nhận trường mâu thuẫn, hai giá trị, nguồn, thời điểm và người xử lý. Không âm thầm chọn một giá trị rồi xem như đã đối chiếu xong. Bản sao giấy tờ mờ hoặc không đủ căn cứ cần bổ sung chứng cứ, không phải cơ hội để cán bộ đoán cách viết.

### Gắn quy tắc với phiên bản chính sách

Mỗi hồ sơ đối chiếu nên xác định được:

- Cơ sở cấp và đơn vị xử lý.
- Loại văn bằng, mẫu in và ngôn ngữ.
- Phiên bản quy định áp dụng, phạm vi áp dụng và mốc dùng để xác định hiệu lực.
- Chương trình theo khóa hoặc quyết định chuyển chương trình.
- Hồ sơ tốt nghiệp, đợt cấp và các quyết định sửa đổi nếu có.

Nếu trường sửa quy chế trong lúc đang chuẩn bị in, hệ thống không tự chuyển mọi hồ sơ sang quy tắc mới. Cần xác nhận điều khoản chuyển tiếp và phạm vi áp dụng trước khi đánh giá lại.

## 4. So sánh dữ liệu mà không làm mất nghĩa

### 4.1. Tách dữ liệu gốc, giá trị so sánh và giá trị in

Ba lớp dữ liệu có vai trò khác nhau:

1. **Giá trị nguồn:** phản ánh hồ sơ được quản lý, có tham chiếu chứng cứ.
2. **Giá trị phục vụ so sánh:** có thể chuẩn hóa kỹ thuật để phát hiện khác biệt.
3. **Giá trị được duyệt để in:** đã tuân thủ quy tắc trình bày của mẫu cụ thể.

Ví dụ, chuỗi “Nguyễn Thị Ánh” có thể được lưu bằng các cách mã hóa Unicode khác nhau nhưng trông giống nhau. Chuẩn hóa Unicode NFC có ích cho việc so sánh kỹ thuật. Điều đó không cho phép xóa dấu, đổi “Ánh” thành “Anh” hoặc ghi đè chứng cứ nguồn.

Khoảng trắng đầu/cuối, nhiều khoảng trắng liên tiếp và kiểu chữ hoa cần có quy tắc rõ. Nếu mẫu yêu cầu chữ hoa, có thể kết xuất “NGUYỄN THỊ ÁNH” từ giá trị đã duyệt, nhưng vẫn phải kiểm tra phông chữ hỗ trợ đủ dấu tiếng Việt.

### 4.2. Không dùng độ giống tên để tự chấp thuận

Tìm gần đúng có thể hỗ trợ phát hiện hồ sơ cần xem lại. Nó không đủ để kết luận hai hồ sơ là cùng người, nhất là khi:

- Nhiều người cùng họ tên và ngày sinh.
- Một tên bị thiếu dấu, đảo thành phần hoặc viết tắt.
- Người học đổi tên hợp lệ.
- Giấy tờ cũ và mới có mã định danh khác nhau.
- Dữ liệu nhập khẩu bị tách sai họ, tên đệm và tên.

Đối chiếu người phải đi theo định danh và quy trình xác minh của cơ sở. Khi mã giấy tờ thay đổi, cần liên kết chứng cứ cũ và mới qua quyết định xác minh, không tạo người học mới chỉ vì số giấy tờ khác.

### 4.3. Phân loại sai khác

| Sai khác | Xử lý nghiệp vụ gợi ý trong chính sách giả định | Điều kiện hoàn tất |
|---|---|---|
| Chữ hoa/chữ thường do mẫu | So sánh theo quy tắc trình bày; giữ giá trị nguồn | Bản xem trước đúng quy tắc đã duyệt |
| Khác biểu diễn Unicode nhưng cùng ký tự | Chuẩn hóa kỹ thuật cho so sánh, kiểm tra kết xuất | Không mất ký tự hoặc dấu khi in |
| “Anh” và “Ánh” | Chặn, chuyển xác minh nhân thân | Có kết luận và chứng cứ được duyệt |
| Đảo ngày và tháng | Chặn nếu gây mơ hồ hoặc đổi ngày thực tế | Ngày được xác định từ nguồn có thẩm quyền |
| Tên ngành khác danh mục áp dụng | Chặn, trả về cán bộ phụ trách chương trình | Có tên ngành hợp lệ cho hồ sơ đào tạo |
| Tên dài bị xuống dòng sai hoặc mất chữ | Chặn kết xuất, không sửa tên để vừa mẫu | Bản xem trước đầy đủ theo mẫu cho phép |
| Có đơn xin đổi tên nhưng chưa được duyệt | Tạm giữ hồ sơ để xử lý theo chính sách | Có quyết định dùng tên nào trước khi chốt |

Đây là bảng quyết định mẫu, không phải chính sách mặc định của mọi trường. Việc cho phép một sai khác trình bày phải được ghi thành quy tắc có phiên bản, thay vì để mỗi cán bộ tự đánh giá.

## 5. Quy trình đối chiếu từ bản nháp đến lệnh in

### Bước 1: Tạo hồ sơ đối chiếu đúng phạm vi

Chọn người học, hồ sơ đào tạo và hồ sơ tốt nghiệp đã có trạng thái phù hợp. Kiểm tra hồ sơ không bị tạm dừng vì tranh chấp nhân thân, thay đổi quyết định hoặc vấn đề chưa giải quyết.

Chụp các tham chiếu đầu vào và phiên bản hiện tại. Chưa phát hành số chính thức nếu quy trình quản lý số của cơ sở chưa cho phép.

### Bước 2: Chạy kiểm tra tự động

Kiểm tra tối thiểu:

- Đủ trường bắt buộc của loại văn bằng và mẫu in đang dùng.
- Mỗi giá trị có nguồn và phiên bản rõ ràng.
- Không chọn nhầm một hồ sơ đào tạo khác của cùng người.
- Không có hai bản đang hoạt động cho cùng phạm vi cấp trái với chính sách.
- Tên ngành và tên văn bằng thuộc danh mục được duyệt.
- Không có thay đổi đầu vào làm bản nháp hết hiệu lực.
- Dữ liệu đáp ứng giới hạn và bộ ký tự của mẫu mà không cắt bớt nội dung.

Kết quả tự động cần chỉ rõ lý do, không chỉ hiển thị “không hợp lệ”.

### Bước 3: Người học đối chiếu trong phạm vi cho phép

Cho người học xem đúng bản nháp liên quan đến mình, kèm hướng dẫn các trường cần kiểm tra, cách báo sai và thời hạn phản hồi nếu cơ sở quy định.

Phản hồi nên tách thành:

- Xác nhận bản nháp đang xem.
- Báo sai và đề nghị sửa kèm chứng cứ theo yêu cầu.
- Không đồng ý nhưng chưa cung cấp đủ căn cứ.
- Chưa phản hồi.

Không coi “chưa phản hồi” là “đã xác nhận” nếu chính sách không quy định như vậy. Người học xác nhận thông tin cũng không thay thế phê duyệt của đơn vị có thẩm quyền.

### Bước 4: Xử lý sai khác và phê duyệt dữ liệu

Cán bộ xác minh nhân thân xử lý họ tên, ngày sinh và chứng cứ. Cán bộ học vụ xử lý nguồn chương trình hoặc kết quả tốt nghiệp. Bộ phận văn bằng kiểm tra quy tắc cấp và trường in.

Nếu phát hiện lỗi ở hồ sơ gốc, sửa bằng quy trình quản lý hồ sơ tương ứng rồi tạo bản nháp mới. Tránh chỉ sửa bản in để “cho xong”, vì dữ liệu nguồn sai sẽ tiếp tục lan sang bảng điểm, tra cứu và các lần cấp sau.

Mỗi quyết định cần ghi ai quyết định, lý do, chứng cứ, thời điểm và phạm vi thay đổi. Khi chính sách yêu cầu tách người sửa và người duyệt, hệ thống phải ngăn tự phê duyệt.

### Bước 5: Duyệt bản xem trước và chốt phiên bản

Tạo bản xem trước từ bộ dữ liệu đã phê duyệt và đúng mẫu in. Kiểm tra cả nội dung lẫn hình thức:

- Đủ dấu, không mất ký tự, không có ô vuông thay chữ.
- Không cắt tên, không đè lên vùng chữ ký hoặc số hiệu.
- Tên song ngữ đúng danh mục, không nhầm ngôn ngữ.
- Các mã, số và ngày đúng ý nghĩa nghiệp vụ.
- Không đưa số giấy tờ hoặc dữ liệu nội bộ lên văn bằng ngoài phạm vi mẫu.

Phê duyệt phải gắn với **phiên bản bản xem trước cụ thể**. Nếu đổi mẫu, đổi giá trị hoặc thay quy tắc kết xuất có ảnh hưởng, bản phê duyệt cũ không mặc nhiên dùng được.

### Bước 6: Chuyển lệnh in bằng bộ dữ liệu đã khóa

Lệnh in tham chiếu bản dữ liệu đã chốt và bản mẫu đã duyệt, không truy vấn lại hồ sơ hiện hành mỗi khi máy in nhận việc. Trước khi chuyển, kiểm tra không có yêu cầu sửa đang mở hoặc quyết định đình chỉ liên quan.

Nếu gọi chuyển lệnh hai lần do lỗi kết nối, hệ thống cần nhận biết cùng yêu cầu để không tạo hai lệnh nghiệp vụ ngoài ý muốn. In thử, in lại do hỏng phôi và cấp một văn bằng mới là những hành vi khác nhau, phải đi theo luồng quản lý tương ứng.

## 6. Trạng thái và điểm chặn

Một mô hình tham khảo cho cơ sở giả định:

```mermaid
flowchart TD
    A["Chọn đúng người, hồ sơ đào tạo và hồ sơ tốt nghiệp"] --> B["Chụp nguồn, chính sách và mẫu áp dụng"]
    B --> C{"Nguồn và trường in đã đủ căn cứ?"}
    C -->|Chưa| D["Giữ hồ sơ, giao xác minh hoặc bổ sung"]
    D -->|Có kết luận hợp lệ| B
    C -->|Đủ| E["Tạo nháp và lấy phản hồi đúng người"]
    E --> F{"Còn sai khác chưa giải quyết?"}
    F -->|Có| D
    F -->|Không| G["Phê duyệt dữ liệu, kết xuất và duyệt bản xem trước"]
    G --> H{"Nguồn và mẫu còn đúng phiên bản đã duyệt?"}
    H -->|Đã đổi| I["Tạm dừng, tạo và duyệt phiên bản mới"]
    I --> B
    H -->|Không đổi| J["Khóa bộ dữ liệu và chuyển đúng yêu cầu in"]
    J --> K{"Phát hiện lỗi sau chuyển in?"}
    K -->|Có| L["Xác định hiện vật, giữ bản gốc và chuyển quy trình có thẩm quyền"]
    K -->|Không| M["Đối soát tiếp nhận, liên kết quy trình cấp"]
```

Đây là trạng thái của hồ sơ đối chiếu và chuẩn bị in, không phải toàn bộ vòng đời văn bằng. Trạng thái “đã cấp” cần được quản lý ở quy trình cấp, có liên kết ngược về phiên bản đã in.

Các điểm chặn quan trọng:

| Điều kiện | Có được chốt/chuyển in? | Nơi xử lý |
|---|---|---|
| Mâu thuẫn họ tên chưa có kết luận | Không | Xác minh nhân thân |
| Tên ngành chưa xác định theo chương trình áp dụng | Không | Học vụ/chương trình |
| Hồ sơ tốt nghiệp bị thay đổi hoặc tạm dừng | Không | Quy trình xét tốt nghiệp |
| Đã duyệt dữ liệu nhưng chưa duyệt bản xem trước theo chính sách | Không | Bộ phận văn bằng |
| Bản xem trước được duyệt nhưng mẫu in đã đổi | Không tự động | Đánh giá ảnh hưởng, tạo và duyệt lại khi cần |
| Tất cả kiểm tra đạt, không có thay đổi và đúng thẩm quyền | Có | Bộ phận được giao chuyển in |

Không mở một nút “bỏ qua tất cả lỗi” chỉ để kịp lễ tốt nghiệp. Ngoại lệ nếu được chính sách cho phép phải có loại ngoại lệ, phạm vi, người quyết định và căn cứ; không thể dùng ngoại lệ kỹ thuật để thay thẩm quyền xác minh.

## 7. Quan hệ với chương trình theo khóa và dữ liệu học vụ

Thông tin in không được suy ra từ những dòng đăng ký hoặc điểm thi rời rạc. Cần lần theo các đối tượng:

| Đối tượng | Ví dụ giả định | Vai trò khi truy vết |
|---|---|---|
| Chương trình theo khóa | CT-KTPM-2024.1 cho khóa K24 | Xác định chương trình người học thực sự theo và danh mục áp dụng |
| Học phần | HP-KTPM-210, Cơ sở dữ liệu | Đơn vị kiến thức trong chương trình |
| Lớp học phần | LHP-210-02 | Một lớp mở để tổ chức dạy học phần |
| Kỳ học | HK1-2026 | Khoảng thời gian tổ chức học |
| Lần đăng ký | DK-00831 | Quan hệ đăng ký cụ thể, có trạng thái học/hủy/chờ theo quy trình |
| Lần thi | THI-00831-02 | Một lần đánh giá, không phải một học phần mới |

Các kiểm tra tiên quyết, trùng lịch, tranh suất cuối và danh sách chờ thuộc đăng ký học phần. Không dùng việc có tên trong danh sách chờ hoặc có một lớp đã đăng ký để kết luận đã hoàn thành học phần. Học lại, phúc khảo và công nhận tín chỉ có thể ảnh hưởng kết quả học vụ được phê duyệt; chúng không tự động tạo thêm văn bằng hoặc cho phép tự chọn điểm cao nhất để in xếp loại.

Trong đối chiếu văn bằng, cần xác nhận hồ sơ tốt nghiệp đang dùng đã phản ánh các quyết định liên quan theo chương trình và chính sách của cơ sở. Nếu một phúc khảo còn chờ có khả năng thay đổi kết quả tốt nghiệp, việc có tạm giữ hồ sơ in hay không phải theo quy định áp dụng, không tự suy đoán.

Tên chương trình cũng có thể thay đổi theo thời gian. Không lấy tên của khóa mới thay cho khóa cũ chỉ vì danh mục hiện hành đã đổi. Cần truy được quyết định nào cho phép dùng tên mới đối với hồ sơ cụ thể.

## 8. Dữ liệu tối thiểu và kiểm soát thay đổi

Một bản ghi đối chiếu có thể cần các nhóm sau:

| Nhóm | Dữ liệu minh họa | Mục đích |
|---|---|---|
| Liên kết | ID người học, hồ sơ đào tạo, hồ sơ tốt nghiệp, đợt cấp | Chọn đúng phạm vi cấp |
| Nhân thân | Giá trị đã xác minh, phiên bản hồ sơ, tham chiếu chứng cứ | Biết dùng tên nào và vì sao |
| Học vụ | Chương trình theo khóa, quyết định tốt nghiệp, phiên bản kết quả | Tránh dùng kết quả hoặc ngành không còn hợp lệ |
| Quy tắc | Cơ sở cấp, phiên bản chính sách, danh mục, mẫu và ngôn ngữ | Tái hiện điều kiện đã áp dụng |
| Kết xuất | Phiên bản dữ liệu in, bản xem trước, mã kiểm tra nội dung nếu có | Gắn phê duyệt với đúng nội dung |
| Phê duyệt | Người học phản hồi, người kiểm tra, người duyệt, thời điểm | Phân biệt xác nhận với quyết định |
| Chuyển in | ID yêu cầu in, phiên bản đã chuyển, kết quả tiếp nhận | Chống gửi lặp và truy vết |

Chỉ thu thập dữ liệu cần cho việc đối chiếu. Nơi in thường không cần toàn bộ ảnh giấy tờ nhân thân hoặc lịch sử sửa điểm. Nếu dùng đơn vị in bên ngoài, chỉ chuyển các trường đã được phê duyệt để in, qua kênh và phạm vi truy cập được cơ sở cho phép.

### Tình huống hai thay đổi đồng thời

Cán bộ A đang duyệt bản nháp v3. Cán bộ B vừa cập nhật tên nguồn từ hồ sơ nhân thân v7 lên v8 sau một quyết định hợp lệ. Khi A nhấn duyệt, hệ thống phải phát hiện v3 dựa trên v7 đã cũ và yêu cầu đối chiếu lại, không ghi nhận duyệt cho dữ liệu mới mà A chưa xem.

Tương tự, nếu bản đã chốt v4 được thay bằng v5, cần đánh dấu v4 không còn được phép dùng cho lệnh in mới. Nếu v4 đã được chuyển in, phải xác minh lệnh có thể dừng hay đã tạo hiện vật; chỉ đánh dấu dữ liệu cũ là hết hiệu lực không đủ để xử lý tờ bằng đã in.

Dấu vết thay đổi nên ghi trường thay đổi, giá trị trước/sau trong phạm vi được phép xem, lý do, nguồn và người phê duyệt. Giới hạn quyền xem dữ liệu nhân thân; không đưa toàn bộ giấy tờ hoặc thông tin nhạy cảm vào nhật ký lỗi thông thường.

## 9. Sản phẩm mẫu: hai người trùng tên và tên ngành thay đổi

### 9.1. Dữ kiện

Học viện Minh Sơn là cơ sở **giả định**. Đợt cấp D-2028-01 áp dụng chính sách văn bằng VB-2028.2 và mẫu song ngữ M-VB-04-v3. Chính sách giả định quy định:

- Họ tên lấy từ hồ sơ nhân thân đã xác minh; việc đổi tên cần quyết định cập nhật hồ sơ được duyệt.
- Người học xác nhận bản nháp, sau đó cán bộ văn bằng duyệt dữ liệu và bản xem trước. Chưa phản hồi không được tính là đã xác nhận.
- Tên ngành lấy theo danh mục gắn với chương trình áp dụng cho khóa. Dùng tên mới cho khóa cũ phải có quyết định chuyển đổi.
- Bất kỳ thay đổi nào ở họ tên, tên ngành hoặc mẫu kết xuất đều tạo phiên bản mới và yêu cầu duyệt lại trước chuyển in.
- Xác nhận của người học không thay thế việc phê duyệt đổi tên trong hồ sơ gốc.

Hai hồ sơ trong cùng đợt:

| Nội dung | Hồ sơ A | Hồ sơ B |
|---|---|---|
| Mã người học | HV-A014 | HV-B092 |
| Họ tên đã xác minh ban đầu | Nguyễn Minh Anh | Nguyễn Minh Anh |
| Hồ sơ đào tạo | DT-A014-K24 | DT-B092-K25 |
| Chương trình áp dụng | CT-KTPM-2024.1 | CT-CNPM-2025.1 |
| Tên ngành được duyệt cho chương trình | Kỹ thuật phần mềm | Công nghệ phần mềm |
| Hồ sơ tốt nghiệp | TN-A014-v2, đã duyệt | TN-B092-v1, đã duyệt |

Các tình tiết bổ sung:

1. Người A gửi phản hồi: tên cần in là “Nguyễn Minh Ánh”, kèm đề nghị đổi tên nhưng quyết định cập nhật hồ sơ chưa được duyệt.
2. Người B xác nhận bản nháp “Nguyễn Minh Anh”.
3. Màn hình danh mục hiện hành chỉ hiển thị “Công nghệ phần mềm”; chưa có quyết định áp dụng tên này cho chương trình của A.
4. Hồ sơ tốt nghiệp v2 của A đã bao gồm quyết định công nhận tín chỉ theo CT-KTPM-2024.1. Một lần thi cũ vẫn có điểm thấp trong lịch sử; không có vụ việc học vụ đang mở.
5. Bản xem trước của B dùng mẫu M-VB-04-v2, khác mẫu được yêu cầu cho đợt cấp.
6. Chưa có lệnh in nào được chuyển.

### 9.2. Yêu cầu phân tích

- Xác định hồ sơ nào được chuyển in ngay và lý do.
- Chọn nguồn cho họ tên và tên ngành của từng người.
- Xác định việc gì phải làm trước khi duyệt lại A.
- Giải thích vì sao điểm thi cũ của A không đủ để tự thay đổi kết quả tốt nghiệp v2.
- Đề xuất các phiên bản cần ghi nhận khi sửa tên hoặc đổi mẫu.
- Nêu dữ liệu bộ phận in cần nhận và dữ liệu không nên nhận.

### 9.3. Tự đối chiếu

<details>
<summary>Xem phân tích tình huống Minh Sơn</summary>

**Chưa hồ sơ nào được chuyển in ngay.** A đang có vấn đề đổi tên chưa được giải quyết; B có bản xem trước sai phiên bản mẫu. Hai người trùng tên không được gộp hồ sơ hoặc dùng phản hồi của B để xác nhận cho A.

Với A, không tự in “Nguyễn Minh Ánh” chỉ dựa trên đơn đề nghị, cũng không bỏ qua phản hồi để chốt tên cũ. Cần hoàn thành quy trình xác minh, có quyết định dùng tên nào theo VB-2028.2, cập nhật nguồn nếu được duyệt, tạo bản nháp mới và thu đủ xác nhận/phê duyệt. Tên ngành vẫn dựa trên CT-KTPM-2024.1 là “Kỹ thuật phần mềm” khi chưa có quyết định cho phép đổi.

Kết quả TN-A014-v2 là đầu vào học vụ được duyệt và đã phản ánh công nhận tín chỉ. Cán bộ đối chiếu không lấy một lần thi cũ để tự tính lại xếp loại hoặc bác quyết định công nhận. Nếu phát hiện mâu thuẫn thực sự, phải chuyển học vụ xác minh và chờ kết luận đúng thẩm quyền.

Với B, họ tên và tên ngành đang phù hợp với nguồn được cho. Cần kết xuất lại bằng M-VB-04-v3, đánh dấu bản xem trước cũ không còn dùng để phê duyệt cho đợt này, rồi duyệt đúng phiên bản mới theo chính sách. Không được suy ra rằng xác nhận bản nháp cũ đã bao phủ mẫu mới.

Bộ phận in chỉ nhận bộ trường in đã chốt, tham chiếu phiên bản và lệnh in. Hồ sơ đổi tên, ảnh chứng cứ và lịch sử các lần thi không cần đi kèm nếu không thuộc nhiệm vụ và quyền truy cập đã được phê duyệt.

</details>

### 9.4. Phiếu kết quả và nhánh hoàn tất chuyển in

Phiếu KS-D-2028-01 ghi kết quả kiểm soát ở thời điểm mục 9.1. Không tự tạo ngày cấp, số hiệu hoặc xếp loại khi đầu vào chưa cung cấp các trường đó.

| Thành phần bàn giao | Hồ sơ A | Hồ sơ B |
|---|---|---|
| Khóa phạm vi | HV-A014 / DT-A014-K24 / TN-A014-v2 | HV-B092 / DT-B092-K25 / TN-B092-v1 |
| Họ tên đang có căn cứ | Nguyễn Minh Anh; đề nghị thành Nguyễn Minh Ánh chưa có quyết định | Nguyễn Minh Anh, người B đã xác nhận nháp của mình |
| Tên ngành có căn cứ | Kỹ thuật phần mềm, theo CT-KTPM-2024.1 | Công nghệ phần mềm, theo CT-CNPM-2025.1 |
| Vướng mắc cần đóng | Chưa có kết luận về đề nghị đổi tên; không được tự dùng tên đề nghị hoặc bỏ qua phản hồi | Bản xem trước dùng M-VB-04-v2, sai mẫu yêu cầu M-VB-04-v3 |
| Kết quả tại thời điểm kiểm tra | Giữ hồ sơ, chưa chuyển in | Giữ hồ sơ, chưa chuyển in |
| Chủ xử lý và căn cứ tiếp theo | Đơn vị xác minh nhân thân; quyết định dùng tên nào theo VB-2028.2, nguồn cập nhật nếu được duyệt | Bộ phận kết xuất và văn bằng; bản xem trước đúng M-VB-04-v3 và các xác nhận/phê duyệt cần thiết |
| Lịch sử giữ lại | Nháp cũ, phản hồi A, chứng cứ và kết luận xử lý | Bản xem trước v2 và căn cứ đánh dấu không còn được dùng |

**Nhánh hoàn tất đầu-cuối cho B.** Giả định bổ sung chỉ cho nhánh này: các trường in khác đã có nguồn hợp lệ, không còn vấn đề mở, người B được xem và xác nhận lại nháp mới, cán bộ có thẩm quyền duyệt đúng dữ liệu và bản xem trước mới theo VB-2028.2. Bộ phận văn bằng thực hiện:

1. Tạo bản dữ liệu IN-B092-v2 từ các nguồn đã xác minh, liên kết DT-B092-K25 và TN-B092-v1, giữ tên Nguyễn Minh Anh và ngành Công nghệ phần mềm.
2. Kết xuất XT-B092-v2 bằng M-VB-04-v3; kiểm tra đầy đủ ký tự, bố cục và mọi trường bắt buộc. Xác nhận và phê duyệt mới trỏ đúng cặp IN-B092-v2 / XT-B092-v2, không sao chép dấu duyệt của mẫu v2.
3. Ngay trước chuyển, so nguồn và mẫu với phiên bản đã duyệt, kiểm tra không có yêu cầu sửa đang mở, rồi khóa bộ đã chấp thuận.
4. Gửi yêu cầu INREQ-B092-01 chứa bộ trường in đã chốt và tham chiếu phiên bản; ghi bằng chứng nơi in đã tiếp nhận cùng yêu cầu. Nếu nhận lại thông báo cho INREQ-B092-01, đối soát cùng yêu cầu chứ không tạo lệnh thứ hai.
5. Hồ sơ B chuyển sang đã chuyển in khi có bằng chứng tương ứng; chưa tự ghi đã cấp. A vẫn giữ nguyên trạng thái chờ giải quyết đề nghị đổi tên, không được chuyển theo B.

Các mã IN-B092-v2, XT-B092-v2 và INREQ-B092-01 là mã minh họa để kiểm chứng liên kết, không phải dữ kiện đã xảy ra ở mục 9.1. Mọi số, ngày hoặc trường in chưa được đề nêu vẫn phải lấy từ nguồn được phê duyệt, không suy từ các mã này.

**Ba lựa chọn thiết kế có chủ đích:**

1. **Dùng khóa hồ sơ thay cho chuỗi họ tên.** Hai người cùng tên vẫn có chương trình và kết quả tốt nghiệp khác nhau; phản hồi của B không thể đóng vướng mắc của A.
2. **Duyệt bộ dữ liệu và bản xem trước cụ thể.** Tên đúng nhưng sai mẫu vẫn chưa đạt. Liên kết cả hai phiên bản chứng minh người duyệt đã xem đúng nội dung chuẩn bị in.
3. **Tách chuyển in khỏi cấp và giữ định danh yêu cầu.** Nơi in nhận việc chưa chứng minh văn bằng đã được cấp; cùng một thông báo lặp cũng không chứng minh cần in thêm. Nhờ vậy đối soát được cả dữ liệu lẫn hiện vật.

**Nhánh ngoại lệ:** Nếu có thay đổi nhân thân hoặc mẫu trước lúc gửi, IN-B092-v2 / XT-B092-v2 phải dừng sử dụng để trình lại phần ảnh hưởng. Nếu lỗi được phát hiện sau khi đã gửi, phải kiểm tra INREQ-B092-01 có thể dừng hay đã tạo hiện vật; cô lập phần sai và chuyển người có thẩm quyền chọn cách xử lý. Không sửa bản dữ liệu cũ rồi coi tờ đã in tự thay đổi, cũng không tự chọn cấp lại khi chưa có kết luận.

## 10. Tình huống kiểm chứng quan trọng

| Tình huống | Kết quả mong đợi |
|---|---|
| Hai người cùng họ tên trong một đợt | Hiển thị và phê duyệt theo hồ sơ riêng; không gộp bằng tên |
| Khác dấu tiếng Việt | Phát hiện sai khác có nghĩa; không tự bỏ dấu để cho qua |
| Nguồn lưu Unicode khác cách biểu diễn | So sánh kỹ thuật nhất quán, bản in giữ đúng ký tự |
| Người học xác nhận nháp nhưng đơn đổi tên chưa duyệt | Không coi xác nhận là quyết định đổi tên |
| Chưa phản hồi đến hạn theo chính sách tình huống | Không ghi giả trạng thái đã xác nhận |
| Danh mục ngành mới khác chương trình khóa cũ | Dùng nguồn áp dụng cho hồ sơ; chặn thay tên thiếu căn cứ |
| Có hai hồ sơ đào tạo của cùng một người | Chỉ lấy kết quả và tên chương trình từ hồ sơ được cấp lần này |
| Phúc khảo phát sinh sau khi tạo nháp | Đánh giá tác động theo chính sách học vụ, không tự giữ nguyên bản nháp |
| Đầu vào đổi giữa lúc cán bộ mở và duyệt | Từ chối phê duyệt bản cũ, yêu cầu xem phiên bản mới |
| Đổi mẫu sau phê duyệt | Không dùng phê duyệt cũ cho kết xuất chưa được xem |
| Tên dài hoặc phông không hỗ trợ dấu | Chặn lỗi kết xuất; không rút gọn tùy tiện họ tên |
| Gửi lại cùng yêu cầu in sau lỗi kết nối | Tra trạng thái yêu cầu cũ, không tạo lệnh nghiệp vụ trùng |
| Phát hiện lỗi khi đã in nhưng chưa cấp | Cách ly hiện vật, xử lý theo luồng hỏng/sai trước phát hành |
| Phát hiện lỗi sau khi đã cấp | Mở quy trình sửa đổi/cấp lại theo chính sách, không sửa lịch sử âm thầm |

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng họ tên làm khóa gộp hồ sơ | Người trùng tên bị nhận nhầm phản hồi hoặc in sai ngành | Chọn người học, hồ sơ đào tạo và hồ sơ tốt nghiệp bằng định danh; kiểm tra cặp phạm vi trước mọi lần duyệt |
| Bỏ dấu để hai tên được xem là giống nhau | “Anh” và “Ánh” bị gộp, bỏ qua sai khác nhân thân thực sự | Chỉ chuẩn hóa kỹ thuật theo quy tắc đã chọn; khác ký tự phải chuyển xác minh và giữ cả giá trị nguồn |
| Người học xác nhận là tự dùng tên đang đề nghị đổi | Phản hồi bị biến thành quyết định sửa hồ sơ không đúng thẩm quyền | Kiểm tra kết luận đổi tên và nguồn đã cập nhật nếu được duyệt; chỉ tạo nháp mới sau khi căn cứ đủ |
| Lấy tên ngành hiện hành cho mọi khóa | Tên quảng bá hoặc chương trình khóa sau ghi đè danh mục áp dụng của khóa cũ | Liên kết danh mục với chương trình theo khóa; yêu cầu quyết định chuyển đổi khi đổi tên ngành |
| Duyệt dữ liệu rồi bỏ kiểm tra bản xem trước | Phông mất dấu, tên dài bị cắt hoặc sai mẫu dù nguồn đúng | Duyệt bản kết xuất đúng phiên bản mẫu; chặn khi thiếu ký tự hoặc bố cục sai, không rút gọn tên tùy ý |
| Giữ phê duyệt cũ khi dữ liệu hoặc mẫu đã đổi | Người ký chưa xem bản thực tế sẽ được in; không tái dựng được căn cứ | So phiên bản ngay khi duyệt và trước chuyển in; dừng bản lỗi thời, tạo và duyệt lại phần thay đổi |
| Gửi lại bằng cách tạo yêu cầu in mới hoặc sửa lịch sử sau in | Dễ sinh hiện vật trùng hoặc mất dấu vết bản sai đã phát hành | Đối soát cùng mã yêu cầu, xác định trạng thái/hiện vật thực tế rồi xử lý theo đúng luồng và thẩm quyền |

## Bài thực hành

Bốn bài dưới đây là bốn hồ sơ độc lập. Tên, mã và chính sách trong từng bài là giả định, không ghép với hồ sơ Minh Sơn ở mục 9.

### Bài 1. Khác biểu diễn Unicode hay khác tên?

Cơ sở Lâm Giang dùng chính sách LG-VB-v1: họ tên phải khớp hồ sơ đã xác minh sau chuẩn hóa NFC phục vụ so sánh; bản in phải giữ đầy đủ dấu, không có đơn đổi tên đang mở. Hồ sơ LG-101 có tên nguồn “Nguyễn Thị Ánh”. Bản nháp X chứa cùng ký tự nhưng được lưu ở dạng phân rã NFD; bản nháp Y ghi “Nguyễn Thị Anh”. Mọi dữ kiện khác và mẫu đều đúng, nhưng cả hai bản nháp chưa được người học xác nhận hoặc cán bộ duyệt.

Hãy phân loại X/Y, nêu có cần đổi giá trị nhân thân không, và xác định bước tiếp theo. Đầu ra phải tách “không có sai khác ký tự sau chuẩn hóa” khỏi “đã được phép chuyển in”.

### Bài 2. Cùng người nhưng khác chương trình cấp

Người học LG-202 có hai hồ sơ: DT-A theo CT-KT-v1, ngành được duyệt là “Kỹ thuật phần mềm”, hồ sơ tốt nghiệp TN-A đã duyệt; DT-B theo CT-CN-v2, ngành “Công nghệ phần mềm”, chưa có kết quả tốt nghiệp được duyệt. Đợt cấp chỉ dành cho DT-A/TN-A. Danh mục mới nhất trên màn hình hiển thị “Công nghệ phần mềm”, chưa có quyết định áp dụng tên mới cho CT-KT-v1.

Hãy xuất bộ khóa phạm vi và tên ngành có căn cứ cho bản nháp của đợt. Viết hai tiêu chí Given–When–Then ngăn chọn nhầm chương trình hoặc tự đổi tên ngành; không tự cấp thêm văn bằng cho DT-B.

### Bài 3. Người duyệt đang xem dữ liệu cũ

Hồ sơ độc lập LG-303 có nguồn nhân thân v7, nháp v3 và bản xem trước XT3 trên mẫu M3, đang chờ duyệt. Trong lúc cán bộ mở XT3, quyết định đổi tên có thẩm quyền đã được xác minh và nguồn nhân thân chuyển sang v8; theo LG-VB-v2, đổi họ tên phải tạo nháp mới và lấy lại xác nhận/phê duyệt, không được kế thừa dấu duyệt. Chưa chuyển lệnh in.

Hãy lập hành động khi cán bộ bấm duyệt XT3, các phiên bản/căn cứ cần giữ và điều kiện mới được chuyển in. Không coi bấm duyệt trên XT3 là đã duyệt mọi giá trị từ v8.

### Bài 4. Gửi lặp và lỗi phát hiện sau in

Hồ sơ LG-404 đã khóa dữ liệu IN4 và bản xem trước XT4 trên mẫu M4. Yêu cầu PRINT-404 được nơi in xác nhận tiếp nhận, sau đó cùng thông báo tiếp nhận được gửi lại do lỗi kết nối. Nơi in báo đã tạo một hiện vật nhưng bộ phận kiểm tra phát hiện thiếu dấu ở một ký tự; văn bằng chưa cấp. Chính sách giả định LG-VB-v3 yêu cầu cách ly hiện vật sai, ghi căn cứ xử lý và chỉ in lại khi được phê duyệt; chưa có phê duyệt in lại.

Hãy lập bảng gồm xử lý thông báo lặp, xử lý hiện vật sai và điều kiện in lại. Nêu trạng thái nào không được tự nhận, dữ liệu nào cần giữ, và phần bằng chứng nào không nên gửi cho đơn vị in ngoài nhiệm vụ.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** X không có sai khác ký tự theo quy tắc NFC đã cho; kiểm tra kết xuất vẫn đủ dấu và giữ nguyên nguồn đã xác minh, không tạo quyết định đổi tên chỉ vì hai cách mã hóa. Y khác tên vì “Anh” không phải “Ánh”; phải chặn và xử lý sai dữ liệu hoặc xác minh nhân thân theo căn cứ, không bỏ dấu để cho qua. Cả hai chưa được chuyển in do còn thiếu xác nhận/phê duyệt; kết quả so sánh kỹ thuật không thay các bước đó.
2. **Bài 2:** Khóa là LG-202 / DT-A / TN-A / CT-KT-v1 / đợt cấp đang xét; tên ngành là “Kỹ thuật phần mềm”. **Given** đợt chỉ bao phủ DT-A/TN-A, **When** người dùng chọn DT-B, **Then** chặn vì ngoài phạm vi và thiếu hồ sơ tốt nghiệp được duyệt. **Given** chưa có quyết định đổi danh mục cho CT-KT-v1, **When** dữ liệu hiện hành đề xuất “Công nghệ phần mềm”, **Then** không thay tên ngành trên nháp DT-A, ghi lý do nguồn không áp dụng. Cùng người học không làm hai chương trình có cùng quyền cấp.
3. **Bài 3:** Phát hiện nháp v3/XT3 dựa trên v7 đã cũ, không ghi phê duyệt cho v8 từ màn hình cũ. Đánh dấu bản cũ không được dùng cho lần chuyển in mới; tạo nháp v4 từ v8, kết xuất XT4 theo M3 nếu mẫu vẫn áp dụng, rồi lấy lại xác nhận và phê duyệt đúng cặp mới. Lưu v7/v8, quyết định đổi tên, v3/XT3 và quan hệ thay thế, người/thời điểm xử lý. Chỉ chuyển khi đúng bộ mới đã được duyệt và kiểm tra lại không có thay đổi tiếp theo.
4. **Bài 4:** Thông báo lặp chỉ cập nhật/đối soát cùng PRINT-404, không sinh yêu cầu hoặc văn bằng thứ hai. Hiện vật sai phải được cách ly, giữ liên kết PRINT-404 / IN4 / XT4 / M4 cùng chứng cứ lỗi và trạng thái chưa cấp; xác minh lỗi nằm ở nguồn, kết xuất hay in để khắc phục đúng chỗ, không tự đổi tên người học. Chưa được in lại khi chưa có phê duyệt theo LG-VB-v3; sau khi khắc phục phải kiểm tra lại bản xem trước liên quan và quản lý lần in/hiện vật theo luồng được duyệt. Không tự báo “đã cấp” hoặc xóa lịch sử lần in sai. Đơn vị in chỉ cần trường in, phiên bản, chỉ dẫn và căn cứ xử lý thuộc nhiệm vụ; không mặc định nhận ảnh giấy tờ nhân thân hoặc toàn bộ lịch sử học vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai người có cùng họ tên vẫn cần hai hồ sơ đối chiếu tách biệt?
2. Chuẩn hóa Unicode có chứng minh hai chuỗi khác dấu là cùng một họ tên không?
3. Vì sao xác nhận của người học không thay thế quyết định cập nhật hồ sơ nhân thân?
4. “Đúng dữ liệu” và “đúng bản xem trước” khác nhau ở đâu?
5. Vì sao không được dùng danh mục ngành mới nhất cho mọi người học?
6. Một thông báo tiếp nhận lặp có chứng minh có hai lần cấp văn bằng không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Họ tên không định danh duy nhất và không xác định chương trình hay lần tốt nghiệp. Chỉ khóa người học kèm hồ sơ đào tạo và hồ sơ tốt nghiệp mới chọn đúng phạm vi; dùng tên để gộp có thể nhận nhầm phản hồi.
2. Không. NFC giúp so sánh các biểu diễn tương đương của cùng ký tự; nó không xóa khác biệt có nghĩa giữa “Anh” và “Ánh” và không tự chứng minh nhân thân.
3. Người học cung cấp phản hồi và chứng cứ theo quy trình; đơn vị có thẩm quyền mới kết luận giá trị nguồn được dùng. Nếu gộp hai bước, một đề nghị chưa được xác minh có thể trở thành tên in.
4. Dữ liệu đúng vẫn có thể bị mất dấu, cắt tên hoặc đặt sai trường do mẫu/phông/kết xuất. Cần phê duyệt đúng dữ liệu lẫn bản xem trước cụ thể, không chỉ xác nhận chuỗi nguồn.
5. Danh mục có phạm vi theo chương trình, khóa và quyết định áp dụng. Bản mới có thể chỉ dành cho khóa sau; phải có căn cứ chuyển đổi mới được dùng cho hồ sơ cũ.
6. Không. Tiếp nhận là bằng chứng về yêu cầu in, không phải toàn bộ luồng cấp; thông báo lặp có thể cùng tham chiếu một yêu cầu. Phải đối soát định danh và trạng thái thực tế, không tự tạo cấp trùng.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi trường in có nguồn có thẩm quyền, chủ xác nhận và phiên bản áp dụng rõ ràng.
- [ ] Khóa phạm vi xác định đúng người học, hồ sơ đào tạo, chương trình theo khóa và hồ sơ tốt nghiệp.
- [ ] Phân biệt sai khác kỹ thuật với sai khác nhân thân/học vụ; không tự bỏ dấu hoặc đoán tên.
- [ ] Mâu thuẫn hoặc đề nghị đổi tên chưa có kết luận làm hồ sơ được giữ để xử lý, không tự cho qua.
- [ ] Phản hồi/xác nhận của người học tách khỏi phê duyệt dữ liệu và thẩm quyền sửa nguồn.
- [ ] Danh mục ngành, nội dung song ngữ và mẫu in đúng phạm vi, không lấy bản mới nhất thiếu căn cứ.
- [ ] Bản xem trước đầy đủ dấu, tên dài và trường bắt buộc, không cắt/rút gọn để vừa mẫu.
- [ ] Dấu duyệt tham chiếu đúng phiên bản dữ liệu, mẫu và bản xem trước đã được xem.
- [ ] Thay đổi đầu vào được phát hiện trước duyệt/chuyển in; bản cũ không dùng để in mới.
- [ ] Yêu cầu in dùng bộ đã khóa, có định danh và đối soát gửi lặp; chuyển in không đồng nghĩa đã cấp.
- [ ] Lỗi sau in/cấp giữ được hiện vật, bản gốc và liên kết lịch sử trước khi xử lý theo thẩm quyền.
- [ ] Quyền xem và dữ liệu gửi nơi in chỉ trong phạm vi nhiệm vụ; chứng cứ nhạy cảm không vào log chung.

Điểm cốt lõi: đối chiếu văn bằng không phải chỉ so hai chuỗi họ tên. Đó là xác nhận có căn cứ rằng **đúng người, đúng chương trình, đúng kết quả, đúng chính sách và đúng phiên bản in** đã được phê duyệt trước khi phát hành.

## Tài liệu tham khảo

Các ví dụ Minh Sơn và Lâm Giang là chính sách giả định. Khi áp dụng thật, phải kiểm tra văn bản sửa đổi/thay thế, điều khoản chuyển tiếp, loại văn bằng và quy định của cơ sở cho đúng thời điểm; không dùng bài học để tự chọn thủ tục đổi tên, thu hồi hoặc cấp lại.

1. **Bộ Giáo dục và Đào tạo, Thông tư 10/2026/TT-BGDĐT, Quy chế văn bằng, chứng chỉ của hệ thống giáo dục quốc dân.** Tra khung quản lý văn bằng, chứng chỉ và thủ tục liên quan thông tin trên văn bằng trước khi xác định thẩm quyền, hồ sơ và cách xử lý sai lệch. [Hồ sơ văn bản chính thức trên Cổng Chính phủ](https://vanban.chinhphu.vn/?docid=217140&pageid=27160).
2. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra nguồn kết quả và phạm vi công nhận tốt nghiệp để phân biệt dữ liệu học vụ có thẩm quyền với thao tác chuẩn bị in; đối chiếu quy định chuyển tiếp và quy chế cơ sở trước khi sử dụng. [Hồ sơ văn bản chính thức trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
3. **Unicode Consortium, Unicode Standard Annex #15: Unicode Normalization Forms.** Tra tương đương chuẩn tắc và NFC/NFD để so sánh biểu diễn ký tự; chuẩn hóa không thay thế xác minh nhân thân hoặc cho phép xóa dấu tên. [Đặc tả Unicode chính thức](https://www.unicode.org/reports/tr15/).
