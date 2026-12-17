# Đối soát định nghĩa số liệu giữa các đơn vị

> **Trọng tâm bài học:** Đưa từng tập số liệu đào tạo về đúng đối tượng, phạm vi, phiên bản chính sách và mốc thời gian trước khi so sánh. **Nguyên tắc cốt lõi:** Chỉ tiêu khác mục đích được giữ riêng; chỉ xác nhận các chỉ tiêu cùng định nghĩa đã khớp khi đối soát cả thành viên, lý do chênh lệch và bằng chứng, không chỉ ép hai số tổng bằng nhau.

## Mục tiêu học tập

- Phân biệt số người, hồ sơ theo học, lần đăng ký và lần thi để chọn đúng đơn vị đếm.
- Lập đặc tả chỉ tiêu có phạm vi, điều kiện học vụ, mốc T/K và nguồn xác nhận đủ để tái lập.
- Tính cầu nối giữa các tập nguồn với nhóm cộng/trừ không chồng lấn, không làm mất ý nghĩa tổng gốc.
- Kiểm chứng chênh lệch theo mã người, chương trình của khóa và căn cứ có hiệu lực thay vì chỉ so số lượng.
- Thiết kế hồ sơ đối soát, xử lý dữ liệu đến muộn và phát hành bản đính chính có thẩm quyền mà giữ lịch sử.

## 1. Vì sao cùng nói “số sinh viên” nhưng không ra cùng một số?

Trong báo cáo đào tạo, hai đơn vị có thể sử dụng cùng một nhãn nhưng đang trả lời hai câu hỏi khác nhau:

- Phòng Đào tạo đếm sinh viên có ít nhất một lần đăng ký học phần hợp lệ trong kỳ.
- Phòng Công tác sinh viên đếm người có trạng thái đang học thuộc phạm vi mình quản lý.
- Phòng Tài chính đếm người có khoản phải thu đã được ghi nhận.
- Khoa đếm người đang xuất hiện trên danh sách lớp học phần do khoa phụ trách.

Bốn số này không mặc nhiên phải bằng nhau. Người được miễn toàn bộ học phí vẫn có thể đang học. Người có khoản phải thu còn treo có thể đã hủy đăng ký. Một sinh viên có thể học các lớp do nhiều khoa tổ chức.

**Đối soát định nghĩa số liệu** là xác định mỗi số đang đo đối tượng nào, theo điều kiện và mốc nào; sau đó giải thích phần giao nhau và phần chênh lệch trên dữ liệu có thể truy vết. Mục tiêu không phải ép mọi báo cáo về một số, mà là:

1. Làm cho các chỉ tiêu có cùng định nghĩa cho cùng kết quả.
2. Giữ riêng các chỉ tiêu phục vụ mục đích khác nhau.
3. Chứng minh vì sao hai chỉ tiêu khác nhau.
4. Phân biệt chênh lệch hợp lệ với lỗi dữ liệu, lỗi áp dụng chính sách hoặc lỗi tổng hợp.

Bài học thuộc phạm vi phân tích nghiệp vụ giáo dục và đào tạo: kết nối tuyển sinh, nhập học, chương trình áp dụng, mở lớp, đăng ký, thi, điểm, học phí và tốt nghiệp. Các kỹ thuật BA nền tảng không được trình bày lại.

> Các mã cơ sở, chính sách, thời điểm và số liệu dưới đây là tình huống giả định để học. Chúng không mô tả quy chế đang có hiệu lực của một trường cụ thể. Khi áp dụng thực tế, phải thay bằng cơ sở đào tạo, văn bản và phiên bản đã được phê duyệt.

## 2. Trước hết phải thống nhất đối tượng đếm

### 2.1. Không dùng “môn”, “lớp” và “lượt học” thay thế cho nhau

| Đối tượng | Ý nghĩa dùng trong đối soát | Khóa nhận diện cần có |
|---|---|---|
| Học phần | Đơn vị trong danh mục/chương trình, có mã và số tín chỉ theo phiên bản áp dụng | Mã học phần, phiên bản nếu thuộc tính có thay đổi |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, gắn với kỳ học, lịch, sức chứa và đơn vị tổ chức | Mã lớp học phần |
| Kỳ học | Khoảng thời gian đào tạo được cơ sở định danh; không đồng nhất với khóa tuyển sinh | Mã kỳ học của cơ sở |
| Lần đăng ký | Một lần sinh viên đăng ký vào lớp học phần, với trạng thái và lịch sử xử lý riêng | Mã lần đăng ký |
| Lần thi | Một lần dự thi/đánh giá theo chính sách, liên hệ với quá trình học hoặc hồ sơ được phép dự thi | Mã lần thi và liên kết nghiệp vụ |
| Kết quả công nhận tín chỉ | Quyết định chấp nhận kết quả trước đó hoặc tương đương cho một chương trình cụ thể | Mã quyết định, dòng công nhận, chương trình đích |
| Sinh viên trong chương trình | Một người theo học một chương trình; một người có thể có nhiều hồ sơ theo học | Mã người, mã hồ sơ theo học/chương trình |

Một sinh viên đăng ký ba lớp học phần có thể tạo ba lần đăng ký nhưng chỉ đóng góp một người vào chỉ tiêu sinh viên. Thi lại một học phần không tự động tạo thêm một lần đăng ký lớp học phần. Học lại thường cần một lần đăng ký mới theo quy định áp dụng, nhưng không được suy số lần học chỉ từ số dòng điểm hoặc số lần thi.

Cần chốt cả cách xử lý một người học hai chương trình. Chỉ tiêu “người học duy nhất toàn cơ sở” dùng mã người để khử trùng. Chỉ tiêu “hồ sơ sinh viên đang học theo chương trình” có thể đếm hai hồ sơ. Cả hai đều có ích nếu tên và đơn vị đếm rõ ràng.

### 2.2. Những cặp chỉ tiêu dễ bị coi nhầm là tương đương

| Cặp thường bị so sánh | Vì sao có thể khác nhau |
|---|---|
| Trúng tuyển và đã nhập học | Có quyết định trúng tuyển chưa đồng nghĩa đã hoàn thành điều kiện nhập học |
| Đang học và có đăng ký trong kỳ | Có thể đang bảo lưu, làm đồ án theo cơ chế riêng, hoặc chưa đăng ký học phần |
| Đã gửi yêu cầu và đăng ký hợp lệ | Yêu cầu còn chờ xử lý, chờ chỗ hoặc bị từ chối không phải chỗ học đã được xác nhận |
| Tín chỉ đã đăng ký và tín chỉ được công nhận | Công nhận kết quả có thể không phát sinh lớp học phần hay lần đăng ký trong kỳ hiện tại |
| Có điểm thi và đã hoàn thành học phần | Cần xét kết quả học phần, điều kiện hoàn thành và chính sách áp dụng, không chỉ một lần thi |
| Có học phí phải thu và đang học | Hủy học, điều chỉnh phí, miễn giảm hoặc phí ngoài học phần làm hai tập khác nhau |
| Đủ điều kiện xét tốt nghiệp và đã tốt nghiệp | Còn bước thẩm định, quyết định công nhận và ngày hiệu lực theo quy trình của cơ sở |

Không chọn một cột làm “chuẩn duy nhất” cho mọi mục đích. Chọn nguồn có thẩm quyền đối với từng sự kiện: nhập học, xác nhận đăng ký, quyết định công nhận tín chỉ, kết quả phúc khảo, khoản phải thu hoặc quyết định tốt nghiệp.

## 3. Lập một bản đặc tả chỉ tiêu đủ để tái lập kết quả

Một chỉ tiêu không chỉ có tên và công thức. Bản đặc tả cần trả lời được: ai được tính, tính vào lúc nào, theo chính sách nào và từ bằng chứng nào.

### 3.1. Ví dụ bản đặc tả chung

Cơ sở giả định CS-A thống nhất chỉ tiêu sau:

| Thành phần | Nội dung đã thống nhất |
|---|---|
| Mã và phiên bản | EDU.ENROLLED_PERSON.2027.v1 |
| Tên hiển thị | Số người có đăng ký học phần hợp lệ cuối đợt |
| Mục đích | Đối soát quy mô tham gia học phần giữa Đào tạo, Công tác sinh viên và Tài chính |
| Phạm vi | Trình độ đại học tại CS-A, gồm hệ chính quy và vừa làm vừa học, kỳ HK1-2027-2028 |
| Đơn vị đếm | Người duy nhất theo mã người đã đối chiếu định danh |
| Hạt dữ liệu xét điều kiện | Từng lần đăng ký vào lớp học phần |
| Điều kiện đưa vào | Có ít nhất một lần đăng ký thuộc kỳ, trạng thái hợp lệ tại mốc nghiệp vụ, không có hủy/rút hiệu lực trước hoặc tại mốc đó |
| Điều kiện loại ra | Chỉ có yêu cầu chưa xác nhận, danh sách chờ, đăng ký bị từ chối, chỉ có công nhận tín chỉ hoặc chỉ có hồ sơ thi lại |
| Mốc nghiệp vụ T | 18:00 ngày 30/09/2027, múi giờ UTC+07:00 |
| Mốc khóa dữ liệu K | 10:00 ngày 01/10/2027, múi giờ UTC+07:00 |
| Cách nhìn thời gian | Xét hiệu lực nghiệp vụ đến T, dựa trên dữ liệu đã ghi nhận đến K |
| Chính sách báo cáo | CS-A/BCDT-2027.v1 |
| Chính sách học vụ | CS-A/QLDT-2027.v1 cùng quyết định ngoại lệ hợp lệ nếu có |
| Chương trình áp dụng | Mỗi hồ sơ theo học được gắn đúng chương trình và phiên bản áp dụng cho khóa của mình |
| Nguồn có thẩm quyền | Sổ trạng thái đăng ký và lịch sử hiệu lực do Đào tạo quản lý |
| Nguồn đối chiếu | Hồ sơ người học, danh sách lớp, quyết định học vụ, khoản phải thu và miễn giảm |
| Bằng chứng cần lưu | Mã lần chạy, phiên bản chỉ tiêu, danh sách định danh đóng góp, lý do loại, mốc T/K và phiên bản dữ liệu |

Trong ví dụ, chính sách báo cáo CS-A/BCDT-2027.v1 quy định hệ thống đăng ký có thẩm quyền xác nhận danh sách. Nếu phát hiện một xác nhận có dấu hiệu vi phạm điều kiện tiên quyết hoặc sức chứa, hồ sơ được đưa vào danh sách ngoại lệ để xử lý. Bộ phận báo cáo không tự xóa người đó để làm số liệu đẹp hơn. Cách giữ, loại hay công bố tạm một hồ sơ bất thường phải được ghi rõ trong bản đặc tả và do chủ sở hữu nghiệp vụ quyết định.

### 3.2. Công thức bằng tập hợp, không chỉ bằng tổng dòng

Gọi:

- R là tập các lần đăng ký thuộc kỳ và phạm vi đã chọn.
- V là tập các lần đăng ký trong R thỏa điều kiện hợp lệ tại T, xét dữ liệu đã biết đến K.
- person(r) là mã người đã đối chiếu của lần đăng ký r.

Khi đó:

```text
Số người có đăng ký hợp lệ = số phần tử của { person(r) | r thuộc V }
Số lần đăng ký hợp lệ      = số phần tử của V
```

Hai kết quả có đơn vị khác nhau. Không được lấy số lần đăng ký chia cho một “số học phần trung bình” để suy ra số người rồi gọi đó là số đối soát.

Một người có đăng ký ở hai khoa được tính một lần ở tổng cơ sở nhưng có thể xuất hiện một lần trong mỗi báo cáo khoa. Vì vậy:

```text
Số người toàn cơ sở không nhất thiết bằng tổng số người của từng khoa.
```

Nếu cần cộng được theo khoa, phải xác định một quy tắc phân bổ duy nhất, chẳng hạn khoa quản lý chương trình chính. Chỉ tiêu đó khác với “người đang học lớp do khoa tổ chức”; không đổi ý nghĩa ngầm trong lúc tổng hợp.

### 3.3. Những chi tiết không được bỏ trống

- “Hợp lệ” là tập trạng thái nào, lấy trạng thái tại T hay trạng thái hiện tại?
- Kỳ phụ, học kỳ hè và lớp kéo dài được gắn vào kỳ nào?
- Lớp ghép nhiều nhóm hoặc nhiều chương trình có một hay nhiều mã lớp?
- Mã người thay đổi sau nhập học được nối với mã ứng viên ra sao?
- Miễn học, miễn thi, công nhận tín chỉ và học lại có đóng góp vào chỉ tiêu không?
- Số tín chỉ lấy theo danh mục hiện tại, chương trình của khóa hay số tín chỉ đã chốt của lần đăng ký?
- Cơ sở phân hiệu khác có nằm trong phạm vi không?
- Một người theo hai chương trình được đếm một người hay hai hồ sơ?
- Dòng thiếu mã người được loại, treo để xử lý hay công bố trong nhóm chưa xác định?

Với tỷ lệ, phải đặc tả riêng tử số và mẫu số. “Tỷ lệ đạt” theo lần thi, theo lần đăng ký học phần và theo người học là ba chỉ tiêu khác nhau. Không lấy trung bình các tỷ lệ của khoa nếu trọng số và mẫu số khác nhau.

## 4. Đối soát theo chương trình của khóa và phiên bản chính sách

### 4.1. Không kiểm tra toàn bộ người học bằng chương trình mới nhất

Giả sử tại CS-A:

- Khóa K2025 áp dụng CT-CNTT-2025.v2.
- Khóa K2026 áp dụng CT-CNTT-2026.v1.
- Cùng mã học phần CS201 nhưng danh sách điều kiện tiên quyết và phương án công nhận tương đương có thể khác giữa hai phiên bản.
- Ngoại lệ phải có quyết định được phê duyệt, phạm vi người học và thời hạn hiệu lực cụ thể.

Khi Khoa cho rằng một sinh viên “không đủ điều kiện học” nhưng Đào tạo đã xác nhận đăng ký, cần đối chiếu phiên bản chương trình áp dụng cho hồ sơ theo học, kết quả đã được công nhận và quyết định ngoại lệ. Không dùng bảng tiên quyết của khóa mới để phủ định đăng ký của khóa cũ.

Hồ sơ đối soát nên mang theo mã chương trình áp dụng, khóa tuyển sinh, chính sách học vụ và bằng chứng xác nhận. Đây là ngữ cảnh giải thích tính hợp lệ, không phải các cột trang trí cuối báo cáo.

### 4.2. Các sự kiện dễ làm hai đơn vị tính khác nhau

| Tình huống | Điều phải kiểm tra | Hệ quả đối với báo cáo |
|---|---|---|
| Điều kiện tiên quyết | Kết quả đã hoàn thành/công nhận có hiệu lực tại thời điểm kiểm tra; chương trình đúng khóa | Không đồng nhất “có điểm” với “đủ tiên quyết”; chênh lệch cần đối chiếu bằng chứng |
| Trùng lịch | Phiên bản lịch nào có hiệu lực, lịch đã duyệt hay dự kiến, ngoại lệ theo chính sách nào | Đổi lịch sau T không tự thay đổi ảnh chụp cũ; không tự loại đăng ký ngoài quy tắc đã chốt |
| Tranh suất cuối | Yêu cầu, giữ chỗ tạm và xác nhận cuối là trạng thái nào; có xác nhận vượt sức chứa hay không | Hai yêu cầu không phải hai chỗ học; vượt sức chứa là ngoại lệ cần xử lý, không phải lý do tự sửa tổng |
| Danh sách chờ | Có được chuyển thành xác nhận trước T hay chỉ sau T | Chờ tại T không đóng góp vào chỉ tiêu đăng ký hợp lệ của ví dụ |
| Học lại | Mã lần đăng ký mới, liên kết với lần trước, quy tắc tính kết quả tích lũy | Có thể tăng số lần đăng ký; không làm tăng số người nếu người đó đã được đếm |
| Thi lại | Mã lần thi và quyền dự thi, có hay không một lần đăng ký mới | Không nhân số đăng ký theo số lần thi |
| Phúc khảo | Quyết định cuối, ngày hiệu lực, ngày ghi nhận và lần công bố báo cáo | Có thể thay đổi kết quả đạt/không đạt; không mặc nhiên thêm người vào danh sách đăng ký |
| Công nhận tín chỉ | Chương trình đích, học phần được thay thế, quyết định và ngày hiệu lực | Có thể đóng góp vào hoàn thành chương trình nhưng không nhất thiết vào số tín chỉ đăng ký trong kỳ |

Không gộp các tình huống thành một nhãn “dữ liệu sai”. Một trường hợp có thể đúng chính sách nhưng khác mục đích đo; một trường hợp khác thực sự là sai xác nhận.

### 4.3. Giữ riêng ba mốc thời gian

1. **Thời điểm sự kiện:** người học gửi yêu cầu, thi hoặc nộp đơn.
2. **Thời điểm hiệu lực nghiệp vụ:** đăng ký được xác nhận, hủy có hiệu lực hoặc kết quả được công nhận.
3. **Thời điểm hệ thống ghi nhận:** sự kiện được nhập/đồng bộ vào nguồn báo cáo.

Ví dụ: quyết định hủy có hiệu lực 17:00 ngày 30/09, nhưng hệ thống ghi nhận lúc 09:00 ngày 01/10. Với bản đặc tả ở trên, sự kiện này được xét vì hiệu lực trước T và đã được ghi nhận trước K.

Nếu chỉ nhận được lúc 11:00 ngày 01/10, sự kiện nằm ngoài dữ liệu đã khóa. Không ghi đè âm thầm bản đã công bố. Cần ghi nhận điều chỉnh, quyết định có phát hành bản v2 hay không và lưu liên kết với bản v1.

Một quyết định phúc khảo có hiệu lực sau T không được đưa vào ảnh chụp tại T chỉ vì lúc chạy lại đã thấy điểm mới. Ngược lại, việc sửa sai một kết quả có hiệu lực trước T cần xử lý theo quy tắc đính chính của cơ sở. Không có một quy tắc hồi tố mặc định cho tất cả trường.

## 5. Quy trình đối soát giữa các đơn vị

Sơ đồ giữ hai điểm kiểm riêng: chốt ý nghĩa trước tính toán và đối chiếu thành viên sau tính toán. Một người chưa rõ căn cứ không bị tự xóa chỉ để khớp tổng.

```mermaid
flowchart TD
    A["Thu định nghĩa, tập nguồn và quyền truy cập"] --> B["So đối tượng, phạm vi, T/K và chính sách"]
    B --> C["Chốt chỉ tiêu chung, giữ các chỉ tiêu khác mục đích"]
    C --> D["Nối định danh, kiểm nguồn và ảnh dữ liệu"]
    D --> E{"Đủ căn cứ phân loại?"}
    E -->|Chưa đủ| F["Lập ngoại lệ có chủ xử lý, không đoán kết luận"]
    F -->|Bổ sung hợp lệ| D
    E -->|Đã đủ| G["Tạo cầu nối bằng nhóm rời nhau"]
    G --> H["Tính lại tổng và so tập thành viên"]
    H --> I{"Tập chung đã khớp và ngoại lệ đã rõ?"}
    I -->|Chưa| D
    I -->|Đã rõ| J["Chủ sở hữu xác nhận theo phạm vi"]
    J --> K["Phát hành bộ kết quả, giữ dữ liệu và định nghĩa gốc"]
    K --> L{"Có bằng chứng đến sau K?"}
    L -->|Có| M["Xét đính chính, tạo bản mới nếu được duyệt"]
    M --> B
    L -->|Chưa| N["Lưu căn cứ và trạng thái sử dụng của bản công bố"]
```

### Bước 1. Thu bản định nghĩa đang dùng, không chỉ thu tổng

Với mỗi đơn vị, yêu cầu cung cấp:

- Mục đích báo cáo và tên chỉ tiêu.
- Đơn vị đếm, phạm vi người học, kỳ học và chương trình.
- Bộ trạng thái đưa vào/loại ra.
- Mốc hiệu lực, mốc lấy dữ liệu và phiên bản dữ liệu.
- Nguồn có thẩm quyền và quy tắc nối định danh.
- Danh sách đóng góp vào tổng, kèm mã lý do; chỉ cung cấp các trường cần thiết.

Một tệp Excel chỉ có “Tổng: 1.230” không đủ để đối soát. Ngược lại, cũng không cần chia sẻ toàn bộ hồ sơ cá nhân, giấy tờ hoặc nội dung đơn phúc khảo để giải thích số đếm.

### Bước 2. Lập ma trận khác biệt

| Chiều đối chiếu | Đào tạo | Công tác sinh viên | Tài chính |
|---|---|---|---|
| Đối tượng chính | Lần đăng ký, sau đó khử trùng người | Hồ sơ người học | Người có khoản phải thu |
| Phạm vi | Chính quy và vừa làm vừa học | Chính quy thuộc đơn vị quản lý | Người có phát sinh thu trong kỳ |
| Trạng thái | Xác nhận, chưa hủy/rút có hiệu lực tại T | Đang học | Khoản phải thu đã ghi nhận |
| Mốc | T và K theo bản đặc tả | Có thể lấy trạng thái hiện tại | Có thể lấy ngày hạch toán |
| Kết luận ban đầu | Gần định nghĩa chỉ tiêu chung | Cần cầu nối phạm vi và hoạt động học | Cần cầu nối loại khoản thu, hủy và miễn giảm |

Không kết luận đơn vị nào sai chỉ từ ma trận này. Trước hết xác nhận đây có đúng là những định nghĩa họ đang sử dụng hay không.

### Bước 3. Chốt một chỉ tiêu chung và các chỉ tiêu vẫn giữ riêng

Ví dụ, thống nhất dùng EDU.ENROLLED_PERSON.2027.v1 để đối soát quy mô học phần, nhưng vẫn giữ:

- Số người đang học thuộc diện Công tác sinh viên quản lý.
- Số người có khoản phải thu học phí học phần.
- Số người có phí thi lại hoặc phí khác.
- Số hồ sơ đủ điều kiện xét tốt nghiệp.

Không đổi tên tất cả thành “số sinh viên hiện tại”. Cần thể hiện rõ chỉ tiêu chung phục vụ câu hỏi nào và không được dùng thay cho câu hỏi nào.

### Bước 4. Đưa dữ liệu về cùng phạm vi và tạo tập chênh lệch

Đối chiếu bằng mã định danh đã nối chuẩn, không dựa vào họ tên giống nhau. Tách ít nhất:

- Có ở cả hai tập.
- Chỉ có ở đơn vị A.
- Chỉ có ở đơn vị B.
- Chưa nối được định danh.
- Có định danh nhưng chưa phân loại được lý do.

Trong từng nhóm, kiểm tra lần đăng ký và sự kiện nguồn. Tránh nối một lần đăng ký với nhiều lần thi rồi đếm lại dòng đăng ký. Cũng tránh nối với nhiều dòng thu và nhiều dòng công nhận tín chỉ trong cùng một bảng phẳng, vì số dòng có thể nhân lên mà nghiệp vụ không phát sinh thêm.

### Bước 5. Gán nguyên nhân và quyết định xử lý

Dùng nhóm nguyên nhân có thể hành động:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Khác định nghĩa | Đang học nhưng không có đăng ký kỳ này | Giữ chỉ tiêu riêng, ghi cầu nối |
| Khác phạm vi | Bỏ sót hệ vừa làm vừa học | Chuẩn hóa phạm vi hoặc đổi tên chỉ tiêu |
| Khác thời gian | Hủy có hiệu lực trước T nhưng chưa đồng bộ tại lần lấy dữ liệu | Áp dụng T/K và quy tắc phiên bản |
| Khác chính sách | Dùng sai chương trình của khóa | Chủ sở hữu học vụ xác minh, sửa nguồn nếu có lỗi |
| Sai định danh | Một người có hai mã chưa nối | Xử lý theo quy trình quản trị định danh |
| Sai dữ liệu nguồn | Hai xác nhận cho một chỗ cuối vượt sức chứa | Đơn vị có thẩm quyền xử lý; báo cáo ghi ngoại lệ |
| Sai tổng hợp | Đếm nhiều lần vì nối với bảng thi | Sửa cách tổng hợp, chạy lại có phiên bản |
| Chưa đủ bằng chứng | Thiếu quyết định công nhận được viện dẫn | Treo ngoại lệ, giao người xử lý và thời hạn |

Nếu một người có nhiều nguyên nhân, phải có quy tắc phân loại ưu tiên hoặc biểu diễn giao nhau rõ ràng. Không cộng các nhóm chồng lấn để “giải thích hết” chênh lệch.

### Bước 6. Phê duyệt, công bố và giữ đường truy vết

Chủ sở hữu chỉ tiêu phê duyệt định nghĩa. Chủ sở hữu dữ liệu xác nhận sự kiện thuộc phạm vi mình. Người tổng hợp không tự quyết nội dung học vụ còn tranh chấp.

Gói đối soát cần có:

- Tổng trước đối soát và tổng theo định nghĩa chung.
- Các nhóm cộng/trừ không trùng nhau.
- Danh sách ngoại lệ chưa giải quyết.
- Phiên bản chỉ tiêu, chương trình/chính sách tham chiếu và dữ liệu.
- Người xác nhận, thời điểm xác nhận và phạm vi trách nhiệm.
- Quy tắc đính chính hoặc công bố lại.

Bản công bố không nên chỉ ghi “đã thống nhất”. Phải biết thống nhất định nghĩa nào, ở mốc nào và còn ngoại lệ nào ảnh hưởng kết quả.

## 6. Sản phẩm mẫu: ba tổng khác nhau nhưng đều có lời giải

### 6.1. Dữ kiện

Áp dụng đúng chỉ tiêu và mốc T/K ở mục 3 tại CS-A:

- Đào tạo báo cáo **1.180 người** có đăng ký hợp lệ.
- Công tác sinh viên báo cáo **1.205 người chính quy đang học**.
- Tài chính báo cáo **1.230 người có khoản phải thu**.

Ba tổng ban đầu có đơn vị là người đã khử trùng trong từng tập, không phải dòng đăng ký hoặc dòng thu. Sau khi nối định danh, đã xác nhận không còn mã trùng hay mã chưa khớp trong tình huống này.

Kết quả phân tích từng tập như sau. Các nhóm loại trừ trong mỗi cầu nối bên dưới **rời nhau**, và nhóm bổ sung không có trong tập ban đầu.

### 6.2. Cầu nối từ Công tác sinh viên

Trong 1.205 người chính quy đang học:

- 40 người không có bất kỳ lần đăng ký hợp lệ nào tại T.
- 1.165 người còn lại có đăng ký hợp lệ.
- Có thêm 15 người vừa làm vừa học có đăng ký hợp lệ, nằm ngoài phạm vi thống kê ban đầu của Công tác sinh viên.

| Bước | Thay đổi | Số người sau bước |
|---|---:|---:|
| Tổng ban đầu của Công tác sinh viên | | 1.205 |
| Loại người không có đăng ký hợp lệ | -40 | 1.165 |
| Bổ sung hệ vừa làm vừa học có đăng ký hợp lệ | +15 | 1.180 |

Không sửa 1.205 thành 1.180 trong báo cáo “người chính quy đang học” nếu định nghĩa gốc vẫn giữ nguyên. Chỉ tạo một cột/chỉ tiêu theo định nghĩa chung và lưu cầu nối.

### 6.3. Cầu nối từ Tài chính

Trong 1.230 người có khoản phải thu:

- 22 người đã hủy toàn bộ đăng ký có hiệu lực trước hoặc tại T nhưng khoản phải thu chưa được điều chỉnh hết.
- 15 người chỉ có phí ngoài đăng ký học phần, chẳng hạn phí thi lại theo cơ chế của ví dụ.
- 18 người chỉ ở danh sách chờ nhưng đã có khoản phải thu tạm theo quy trình giả định của CS-A.
- 1.175 người còn lại có đăng ký hợp lệ.
- Có 5 người có đăng ký hợp lệ được miễn toàn bộ khoản phải thu, không xuất hiện trong tập ban đầu của Tài chính.

| Bước | Thay đổi | Số người sau bước |
|---|---:|---:|
| Tổng ban đầu của Tài chính | | 1.230 |
| Loại người chỉ còn khoản thu của đăng ký đã hủy | -22 | 1.208 |
| Loại người chỉ có phí ngoài đăng ký học phần | -15 | 1.193 |
| Loại người chỉ chờ chỗ, chưa được xác nhận | -18 | 1.175 |
| Bổ sung người được miễn toàn bộ khoản phải thu | +5 | 1.180 |

```text
1.230 - 22 - 15 - 18 + 5 = 1.180
1.205 - 40 + 15         = 1.180
```

Quy trình thu tạm cho người chờ chỗ trong ví dụ chỉ là một dữ kiện tình huống, không phải khuyến nghị áp dụng cho cơ sở khác.

Đã cân bằng số tổng chưa phải kết thúc. Cần so sánh tập người sau chuyển đổi với tập 1.180 người của Đào tạo. Hai tập có cùng kích thước vẫn có thể gồm những người khác nhau. Điều kiện hoàn tất là các phần “chỉ có ở một bên” đã hết hoặc được ghi nhận thành ngoại lệ được duyệt.

### 6.4. Các ca biên để kiểm tra định nghĩa

Bảng sau là các ca kiểm tra độc lập, **không cộng thêm vào các tổng 1.180/1.205/1.230**.

| Ca kiểm tra | Dữ kiện tại T | Đóng góp vào chỉ tiêu chung |
|---|---|---|
| Một người, hai lớp hợp lệ | Có hai lần đăng ký khác nhau | 1 người, không phải 2 |
| Học lại sau lần trước không đạt | Lần đăng ký cũ đã kết thúc; lần mới được xác nhận trong kỳ | 1 người nếu chưa được đếm từ đăng ký khác |
| Chỉ nằm danh sách chờ | Chưa chuyển thành xác nhận | 0 người |
| Chỉ có công nhận 3 tín chỉ | Có quyết định cho chương trình của khóa, không có đăng ký kỳ này | 0 người; có thể đóng góp vào chỉ tiêu hoàn thành chương trình |
| Chỉ dự thi lại | Không tạo lần đăng ký lớp học phần mới trong kỳ | 0 người theo định nghĩa này |
| Hai yêu cầu tranh suất cuối | Một yêu cầu được xác nhận, một yêu cầu chờ | Chỉ người được xác nhận đóng góp nếu không có đăng ký hợp lệ khác |
| Điểm tăng sau phúc khảo | Quyết định hiệu lực sau T, danh sách đăng ký không thay đổi | Không đổi số người tại T |
| Hủy ghi nhận muộn | Hủy hiệu lực trước T, ghi nhận sau K | Đưa vào quy trình đính chính; không thay bản đã khóa một cách âm thầm |

Nếu cả hai yêu cầu tranh suất cuối đều được xác nhận trái quy tắc sức chứa, đó là ngoại lệ học vụ cần điều tra. Không tùy tiện chọn một người để loại khỏi báo cáo. Cần quyết định xử lý ở nguồn và đánh giá ảnh hưởng đến bản công bố.

### 6.5. Bộ bàn giao hoàn chỉnh cho các đơn vị

Dựa trên toàn bộ dữ kiện đã xác nhận ở mục 6.1–6.3, chuyên viên lập gói DS-CS-A-01. Giả định bổ sung phục vụ kiểm chứng đầu-cuối: ba chủ nguồn đã xác nhận các tập và cầu nối trong phạm vi mình; chủ sở hữu chỉ tiêu đã duyệt sử dụng bản định nghĩa EDU.ENROLLED_PERSON.2027.v1. Các mã ảnh dữ liệu bên dưới chỉ là mã minh họa, không phải sự kiện thật đã phát sinh.

| Thành phần gói DS-CS-A-01 | Nội dung chuyển giao đã kiểm tra |
|---|---|
| Phạm vi chung | CS-A; HK1-2027-2028; chính quy và vừa làm vừa học; khử trùng theo mã người |
| Căn cứ và thời gian | EDU.ENROLLED_PERSON.2027.v1; CS-A/BCDT-2027.v1; CS-A/QLDT-2027.v1; T = 30/09/2027 18:00; K = 01/10/2027 10:00, UTC+07:00 |
| Bản dữ liệu | DT-K1, CTSV-K1 và TC-K1 giữ nguyên danh sách đóng góp, trạng thái tại T và phần đã biết đến K |
| Tổng Đào tạo | 1.180 người; tập tham chiếu theo thẩm quyền được quy định trong ca |
| Cầu nối Công tác sinh viên | 1.205 − 40 + 15 = 1.180; loại và bổ sung theo nhóm rời nhau đã xác nhận |
| Cầu nối Tài chính | 1.230 − 22 − 15 − 18 + 5 = 1.180; không lấy số chênh lệch thuần 50 làm một nhóm lý do |
| Đối chiếu thành viên | Hai tập sau chuyển đổi khớp từng mã với 1.180 người của Đào tạo; phần chỉ có một bên và mã chưa nối đều bằng 0 trong ca này |
| Các chỉ tiêu vẫn giữ | 1.205 người chính quy đang học và 1.230 người có khoản phải thu vẫn mang tên, phạm vi và tổng gốc; không sửa về 1.180 |
| Kết luận được phép dùng | Số người đăng ký hợp lệ theo định nghĩa chung là 1.180; không suy ra số hồ sơ đã tốt nghiệp, lượt thi hoặc công nợ đã thu |
| Hồ sơ và quyền nhận | Bản tổng hợp cung cấp cầu nối, phiên bản và kết luận; tệp chi tiết có mã người/nguồn chỉ cấp cho đầu mối được phân quyền |
| Phê duyệt và duy trì | Lưu ai xác nhận nguồn nào, ai duyệt định nghĩa và mốc xác nhận thực tế; bằng chứng sau K đi luồng đính chính liên kết DS-CS-A-01 |

Luồng hoàn tất là nhận ba bộ định nghĩa và nguồn, nối định danh, phân loại chênh lệch, tính hai cầu nối, đối chiếu tập người, nhận xác nhận rồi phát hành cùng một bộ kết luận cho các nơi sử dụng. Không lấy một email “đồng ý số tổng” thay cho bằng chứng về tập thành viên.

**Ba quyết định thiết kế có chủ đích:**

1. **Giữ báo cáo nguồn song song với chỉ tiêu đã chuẩn hóa.** Tổng 1.205 hoặc 1.230 không sai chỉ vì khác 1.180; giữ tên gốc giúp người nhận không dùng số đăng ký thay số công nợ hoặc phạm vi người đang học.
2. **Gắn cầu nối với tập thành viên và nhóm rời nhau.** Phần Tài chính ra khỏi tập là 55 người, phần đi vào là 5 người; chỉ lưu chênh 50 sẽ mất hai chiều chuyển đổi và che lỗi cộng chồng.
3. **Khóa định nghĩa và ảnh dữ liệu theo T/K.** Có thể tái lập lý do đưa vào/loại ra và biết bản nào đã dùng bằng chứng đến muộn; không để lần chạy lại đọc trạng thái hiện tại rồi âm thầm thay số đã công bố.

**Nhánh ngoại lệ.** Nếu hai tập sau chuyển đổi vẫn cùng 1.180 nhưng có hai mã chỉ ở Đào tạo và hai mã chỉ ở Tài chính, gói phải ghi rõ bốn hồ sơ cần phân loại; không ký kết luận “khớp từng người” khi chưa đủ căn cứ. Nếu sau K nhận thêm quyết định hủy hiệu lực trước T, giữ DS-CS-A-01 và chuyển yêu cầu đính chính có nguồn, tác động dự kiến và người phê duyệt; số của bản mới chỉ được xác định sau khi đánh giá đúng người đó còn đăng ký hợp lệ khác hay không.

## 7. Hồ sơ chênh lệch phải đủ để một đơn vị khác kiểm chứng

Một dòng chênh lệch nên có các trường sau:

| Nhóm trường | Nội dung tối thiểu |
|---|---|
| Nhận diện | Mã đối soát, mã người hoặc mã thay thế đã kiểm soát, mã hồ sơ theo học |
| Ngữ cảnh | Cơ sở, kỳ học, khóa tuyển sinh, chương trình áp dụng |
| Nguồn nghiệp vụ | Mã lần đăng ký/lần thi/quyết định hoặc khoản phải thu liên quan |
| Thời gian | Ngày hiệu lực, ngày ghi nhận, mốc T/K của lần chạy |
| Hai cách nhìn | Có/không trong tập A, có/không trong tập B, kết quả theo định nghĩa chung |
| Nguyên nhân | Mã lý do, bằng chứng, nhóm chênh lệch có chồng lấn hay không |
| Trách nhiệm | Đơn vị xử lý, người xác nhận, trạng thái và hạn giải quyết |
| Kết thúc | Giữ nguyên do khác định nghĩa, sửa nguồn, sửa tổng hợp hoặc phát hành lại |

Trong báo cáo tổng hợp, dùng số lượng và nhóm lý do. Danh sách định danh chi tiết chỉ mở cho người có nhiệm vụ; không gửi đại trà đơn phúc khảo, thông tin học phí cá nhân hay hồ sơ nhập học. Mã hóa tên người không có nghĩa là dữ liệu chắc chắn hết nhạy cảm nếu vẫn có thể nối lại.

Khi trao đổi giữa các đơn vị, một kết luận tốt có dạng:

> Theo EDU.ENROLLED_PERSON.2027.v1, tại mốc T và dữ liệu khóa K, số người có đăng ký hợp lệ là 1.180. Chênh lệch so với 1.230 người có khoản phải thu được giải thích bằng 55 người không thuộc tập đăng ký hợp lệ và 5 người thuộc tập đăng ký hợp lệ nhưng không có khoản phải thu. Hai tập sau chuyển đổi khớp từng mã người; không còn ngoại lệ chưa phân loại trong tình huống này.

Kết luận không nên là: “Tài chính đếm sai 50 sinh viên”. Chênh lệch thuần 50 che giấu hai chiều dịch chuyển 55 và 5, đồng thời đánh đồng hai mục đích báo cáo.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa có thể kiểm chứng |
|---|---|---|
| Mỗi tháng đổi bộ lọc hoặc thêm danh sách loại trừ để ép số bằng nhau | Định nghĩa không ổn định; tháng sau không tái lập được và không biết ai bị loại | Chốt phiên bản định nghĩa, mã lý do và người có thẩm quyền; giữ bộ lọc gốc, tạo cầu nối riêng |
| Dùng trạng thái hiện tại để dựng số ở mốc quá khứ | Đăng ký xác nhận sau T bị đưa vào hoặc hủy ghi nhận sau K bị tính như đã biết từ trước | Lấy lịch sử hiệu lực và ảnh dữ liệu theo T/K; nếu thiếu lịch sử phải công bố giới hạn, không tự khẳng định đã tái lập |
| Cộng số người của các khoa hoặc nhân dòng theo lần thi | Người có nhiều lớp xuất hiện nhiều lần, số dòng tăng dù số người không tăng | Tính trên mã lần đăng ký đúng hạt rồi khử trùng theo mã người; chỉ cộng theo khoa khi có quy tắc phân bổ duy nhất |
| Tính công nhận tín chỉ như tín chỉ giảng dạy trong kỳ | Quyết định công nhận không nhất thiết phát sinh lớp, nhu cầu giảng dạy hay học phí kỳ này | Dùng quyết định cho đúng chỉ tiêu hoàn thành chương trình; chỉ đếm đăng ký khi thật sự có lần đăng ký hợp lệ theo đặc tả |
| Chấp nhận chênh nhỏ mà chưa biết lý do | Một mã trùng có thể ảnh hưởng quyền xét tốt nghiệp, còn chênh lớn do phạm vi lại hợp lệ | Phân loại nguyên nhân và tác động đến hồ sơ; quy định người xử lý và điều kiện chấp nhận ngoại lệ, không dùng riêng tỷ lệ phần trăm |
| Sửa bảng tổng nhưng giữ nguồn hoặc ánh xạ sai | Lần chạy sau lệch lại và không biết bản công bố đã sửa ở đâu | Xác định nơi lỗi: nguồn, định danh, tổng hợp hay định nghĩa; giao đúng chủ sở hữu sửa và lưu phiên bản/đính chính |
| Cộng các nhóm lý do chồng lấn hoặc chỉ so chênh lệch thuần | Một người bị trừ hai lần; số tổng có thể khớp do một lỗi cộng bù một lỗi trừ | Lập hợp tập loại, tách nhóm rời nhau bằng quy tắc ưu tiên được chốt; so cả phần thêm, phần thiếu và mã chưa phân loại |

## Bài thực hành

### Bài 1. Tính hai cầu nối độc lập tại CS-B

Đây là tình huống riêng, không liên quan các tổng ở mục 6.

CS-B muốn đối soát “người có đăng ký học phần hợp lệ” trong kỳ HK2-2027-2028. Phạm vi gồm cả chính quy và vừa làm vừa học. Mốc nghiệp vụ là 17:00 ngày 15/02/2028; mốc khóa dữ liệu là 09:00 ngày 16/02/2028, UTC+07:00. Áp dụng chính sách giả định CS-B/BCDT-2028.v1, với điều kiện đếm giống ví dụ mục 3.

Công tác sinh viên cung cấp 920 người chính quy đang học, trong đó 35 người không có đăng ký hợp lệ tại mốc nghiệp vụ. Có thêm 20 người vừa làm vừa học có đăng ký hợp lệ ngoài tập này.

Tài chính cung cấp 945 người có khoản phải thu. Trong đó có ba nhóm rời nhau:

- 18 người đã hủy toàn bộ đăng ký có hiệu lực trước mốc nghiệp vụ, ghi nhận trước mốc khóa.
- 12 người chỉ có phí thi lại, không có lần đăng ký học phần trong kỳ.
- 16 người chỉ ở danh sách chờ.

Có 6 người có đăng ký hợp lệ được miễn toàn bộ khoản phải thu, không nằm trong tập Tài chính. Dữ liệu đã nối định danh và không có mã chưa khớp.

Ngoài ra có một dòng thông tin: một sinh viên đăng ký hai lớp hợp lệ và có ba lần thi gắn với quá trình học. Chưa biết sinh viên này đã nằm trong các tập trên hay chưa.

Yêu cầu:

1. Tính tổng theo định nghĩa chung từ từng nguồn và viết cầu nối.
2. Có được cộng thêm người có hai lớp và ba lần thi vào kết quả không? Vì sao?
3. Hai tổng bằng nhau đã đủ kết luận hoàn tất chưa?
4. Nếu sau mốc khóa mới nhận được một quyết định hủy có hiệu lực trước mốc nghiệp vụ, phải làm gì?
5. Nêu các thông tin còn cần để kiểm tra một đăng ký bị khoa nghi ngờ sai điều kiện tiên quyết.

### Bài 2. Cùng tổng bốn người nhưng sai thành viên

Ca độc lập tại CS-C dùng chỉ tiêu C-REG-v1: người duy nhất có ít nhất một lần đăng ký được xác nhận thuộc kỳ tại T, dữ liệu đã ghi nhận đến K; chỉ ở danh sách chờ thì không tính. Nguồn Đào tạo có tập {S01, S02, S03, S04}. Tập Tài chính đã được chuyển đổi lại là {S01, S02, S04, S05}; cả hai báo bốn người. S02 có hai lần đăng ký và ba lần thi. Đã xác minh S03 có một đăng ký hợp lệ trước T/K nhưng bị bỏ sót khi chuyển đổi; S05 chỉ ở danh sách chờ tại T, không có đăng ký hợp lệ khác, nhưng bị đưa vào nhầm. Các mã đều đã nối chuẩn.

Yêu cầu: nêu phần giao, hai phần chỉ có ở một bên, phép sửa tập Tài chính và kết luận sau sửa. Giải thích vì sao không tăng tổng theo số lần đăng ký/thi của S02, và vì sao số bốn trước sửa không phải bằng chứng đối soát thành công.

### Bài 3. Hai lý do loại chồng lấn

Ca độc lập CS-D muốn đếm người có đăng ký hợp lệ theo D-REG-v2 tại T/K đã chốt. Tập Tài chính gồm 200 mã người duy nhất. Có tập H gồm 12 người đã hủy toàn bộ đăng ký hợp lệ trước T, tập P gồm 9 người chỉ còn phí thi lại và không có đăng ký hợp lệ trong kỳ; H và P giao nhau đúng 3 người. Ngoài hợp H và P, 182 người còn lại đều có đăng ký hợp lệ. Có thêm 7 người đăng ký hợp lệ được miễn toàn bộ khoản thu, nằm ngoài 200 mã Tài chính; không có nguyên nhân khác hay mã chưa nối.

Yêu cầu: tính số người theo chỉ tiêu chung; lập cầu nối bằng nhóm rời nhau, ưu tiên xếp vào H trước rồi mới P không thuộc H; so với cách trừ 12 và 9 độc lập. Nếu Đào tạo cũng báo bằng kết quả đúng, còn điều gì cần kiểm để ký hoàn tất?

### Bài 4. Thiết kế đính chính khi dữ liệu đến sau K

Ca độc lập CS-E dùng E-REG-v3, T = 30/09/2027 18:00, K1 = 01/10/2027 10:00, UTC+07:00. Gói D1 đã công bố 100 người theo dữ liệu biết đến K1. Đến 10:15, nguồn có thẩm quyền gửi quyết định hủy của Q01 hiệu lực lúc 17:00 ngày 30/09; Q01 chỉ có đúng một lần đăng ký và không còn đăng ký hợp lệ nào khác. Đồng thời A02 được xác nhận đăng ký lúc 19:00 ngày 30/09, không có đăng ký trước đó; A02 không thuộc 100 người D1. Không có thay đổi nào khác. Quy tắc CS-E cho phép lập bản đính chính trên K2 = 01/10/2027 11:00 sau phê duyệt, giữ nguyên T.

Yêu cầu: thiết kế ít nhất bốn tiêu chí Given–When–Then cho tiếp nhận bằng chứng, tính số D2, phê duyệt/phát hành và tái lập D1. Nêu tập bị loại/bổ sung, vì sao không được lấy Q01 ra rồi thêm A02 chỉ để giữ tổng 100, cùng bộ căn cứ và phạm vi dữ liệu gửi cho từng đơn vị.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Đối chiếu năm yêu cầu của tình huống CS-B:



**Câu 1**

```text
Từ Công tác sinh viên: 920 - 35 + 20          = 905 người
Từ Tài chính:          945 - 18 - 12 - 16 + 6 = 905 người
```

Hai số là kết quả chuyển đổi về cùng định nghĩa, không thay thế ý nghĩa của hai tổng nguồn.

**Câu 2**

Không được cộng thêm. Dòng thông tin không xác định một người nằm ngoài các tập đã thống kê. Hai lần đăng ký và ba lần thi cũng không tương ứng năm người. Cần mã người, mã lần đăng ký và quan hệ giữa chúng để đối chiếu.

**Câu 3**

Chưa đủ. Phải đối chiếu thành viên của hai tập 905 người, phân loại các phần chỉ có ở một bên và xác nhận không còn ngoại lệ chưa giải quyết hoặc phải công bố chúng.

**Câu 4**

Ghi nhận sự kiện đến muộn và ảnh hưởng dự kiến, giữ nguyên bản đã khóa, xin xử lý theo quy tắc đính chính của CS-B. Nếu phát hành lại, tạo phiên bản mới có lý do và liên kết với phiên bản trước; không sửa âm thầm số đã công bố.

**Câu 5**

Cần cơ sở và kỳ học, hồ sơ theo học, khóa tuyển sinh, chương trình áp dụng cùng phiên bản, học phần/lớp học phần, mã lần đăng ký, thời điểm kiểm tra điều kiện, kết quả học/công nhận có hiệu lực, chính sách tiên quyết và quyết định ngoại lệ nếu có. Không kết luận chỉ từ mã học phần hoặc chương trình mới nhất.

**Bài 2.** Phần giao là {S01, S02, S04}; chỉ ở Đào tạo là {S03}, chỉ ở tập Tài chính đã chuyển đổi là {S05}. Loại S05 và thêm S03 theo bằng chứng đã xác minh, được {S01, S02, S03, S04}, vẫn bốn người nhưng nay đúng thành viên. S02 chỉ đóng góp một người; hai lần đăng ký và ba lần thi không làm người đó thành năm người. Trước sửa, số bốn chỉ che sự thay thế một người đúng bằng một người sai; sau sửa mới có thể xác nhận hai tập khớp trong phạm vi dữ kiện.

**Bài 3.** Hợp H và P có 12 + 9 − 3 = 18 người. Cầu nối rời nhau là 200 − 12 − (9 − 3) + 7 = 189; nhóm trừ sau là P không thuộc H, gồm 6 người. Cách 200 − 12 − 9 + 7 = 186 trừ lặp ba mã giao nhau, làm thiếu ba người. Lưu được từng mã thuộc H, P và nhóm miễn thu; nếu Đào tạo cũng có 189 thì vẫn phải so tập thành viên, phần chỉ có một bên và ngoại lệ trước kết luận khớp.

**Bài 4.** Bốn tiêu chí mẫu:

1. **Given** D1 đã khóa ở K1, **When** nhận quyết định hủy lúc 10:15, **Then** lưu ngày nhận thực tế, hiệu lực trước T và người nguồn xác nhận; giữ D1 là bản đã công bố, mở yêu cầu đính chính chứ không sửa mất ảnh cũ.
2. **Given** dữ liệu tới K2 đã được xác minh và chỉ có thay đổi nêu trong đề, **When** tính D2 với T không đổi, **Then** loại Q01, không thêm A02 vì xác nhận 19:00 sau T; D2 = 99 người. Chênh một người được giải thích bằng một mã ra khỏi tập, không phải bù bằng mã khác mục tiêu thời gian.
3. **Given** D2 = 99 mới là đề nghị, **When** chưa có phê duyệt đính chính, **Then** không công bố D2 như bản chính thức; sau phê duyệt phát hành D2 liên kết D1, nêu định nghĩa E-REG-v3, T/K2, lý do và bản nào đang dùng.
4. **Given** yêu cầu tái lập D1, **When** dùng E-REG-v3 và dữ liệu biết đến K1, **Then** tái hiện 100 theo bộ căn cứ cũ, không kéo bằng chứng nhận 10:15 vào K1. Tái lập D2 dùng K2 cho 99; bảo toàn lịch sử không đồng nghĩa coi D1 chưa từng cần đính chính.

Gói bằng chứng cần giữ hai ảnh, quyết định hủy và xác nhận A02, mã lần đăng ký/mã người, phiên bản chỉ tiêu, T/K1/K2, bảng chênh và căn cứ phê duyệt. Bản tổng hợp gửi số và lý do; danh sách mã và chứng cứ chi tiết chỉ mở cho người có nhiệm vụ. Không gửi toàn bộ hồ sơ cá nhân để chứng minh một chênh lệch đếm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số người có khoản phải thu và số người có đăng ký hợp lệ không bắt buộc bằng nhau?
2. “Hạt dữ liệu xét điều kiện” khác “đơn vị đếm” thế nào, và vì sao phải lưu cả hai?
3. Tại sao tổng số người toàn cơ sở có thể nhỏ hơn tổng số người của từng khoa?
4. Hai mã có cùng họ tên có đủ căn cứ để nối thành một người không? Cần gì thay thế?
5. Tại sao quyết định công nhận tín chỉ hoặc điểm phúc khảo có thể thay chỉ tiêu tiến độ mà không làm tăng người đăng ký trong kỳ?
6. Một gói đối soát đã giải thích hết chênh lệch số tổng có thể còn chưa đủ điều kiện kết thúc vì lý do nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai chỉ tiêu dùng điều kiện thành viên khác nhau. Người được miễn toàn bộ thu có thể đăng ký hợp lệ; người còn khoản thu có thể đã hủy hoặc chỉ còn phí ngoài học phần. Cần cầu nối đúng phạm vi, không sửa hai tổng gốc cho giống nhau.
2. Hạt điều kiện có thể là từng lần đăng ký để xác định hợp lệ, còn kết quả cần đếm là người đã khử trùng. Bỏ một trong hai dễ làm nhiều lần thi nhân bản đăng ký hoặc nhiều lớp biến thành nhiều người.
3. Một người học lớp ở nhiều khoa được tính trong từng tập khoa nhưng chỉ một lần ở tập hợp toàn cơ sở. Chỉ cộng được khi đã định nghĩa một cách phân bổ duy nhất, và khi đó ý nghĩa chỉ tiêu có thể đã khác.
4. Không. Họ tên trùng không chứng minh cùng người, còn một người đổi mã không tự thành hai người. Cần mã định danh đã nối, căn cứ quản trị định danh và người có thẩm quyền xác nhận; phần chưa nối phải hiện là ngoại lệ.
5. Chỉ tiêu tiến độ có thể dùng kết quả được chọn hoặc công nhận cho đúng chương trình, còn chỉ tiêu đăng ký cần một lần đăng ký hợp lệ trong kỳ. Không phát sinh thêm lần đăng ký thì không tự thêm thành viên chỉ từ quyết định hay điểm.
6. Hai tập cùng kích thước vẫn có thể khác mã; nhóm lý do có thể chồng lấn hoặc còn mã chưa phân loại, thiếu xác nhận nguồn/thẩm quyền. Phải giữ các vấn đề đó có người xử lý và phạm vi kết luận, không ký “khớp hoàn toàn” chỉ vì phương trình cân.

</details>


## Checklist nghiệm thu / rà soát

- [ ] Tên chỉ tiêu chỉ ra đúng đối tượng, đơn vị đếm và mục đích.
- [ ] Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- [ ] Phạm vi cơ sở, hệ đào tạo, chương trình và khóa được chốt.
- [ ] Điều kiện học vụ tham chiếu đúng chương trình của khóa và phiên bản chính sách.
- [ ] Mốc hiệu lực, mốc khóa dữ liệu, múi giờ và cách xử lý dữ liệu đến muộn đã rõ.
- [ ] Đã tách yêu cầu, danh sách chờ, xác nhận, hủy/rút và các ngoại lệ.
- [ ] Học lại, thi lại, phúc khảo và công nhận tín chỉ không làm nhân sai số đếm.
- [ ] Các nhóm cộng/trừ có bằng chứng, không bị cộng chồng.
- [ ] Đã đối chiếu tập định danh, không chỉ đối chiếu tổng.
- [ ] Ngoại lệ có người chịu trách nhiệm và kết luận xử lý.
- [ ] Bản công bố lưu được phiên bản định nghĩa, dữ liệu và quyết định đính chính.
- [ ] Danh sách chi tiết chỉ được chia sẻ đúng phạm vi cần thiết.

**Điểm cốt lõi:** số liệu đào tạo chỉ so sánh được khi thống nhất cả đối tượng, phạm vi, thời gian và chính sách. Một cầu nối có thể kiểm chứng giữa các tập dữ liệu có giá trị hơn việc buộc các bảng tổng hiện cùng một con số.

## Tài liệu tham khảo

Các chỉ tiêu, mốc và chính sách CS-A đến CS-E trong bài là giả định học tập; các nguồn sau hỗ trợ thiết kế định nghĩa và bằng chứng, không thay quy chế báo cáo, học vụ hay quyền chia sẻ dữ liệu của cơ sở Việt Nam.

1. **Eurostat, Pupils and students — enrolments (educ_uoe_enr), Reference Metadata in ESMS.** Tra các mục khái niệm thống kê, đơn vị, phạm vi, thời kỳ tham chiếu, khả năng so sánh và sửa đổi dữ liệu để thấy vì sao tên gọi “sinh viên” cần định nghĩa đầy đủ; không dùng định nghĩa thống kê UOE thay điều kiện đăng ký học phần nội bộ. [Trang phương pháp chính thức](https://ec.europa.eu/eurostat/cache/metadata/en/educ_uoe_enr_esms.htm).
2. **W3C, The RDF Data Cube Vocabulary.** Tra phần dimensions, attributes, measures và Data Structure Definitions để tham khảo cách tách giá trị đo khỏi chiều phạm vi và đơn vị; dùng cho tư duy mô tả chỉ tiêu, không bắt buộc triển khai RDF trong bài. [Khuyến nghị W3C](https://www.w3.org/TR/vocab-data-cube/).
3. **W3C, PROV-Overview.** Tra mô hình nguồn gốc dữ liệu, hoạt động tạo dữ liệu, người chịu trách nhiệm và quan hệ phiên bản để thiết kế đường truy vết từ báo cáo tới ảnh nguồn và lần đính chính; tài liệu tổng quan này không quy định thẩm quyền học vụ của cơ sở. [Tài liệu tổng quan chính thức](https://www.w3.org/TR/prov-overview/).

