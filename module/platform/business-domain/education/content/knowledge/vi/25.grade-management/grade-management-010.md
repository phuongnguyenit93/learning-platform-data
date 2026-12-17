# Công bố điểm cho sinh viên và ghi nhận thời điểm bắt đầu phúc khảo

> **Trọng tâm bài học:** Thiết kế việc công bố đúng phiên bản kết quả cho đúng sinh viên, lần đăng ký và lần thi, đồng thời xác định mốc mở và hạn phúc khảo có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chỉ dùng sự kiện được chính sách của cơ sở đào tạo công nhận làm căn cứ thời gian; không đánh đồng duyệt điểm, gửi thông báo hoặc mở xem với công bố có hiệu lực.

## Mục tiêu học tập

- Phân biệt kết quả đã duyệt, bản công bố có hiệu lực, thông báo và hồ sơ phúc khảo.
- Xác định đúng sinh viên, lần đăng ký, lần thi và phiên bản chương trình theo khóa cho mỗi bản công bố.
- Tính mốc mở, hạn gốc và hạn điều chỉnh từ sự kiện cùng phiên bản chính sách áp dụng.
- Thiết kế hồ sơ công bố và tiêu chí nghiệm thu cho công bố từng người, gửi lại thông báo và sửa điểm.
- Xử lý lỗi quyền xem, nộp sát hạn, học lại và gia hạn mà không làm mất lịch sử hoặc mở sai quyền phúc khảo.

## 1. Công bố điểm là một sự kiện học vụ có hiệu lực

Một giảng viên đã lưu điểm không có nghĩa là sinh viên đã được thông báo điểm. Một bảng điểm đã được duyệt cũng chưa chắc đã được công bố. Tương tự, thao tác “gửi email” không chứng minh rằng điểm đã được cung cấp trên kênh chính thức.

Trong quản lý đào tạo, công bố điểm cần giải quyết đồng thời hai việc:

1. Cho đúng sinh viên tiếp cận đúng kết quả đã được phép công bố.
2. Ghi nhận căn cứ thời gian để xác định quyền và hạn nộp phúc khảo của kết quả đó.

Nếu chỉ đổi trạng thái bảng điểm thành “Đã công bố” nhưng không lưu phiên bản điểm, đối tượng nhận, thời điểm hiệu lực và chính sách áp dụng, cơ sở đào tạo khó trả lời các câu hỏi khi có tranh chấp: sinh viên được thấy điểm nào, từ lúc nào, hạn được tính ra sao và vì sao một đơn bị coi là quá hạn.

Bài học thuộc phạm vi nghiệp vụ giáo dục và đào tạo của `BUSINESS_DOMAIN_EDUCATION`, tập trung vào đoạn từ điểm đã được phê duyệt đến khi sinh viên có quyền tiếp cận và yêu cầu phúc khảo. Việc tính điểm, chấm lại bài, thu phí hay ra quyết định sửa điểm là các quy trình liên quan, không được đồng nhất với việc công bố.

> Mọi mã cơ sở, chương trình, chính sách và mốc thời gian bên dưới đều là dữ liệu giả định để phân tích. Không xem thời hạn minh họa là quy định chung của các trường hoặc là quy định pháp luật hiện hành.

## 2. Xác định đúng kết quả đang được công bố

### 2.1. Không dùng riêng mã học phần để xác định bảng điểm

Một học phần có thể được mở nhiều lớp, qua nhiều kỳ, được đăng ký học lại và có nhiều lần thi. Các đối tượng này cần tách biệt:

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình | `CSDL201` – Cơ sở dữ liệu |
| Lớp học phần | Một lần tổ chức dạy học cụ thể | `CSDL201-26A`, thuộc kỳ `HK1-2026-2027` |
| Kỳ học | Khoảng tổ chức đào tạo có lịch và quy định riêng | `HK1-2026-2027` |
| Lần đăng ký | Việc một sinh viên đăng ký học phần trong một lớp cụ thể | `DK-SV042-01` là lần học đầu; `DK-SV042-02` có thể là lần học lại |
| Lần thi | Một lần dự thi được xác định trong phạm vi đăng ký và kế hoạch thi | `THI-DK-SV042-01-L1` |
| Loại kết quả | Điểm thành phần, điểm thi hoặc điểm tổng kết được phép công bố | `DIEM_THI_KET_THUC` |
| Phiên bản kết quả | Một bản giá trị và trạng thái điểm được lưu có lịch sử | `KQ042-v1`, sau sửa có `KQ042-v2` |

Lần thi thứ hai không mặc nhiên là lần đăng ký học lại. Phúc khảo lần thi thứ nhất cũng không tạo ra lần thi thứ hai. Một điểm thi được công bố chưa nhất thiết là điểm tổng kết học phần.

Khóa nghiệp vụ của kết quả cần truy về ít nhất sinh viên, lần đăng ký, loại kết quả và lần thi nếu loại kết quả có gắn với thi. Khi có nhiều thành phần đánh giá, cần thêm thành phần đánh giá. Học phần, lớp và kỳ có thể lấy qua quan hệ đã xác lập, nhưng không được mất dấu khi hiển thị hoặc xuất chứng từ.

### 2.2. Hai sinh viên cùng lớp có thể không dùng cùng một quy định

Lớp học phần có thể chứa sinh viên từ nhiều khóa hoặc chương trình. Vì vậy, không suy ra chính sách phúc khảo chỉ từ lớp học phần, năm hiện tại hay ngày công bố.

Trước khi công bố, cần xác định:

- Cơ sở đào tạo chịu trách nhiệm kết quả.
- Khóa tuyển sinh và phiên bản chương trình áp dụng cho lần đăng ký.
- Phạm vi áp dụng của quy định: hệ đào tạo, loại đánh giá, kỳ học hoặc nhóm người học.
- Mã và phiên bản chính sách học vụ, ngày hiệu lực và điều khoản chuyển tiếp.
- Quyết định ngoại lệ nếu sinh viên hoặc kết quả có ngoại lệ được phê duyệt.

Một sinh viên khóa cũ học lại cùng lớp với khóa mới có thể vẫn thuộc chính sách cũ. Quy tắc này phải được xác nhận từ quy định của cơ sở, không do hệ thống tự đoán. Chương trình theo khóa còn giúp phân biệt kết quả học tại trường với kết quả được công nhận tín chỉ. Công nhận tín chỉ không mặc nhiên có bài thi nội bộ để phúc khảo; nếu có quyền yêu cầu xem xét thì phải định danh đúng loại yêu cầu và cơ quan xử lý.

## 3. Hồ sơ công bố cần những gì?

Nên tách **đợt công bố**, **bản công bố cho từng kết quả** và **thông báo gửi ra ngoài**. Đây là các đối tượng nghiệp vụ khác nhau dù cùng xuất hiện trên một màn hình quản trị.

| Nhóm dữ liệu | Thông tin cần ghi | Mục đích |
|---|---|---|
| Định danh | Mã đợt công bố, mã bản công bố, mã kết quả và phiên bản | Không nhầm giữa các lần phát hành |
| Phạm vi | Sinh viên, cơ sở, lớp học phần, kỳ học, lần đăng ký, loại điểm, lần thi nếu có | Gắn quyền xem và quyền phúc khảo đúng kết quả |
| Nội dung công bố | Giá trị điểm, thang điểm, trạng thái kết quả, ghi chú được phép hiển thị | Tái hiện được điều sinh viên đã nhận |
| Căn cứ | Phiên bản chương trình, chính sách áp dụng, phê duyệt và ngoại lệ | Giải thích vì sao dùng quy tắc đó |
| Hiệu lực | Kênh chính thức, thời điểm dự kiến, thời điểm công bố thực tế | Tách lịch dự định khỏi việc đã có hiệu lực |
| Phúc khảo | Đối tượng được phúc khảo, mốc mở, hạn gốc, cách tính hạn, hạn điều chỉnh nếu có | Đánh giá yêu cầu nhất quán |
| Truy vết | Người duyệt, người thực hiện, lý do sửa/thu hồi, liên kết bản cũ và bản mới | Không xóa lịch sử khi có thay đổi |
| Thông báo | Kênh, trạng thái gửi, thời điểm gửi, lỗi chuyển phát | Theo dõi việc nhắc sinh viên mà không thay thế sự kiện công bố |

Đợt công bố có thể bao gồm 200 sinh viên nhưng chỉ 198 bản công bố thành công. Không được lấy thời điểm bắt đầu đợt làm thời điểm bắt đầu phúc khảo cho hai sinh viên chưa được công bố. Nếu cơ sở yêu cầu công bố đồng loạt toàn lớp, tính toàn vẹn của toàn đợt phải là điều kiện bắt buộc: chưa đủ điều kiện thì chưa cho bản nào có hiệu lực.

## 4. Luồng nghiệp vụ từ duyệt điểm đến mở phúc khảo

### Bước 1: Chốt phạm vi và điều kiện công bố

Người phụ trách kiểm tra đúng lớp, kỳ, danh sách người học và loại kết quả. Các kết quả chưa đủ điều kiện cần được nhận diện riêng, chẳng hạn đang chờ xác minh vắng thi, chưa hoàn thành đánh giá hoặc có kết luận xử lý chưa được phê duyệt.

Không dùng điểm `0` để thay cho “chưa có điểm”, “chưa được công bố” hay “đang chờ xử lý”. Đây là các trạng thái khác nhau và có thể dẫn đến quyền phúc khảo khác nhau.

### Bước 2: Xác nhận phê duyệt và phiên bản

Chỉ đưa vào công bố phiên bản được người có thẩm quyền phê duyệt. Nếu điểm thay đổi sau khi duyệt nhưng trước giờ phát hành, phải kiểm tra lại phê duyệt. Không để bản đã duyệt trỏ đến một giá trị có thể bị sửa âm thầm.

Phân quyền cụ thể tùy cơ sở. Ví dụ, giảng viên nhập điểm, bộ môn duyệt và phòng đào tạo công bố. Không mặc định mọi trường đều có ba vai trò này hoặc cùng một cơ chế phân tách trách nhiệm.

### Bước 3: Gắn chính sách và tính trước khoảng phúc khảo

Với mỗi kết quả, xác định có được phúc khảo hay không, bắt đầu theo sự kiện nào, thời hạn bao lâu và có ngoại lệ gì. Trước khi xác nhận, màn hình quản trị cần cho thấy số bản đủ điều kiện, số bản bị giữ lại, loại chính sách áp dụng và cảnh báo thiếu căn cứ.

Nếu các sinh viên trong cùng lớp có chính sách khác nhau, việc tính hạn phải theo từng bản công bố hoặc nhóm có cùng căn cứ. Không thay chúng bằng một hạn chung chỉ để thao tác thuận tiện.

### Bước 4: Công bố trên kênh chính thức

Sự kiện công bố phải gắn với việc nội dung thực sự được cung cấp theo kênh mà chính sách công nhận. Với cổng đào tạo, đó có thể là thời điểm bản điểm và quyền truy cập tương ứng có hiệu lực thành công.

Lệnh công bố lúc 08:55, lịch dự kiến 09:00 và việc công bố thực tế 09:07 là ba mốc khác nhau. Nếu chính sách lấy mốc công bố thực tế, không được dùng 08:55 hoặc 09:00 để rút ngắn quyền của sinh viên.

### Bước 5: Ghi nhận thời gian và phát thông báo

Sau khi việc công bố có hiệu lực, lưu thời điểm bắt đầu và kết thúc phúc khảo theo chính sách đã gắn. Gửi thông báo qua email, ứng dụng hoặc kênh được cho phép; theo dõi riêng kết quả gửi.

Trong mô hình lấy cổng đào tạo làm kênh chính thức, lỗi email không tự động làm mất hiệu lực công bố. Ngược lại, email gửi thành công không chữa được việc bản điểm chưa xuất hiện hoặc sinh viên bị cấp sai quyền trên cổng. Nếu cơ sở chọn thông báo cá nhân làm căn cứ bắt đầu, mô hình phải dùng đúng sự kiện và bằng chứng mà chính sách đó định nghĩa.

### Bước 6: Hiển thị và tiếp nhận yêu cầu

Sinh viên cần thấy rõ điểm nào, thuộc lần học/lần thi nào, công bố khi nào, được phúc khảo nội dung gì và hạn nộp cụ thể. Khi tiếp nhận yêu cầu, hệ thống đối chiếu kết quả và bản công bố mà sinh viên đang khiếu nại, không chỉ kiểm tra một ô “đang trong đợt phúc khảo”.

```mermaid
flowchart TD
    A["Phiên bản điểm được duyệt"] --> B["Kiểm tra đối tượng, chương trình và chính sách"]
    B --> C{"Đủ điều kiện công bố?"}
    C -->|Không| D["Giữ lại và làm rõ căn cứ"]
    C -->|Có| E["Lên lịch hoặc công bố ngay"]
    E --> F{"Nội dung và quyền xem có hiệu lực?"}
    F -->|Chưa| G["Ghi lỗi, chưa mở phúc khảo"]
    G --> E
    F -->|Có| H["Lưu bản công bố, mốc mở và hạn"]
    H --> I["Sinh viên xem đúng kết quả"]
    H --> J["Gửi và theo dõi thông báo riêng"]
    H --> K["Tiếp nhận đơn theo bản công bố và hạn hiệu lực"]
```

Sơ đồ diễn tả chính sách minh họa dùng cổng đào tạo làm kênh chính thức. Nhánh lỗi không được sinh mốc mở giả; việc thử lại phải dùng đúng phiên bản đã duyệt và kiểm tra lại quyền trước khi ghi nhận hiệu lực.

## 5. Định nghĩa thời điểm bắt đầu và kết thúc cho chính xác

### 5.1. Chính sách phải trả lời đủ các câu hỏi

“Phúc khảo trong vòng 7 ngày” chưa đủ để triển khai. Cần xác định:

- Bảy ngày liên tục, bảy ngày lịch hay bảy ngày làm việc?
- Bắt đầu ngay tại thời điểm công bố hay từ đầu ngày kế tiếp?
- Ngày công bố có được tính vào thời hạn hay không?
- Mốc kết thúc là đúng giờ công bố, cuối một ngày hay giờ làm việc hành chính?
- Dùng múi giờ nào? Nếu tính ngày làm việc thì dùng lịch làm việc và nghỉ lễ của cơ sở nào, phiên bản nào?
- Đúng tại thời điểm hết hạn có được nhận không?
- Một đơn được coi là nộp khi bấm gửi, khi được ghi nhận, khi tải đủ chứng cứ hay khi hoàn thành khoản phí bắt buộc?
- Sự cố cổng, thay đổi điểm, thu hồi và công bố lại ảnh hưởng tới hạn như thế nào?

Các câu trả lời là nội dung quy định học vụ, không phải lựa chọn kỹ thuật mặc định. Nếu chính sách chưa rõ, cần chủ thể có thẩm quyền làm rõ trước khi vận hành; không để mỗi bộ phận hiểu theo một cách.

### 5.2. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa | Có tự động làm mở phúc khảo không? |
|---|---|---|
| Lưu điểm | Điểm được nhập vào hệ thống nội bộ | Không |
| Duyệt điểm | Phiên bản đã qua phê duyệt | Không, trừ khi quy định xác định đây đồng thời là công bố chính thức |
| Dự kiến công bố | Lịch đã đặt | Không nếu chưa công bố thực tế |
| Công bố có hiệu lực | Nội dung đã được cung cấp hợp lệ trên kênh chính thức | Có nếu chính sách chọn đây làm căn cứ |
| Gửi email | Hệ thống gửi lời nhắc | Không trong mô hình lấy cổng làm kênh chính thức |
| Sinh viên mở xem | Lần truy cập được ghi nhận | Không tự đổi hạn nếu chính sách không lấy mốc này |
| Đơn được tiếp nhận | Yêu cầu có biên nhận hợp lệ theo quy định | Dùng để xét đúng hạn, không phải mốc mở chung |

Việc sinh viên chưa đăng nhập không đồng nghĩa chưa được công bố nếu chính sách đã quy định công bố hợp lệ trên cổng. Tuy nhiên, nhật ký “đã xem” cũng không chứng minh rằng mọi sinh viên khác đều có khả năng truy cập. Khi có khiếu nại về mất quyền hoặc sự cố cổng, cần kiểm tra riêng bằng chứng khả dụng và xử lý ngoại lệ theo quy định.

### 5.3. Ví dụ về một quy tắc đủ rõ

Giả sử **Cơ sở đào tạo An Minh**, chương trình `CNTT-K2026-v1`, áp dụng chính sách `AM-PK-2026.2` cho điểm thi kết thúc của các lần đăng ký thuộc chương trình này:

- Kênh chính thức: cổng đào tạo cá nhân.
- Bắt đầu: thời điểm bản điểm và quyền xem có hiệu lực trên cổng.
- Thời lượng: đúng 7 × 24 giờ liên tục, kể cả ngày nghỉ.
- Múi giờ hiển thị: `Asia/Ho_Chi_Minh`, các ví dụ dùng `+07:00`.
- Khoảng nhận đơn: từ mốc bắt đầu, có nhận tại mốc đầu và không nhận tại mốc cuối.
- Nộp hợp lệ: yêu cầu đúng đối tượng, đủ trường bắt buộc và được máy chủ ghi nhận thành công; lưu nháp hoặc bắt đầu tải tệp chưa được coi là nộp.
- Không có điều kiện thanh toán trong ví dụ này.
- Xem muộn và email đến muộn không tự đổi hạn. Gia hạn cần quyết định có căn cứ, phạm vi và mốc mới.

Nếu công bố thực tế lúc `2026-11-02T09:00:00+07:00`:

```text
Mở phúc khảo:       02/11/2026 09:00:00 (UTC+07:00)
Hạn gốc:           09/11/2026 09:00:00 (UTC+07:00)
Điều kiện đúng hạn: mở_phúc_khảo ≤ thời_điểm_tiếp_nhận < hạn_hiệu_lực
```

Đây là khoảng nửa kín: `08:59:59` ngày 09/11 còn trong hạn; đúng `09:00:00` đã hết hạn. Nếu cơ sở muốn nhận đến hết ngày 09/11, đó là một quy tắc khác và phải ghi rõ, không chỉ đổi cách trình bày trên giao diện.

## Sản phẩm mẫu: công bố một đợt điểm và mở đúng quyền phúc khảo

Xét học phần `CSDL201`, lớp `CSDL201-26A`, kỳ `HK1-2026-2027` tại cơ sở An Minh. Ba sinh viên SV042, SV043, SV044 thuộc chương trình `CNTT-K2026-v1`, áp dụng `AM-PK-2026.2`; cơ sở cho phép công bố theo từng kết quả. Đầu vào gồm phiên bản điểm, phê duyệt, danh sách được xem và chính sách tại mục 5.3. Các dữ liệu sau là các trường hợp độc lập trong cùng đợt, không cộng dồn thời hạn giữa các sinh viên.

| Sinh viên và đối tượng | Kết quả được phép công bố | Sự kiện thực tế | Kết luận theo `AM-PK-2026.2` |
|---|---|---|---|
| SV042, `DK-SV042-01`, lần thi L1 | `KQ042-v1`: điểm thi 6,0/10 | Có hiệu lực trên cổng 02/11 lúc 09:00 | Mở 02/11 09:00, hạn 09/11 09:00 |
| SV043, `DK-SV043-01`, lần thi L1 | `KQ043-v1`: điểm thi 7,5/10 | Lỗi cấp quyền, được sửa và công bố có hiệu lực 03/11 lúc 10:30 | Mở 03/11 10:30, hạn 10/11 10:30 |
| SV044, `DK-SV044-01`, lần thi L1 | Chưa có kết luận về trạng thái dự thi | Chưa đủ điều kiện duyệt và công bố | Chưa mở phúc khảo cho kết quả chưa được công bố |

SV042 nhận email ngày 03/11 nhưng đến ngày 05/11 mới mở cổng. Theo chính sách minh họa, hạn vẫn là 09/11 lúc 09:00. SV043 không được áp hạn của SV042 vì việc cung cấp kết quả hợp lệ cho SV043 xảy ra muộn hơn.

Nếu một sinh viên khóa 2024 học lại trong lớp này, phải kiểm tra chương trình và chính sách của lần đăng ký đó trước. Bảng trên không đủ căn cứ để áp `AM-PK-2026.2` cho người học khóa 2024.

Về downstream, bản công bố điểm thi không tự quyết định việc được đăng ký học phần tiên quyết, điều kiện học lại hoặc xét tốt nghiệp. Những quy trình đó cần biết loại kết quả nào đã chính thức có hiệu lực theo chương trình của từng khóa. Không dùng một thông báo điểm thi để thay cho kết luận đạt học phần nếu quy định yêu cầu điểm tổng kết và điều kiện bổ sung.

### Hồ sơ đầu ra và tiêu chí chấp nhận đầu-cuối

Bộ phận phụ trách tạo đợt `CB-CSDL201-26A-01`, xác minh phê duyệt của `KQ042-v1` và `KQ043-v1`; riêng SV044 bị giữ lại vì chưa đủ căn cứ. Sau khi phát hành trên cổng và khắc phục lỗi quyền của SV043, đầu ra cuối cùng phải là hồ sơ sau. Các mốc trong bảng cùng năm 2026, múi giờ UTC+07:00.

| Bản công bố | Định danh kết quả | Trạng thái, bằng chứng hiệu lực | Mốc mở / hạn gốc | Thông báo và tiếp nhận |
|---|---|---|---|---|
| `CB042-v1` | SV042; `DK-SV042-01`; L1; `DIEM_THI_KET_THUC`; `KQ042-v1` = 6,0/10 | Có hiệu lực; lưu phê duyệt đúng v1 và bằng chứng cấp quyền cá nhân | 02/11 09:00 / 09/11 09:00 | Email đến 03/11 không đổi hạn; đơn ghi nhận trước hạn được cấp biên nhận |
| `CB043-v1` | SV043; `DK-SV043-01`; L1; `DIEM_THI_KET_THUC`; `KQ043-v1` = 7,5/10 | Có hiệu lực từ khi sửa xong quyền; giữ nhật ký thất bại trước đó | 03/11 10:30 / 10/11 10:30 | Chỉ nhận yêu cầu theo mốc của `CB043-v1`, không dùng hạn của SV042 |
| Chưa phát hành cho SV044 | SV044; `DK-SV044-01`; L1; đang xác minh trạng thái dự thi | Giữ lại; chưa có kết quả đủ điều kiện và chưa có bản công bố hiệu lực | Chưa có / chưa có | Hiển thị trạng thái chờ xử lý, không giả lập điểm 0 hoặc đồng hồ phúc khảo |

Mỗi hồ sơ đã phát hành còn lưu chung căn cứ cơ sở An Minh, `CNTT-K2026-v1`, `AM-PK-2026.2`, mã đợt, người thực hiện và thời điểm ghi nhận. Hồ sơ tiếp nhận phải tham chiếu mã bản công bố, kết quả và thời điểm biên nhận, không chỉ mã học phần.

| Mã nghiệm thu | Given — dữ kiện đã có | When — hành động | Then — đầu ra phải kiểm chứng |
|---|---|---|---|
| SP-01 | `KQ042-v1` được duyệt; cổng và quyền SV042 có hiệu lực 02/11 09:00 | Xác nhận công bố | Lưu `CB042-v1` và khoảng nhận `[02/11 09:00, 09/11 09:00)`; SV042 thấy đúng điểm 6,0 cùng căn cứ |
| SP-02 | SV043 chưa có quyền trong lần phát hành đầu | Theo dõi kết quả đợt | Không tạo mốc mở cho SV043; sau sửa quyền 03/11 10:30 mới ghi hiệu lực và hạn riêng |
| SP-03 | `CB042-v1` đã có hiệu lực; không sửa điểm, không gia hạn | Gửi lại email ngày 05/11 | Giữ nguyên mã bản, mốc mở và hạn; chỉ thêm lịch sử thông báo |
| SP-04 | SV042 chưa có đơn; bản v2 sửa sai điểm thành 6,5 được duyệt | Công bố bản thay thế 04/11 14:00 | Lưu `CB042-v2`, liên kết thay thế v1 và hạn 11/11 14:00; giữ nguyên hồ sơ v1 |
| SP-05 | Nhánh độc lập giữ nguyên v1; đơn đủ nội dung | Máy chủ ghi nhận 09/11 08:59:59 | Tiếp nhận và cấp biên nhận đúng thời điểm; nếu ghi nhận đúng 09:00:00 thì ngoài hạn và cần xét ngoại lệ riêng nếu có |

Ba lựa chọn thiết kế quan trọng:

1. **Một bản cho một kết quả và người nhận:** lỗi quyền của SV043 không rút ngắn thời gian của người đó hoặc kéo dài vô cớ cho SV042. Nếu chính sách đổi sang công bố nguyên đợt, phải thay điều kiện hiệu lực, không chỉ thay một nhãn giao diện.
2. **Lưu căn cứ và thời gian bất biến:** giữ bản đã công bố, chương trình theo khóa và chính sách giúp tái hiện quyết định đúng hạn, kể cả khi trường ban hành quy định mới sau đó.
3. **Tách phát hành, thông báo và xử lý đơn:** gửi lại email không tạo quyền mới; hết hạn nhận đơn không hủy hồ sơ đang xử lý. Sửa giá trị có bản thay thế và căn cứ riêng thay vì ghi đè dữ liệu sinh viên từng thấy.

Nhánh SP-04 là nhánh thay thế, không cộng vào SP-05. Nếu SV042 đã có đơn trước khi sửa điểm, không áp tự động SP-04: liên kết hồ sơ đơn với cả bản gốc và bản thay thế, chuyển người có thẩm quyền giải quyết theo điều khoản đã nêu ở mục 7.2.

## 7. Xử lý công bố lại, sửa điểm và sự cố

### 7.1. Gửi lại thông báo không tạo đợt phúc khảo mới

Khi email lỗi rồi được gửi lại, bản công bố trên cổng vẫn là bản cũ nếu điểm và hiệu lực không thay đổi. Cần tránh tạo thêm bản công bố hoặc tính lại bảy ngày chỉ vì người quản trị bấm “Gửi lại”.

Tương tự, tải lại trang hoặc thực hiện lại một yêu cầu công bố đã thành công phải dẫn về cùng kết quả nghiệp vụ, không sinh hai hạn khác nhau cho cùng một bản công bố.

### 7.2. Sửa điểm phải bảo toàn bản đã công bố

Nếu điểm `KQ042-v1` từ 6,0 được sửa thành `KQ042-v2` là 6,5, cần lưu bản cũ, bản mới, phê duyệt, lý do và mối quan hệ thay thế. Sinh viên phải biết bản nào hiện hành và vì sao thay đổi.

Không có quy tắc phổ quát rằng mọi lần sửa đều mở lại toàn bộ thời hạn. Cơ sở phải quy định riêng cho các trường hợp như sửa lỗi nhập điểm, công bố nhầm kết quả, phúc khảo đã có kết luận hoặc đổi nội dung đánh giá ảnh hưởng quyền lợi.

Để tiếp tục ví dụ, giả sử `AM-PK-2026.2` quy định bổ sung:

- Gửi lại thông báo hoặc sửa lỗi trình bày không làm đổi giá trị và đối tượng kết quả: không mở lại hạn.
- Sửa sai giá trị điểm thi trước khi có đơn: công bố bản thay thế và mở lại 7 × 24 giờ từ hiệu lực của bản thay thế cho chính kết quả đó.
- Kết luận chấm phúc khảo: không tự mở một vòng phúc khảo mới bằng nút thông thường; quyền kiến nghị tiếp theo đi theo quy trình riêng nếu có.
- Nếu đã có đơn rồi mới phát hiện cần sửa điểm: chuyển người có thẩm quyền xử lý liên kết hồ sơ; không tự đóng đơn hoặc làm mất quyền của sinh viên.

Như vậy, nếu SV042 chưa có đơn và `KQ042-v2` được công bố hợp lệ ngày 04/11 lúc 14:00, bản mới có hạn 11/11 lúc 14:00. Lịch sử vẫn giữ mốc 02/11 và hạn gốc 09/11 của bản cũ. Không sửa đè mốc cũ thành 04/11 rồi coi như chưa từng có công bố trước đó.

### 7.3. Thu hồi không được xóa chứng cứ

Trường hợp công bố nhầm người, nhầm lần thi hoặc sai nội dung, có thể cần ngừng hiển thị ngay để hạn chế ảnh hưởng. Thu hồi phải ghi rõ ai thực hiện, lúc nào, lý do và các đối tượng bị ảnh hưởng. Bản công bố vẫn được giữ trong lịch sử có kiểm soát.

Việc thu hồi không tự có nghĩa “đã nộp đơn thì hủy đơn”, “đồng hồ dừng” hoặc “công bố lại thì bắt đầu từ đầu”. Mỗi tác động cần căn cứ chính sách hoặc quyết định xử lý cụ thể. Đơn đã nhận phải tiếp tục được truy vết tới kết quả và bản công bố ban đầu.

### 7.4. Sự cố truy cập và gia hạn

Phân biệt sự cố toàn cổng, lỗi quyền của một sinh viên, lỗi thiết bị cá nhân và việc sinh viên chưa chủ động xem. Chúng không mặc nhiên có cùng cách xử lý.

Một quyết định gia hạn cần chỉ rõ:

- Bản công bố, nhóm sinh viên hoặc loại kết quả được áp dụng.
- Khoảng sự cố và bằng chứng đã xác minh.
- Hạn cũ, hạn mới, người phê duyệt và lý do.
- Cách xử lý đơn đã gửi, đơn đang chờ xử lý và các yêu cầu từng bị từ chối do thời gian.
- Kênh thông báo và thời điểm quyết định có hiệu lực.

Ví dụ cơ sở ban hành ngoại lệ cho SV042, đổi hạn từ 09/11 09:00 thành 10/11 09:00. Hệ thống cần hiển thị hạn đang có hiệu lực cùng căn cứ gia hạn; không xóa hạn gốc và không gia hạn cho cả lớp nếu quyết định chỉ áp dụng cho một sinh viên.

## 8. Các trạng thái cần độc lập

Một cột trạng thái duy nhất thường không đủ mô tả đúng nghiệp vụ.

| Trục trạng thái | Ví dụ | Điều không được suy diễn |
|---|---|---|
| Kết quả | Nháp, đã duyệt, có bản sửa | Đã duyệt không có nghĩa đã công bố |
| Bản công bố | Đã lên lịch, có hiệu lực, thu hồi, được thay thế | Đã lên lịch không có nghĩa sinh viên đã xem được |
| Khoảng phúc khảo | Chưa mở, đang mở, đã hết hạn; có ngoại lệ nếu được duyệt | Hết hạn nhận đơn không có nghĩa các đơn đã nộp đều giải quyết xong |
| Hồ sơ phúc khảo | Đã tiếp nhận, cần bổ sung, đang xử lý, đã có kết luận | Đang xử lý không tạo lần thi mới |
| Thông báo | Chờ gửi, đã gửi, lỗi gửi | Đã gửi không phải bằng chứng bản điểm có hiệu lực |

Khoảng phúc khảo có thể được suy ra từ các mốc thời gian và quyết định điều chỉnh thay vì cập nhật thủ công mỗi phút. Dù biểu diễn thế nào, sự kiện công bố và lịch sử điều chỉnh phải là căn cứ nhất quán cho giao diện, cổng tiếp nhận và báo cáo.

## 9. Quy tắc nghiệp vụ có thể kiểm chứng

Các quy tắc dưới đây áp dụng cho cơ sở An Minh và chính sách minh họa đã mô tả, không phải yêu cầu mặc định cho mọi cơ sở đào tạo.

| Mã | Quy tắc | Bằng chứng hoặc kết quả cần kiểm tra |
|---|---|---|
| CB-01 | Chỉ công bố phiên bản kết quả đã được phê duyệt cho đúng đối tượng | Có mã phê duyệt khớp phiên bản và lần đăng ký/lần thi |
| CB-02 | Mỗi bản công bố phải có căn cứ chương trình và chính sách áp dụng | Tra được mã, phiên bản và phạm vi; không chỉ tham chiếu “quy định mới nhất” |
| CB-03 | Hiệu lực công bố đòi hỏi nội dung và quyền xem hợp lệ trên cổng | Bản lỗi hoặc chưa được cấp quyền không bị ghi nhận là đã công bố thành công |
| CB-04 | Hạn được tính từ công bố thực tế của từng kết quả | Không lấy giờ bắt đầu tác vụ hàng loạt hoặc giờ gửi email làm mốc thay thế |
| CB-05 | Nhận đơn trong khoảng có đầu, không có cuối | Kiểm tra đúng mốc mở, sát hạn và đúng tại hạn |
| CB-06 | Đơn phải tham chiếu đúng kết quả và bản công bố | Không lấy hạn lần học trước để xét đơn lần học lại |
| CB-07 | Gửi lại cùng bản công bố không tạo hạn mới | Giữ nguyên mã bản công bố và lịch sử thời hạn |
| CB-08 | Sửa giá trị điểm tạo phiên bản có truy vết, xử lý thời hạn theo đúng nhánh quy định | Không sửa ngầm bản sinh viên đã thấy |
| CB-09 | Gia hạn phải có quyết định đúng phạm vi | Có hạn gốc, hạn hiệu lực, lý do, người duyệt và người được hưởng |
| CB-10 | Sinh viên chỉ xem dữ liệu được phép của chính mình | Không công khai danh sách điểm cá nhân qua đường dẫn dùng chung |

Quyền xem điểm và quyền phúc khảo là hai quyền khác nhau. Điểm vẫn có thể tiếp tục được xem sau khi hết hạn phúc khảo. Một người có quyền xuất bảng điểm quản trị cũng chưa chắc có quyền công bố, thu hồi hoặc sửa hạn.

## 10. Thông tin sinh viên cần nhìn thấy

Một màn hình chỉ có dòng “Cơ sở dữ liệu: 6,0” là chưa đủ. Tối thiểu cần trình bày:

- Tên và mã học phần, lớp học phần, kỳ học.
- Lần đăng ký và lần thi hoặc nhãn tương đương dễ hiểu, tránh nhầm với lần học trước.
- Loại điểm, giá trị, thang điểm, trạng thái và bản hiện hành.
- Thời điểm công bố có múi giờ rõ ràng.
- Mốc mở và hạn phúc khảo đang có hiệu lực, không chỉ thông báo “còn 2 ngày”.
- Phạm vi được yêu cầu phúc khảo và điều kiện nộp.
- Trạng thái đơn đã nộp, mã biên nhận và thời điểm tiếp nhận nếu có.
- Thông báo sửa, thu hồi hoặc gia hạn liên quan trực tiếp tới kết quả.

Ví dụ nội dung hiển thị cho SV042 ở bản đầu:

```text
CSDL201 – Cơ sở dữ liệu
Lớp: CSDL201-26A | Kỳ: HK1-2026-2027
Lần đăng ký: DK-SV042-01 | Lần thi: L1
Kết quả: Điểm thi kết thúc, 6,0/10
Công bố: 02/11/2026 09:00:00 (UTC+07:00)
Nhận yêu cầu phúc khảo từ 02/11/2026 09:00:00
đến trước 09/11/2026 09:00:00 (UTC+07:00).
Căn cứ: AM-PK-2026.2
```

Email nhắc điểm nên hạn chế dữ liệu cá nhân không cần thiết và hướng sinh viên tới kênh chính thức đã xác thực. Không đưa điểm của cả lớp hoặc liên kết bảng điểm công khai vào thông báo cá nhân. Nhật ký truy cập và hồ sơ phúc khảo cũng cần phân quyền vì chứa dữ liệu học tập của người học.

## 11. Bộ tình huống nghiệm thu nghiệp vụ

| Tình huống | Kết quả mong đợi |
|---|---|
| Điểm mới được lưu, chưa duyệt | Không cho công bố chính thức hoặc mở hạn phúc khảo |
| Đã duyệt bản v1 nhưng điểm bị sửa trước lúc phát hành | Không phát hành giá trị mới dựa trên phê duyệt của v1 |
| Lên lịch 09:00 nhưng công bố có hiệu lực lúc 09:07 | Mốc mở là 09:07 theo chính sách minh họa |
| Đợt 200 người chỉ có 198 bản thành công, cơ sở cho phép công bố từng người | Chỉ 198 bản có hiệu lực; hai bản còn lại chưa có mốc mở |
| Cơ sở yêu cầu toàn đợt có hiệu lực cùng lúc nhưng còn lỗi | Chưa cho toàn đợt có hiệu lực; không báo hoàn tất |
| Cổng có hiệu lực nhưng email lỗi | Không đổi mốc mở; ghi nhận lỗi thông báo để xử lý riêng |
| Email đã gửi nhưng sinh viên chưa có quyền xem do lỗi cấp quyền | Không dùng thời điểm email làm mốc mở thay thế |
| Sinh viên mở xem sau ba ngày | Không tự tính lại hạn theo ngày xem |
| Nộp đúng tại mốc mở | Có thể tiếp nhận nếu thỏa các điều kiện còn lại |
| Bấm gửi trước hạn nhưng máy chủ chỉ ghi nhận đúng tại hạn | Theo quy tắc minh họa, không phải đơn đúng hạn; xử lý ngoại lệ nếu có căn cứ, không sửa giả thời điểm |
| Đơn đã được ghi nhận trước hạn nhưng phản hồi hiển thị sau hạn | Vẫn đúng hạn, dùng thời điểm biên nhận; gửi lại thao tác không tạo đơn trùng |
| Gửi lại thông báo hai lần | Không đổi phiên bản điểm, bản công bố hoặc hạn |
| Sinh viên học lại hỏi điểm lần đăng ký trước | Hiển thị và xác định hạn riêng từng lần đăng ký |
| Đơn phúc khảo đang xử lý khi hết hạn nhận đơn | Giữ hồ sơ đang xử lý, không tự hủy |
| Bản điểm được sửa theo kết luận phúc khảo | Công bố kết quả xử lý và bản điểm thay thế; không tự mở vòng phúc khảo mới ngoài quy định |
| Quyết định gia hạn chỉ áp cho một người | Chỉ hạn của người đó thay đổi, có lịch sử quyết định |
| Sinh viên thay mã bản công bố trong yêu cầu truy cập | Không cho xem hoặc nộp đơn thay người khác |

Khi nghiệm thu, phải dùng cả sinh viên thuộc chính sách hiện hành và sinh viên khóa cũ cùng học một lớp. Một kiểm thử chỉ dùng một lớp, một kỳ và một lần thi sẽ bỏ sót lỗi gắn nhầm điểm hoặc thời hạn giữa các đối tượng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng mã `CSDL201` để ghi chung điểm và hạn của mọi lần học | Bỏ mất lần đăng ký, lần thi và phiên bản; sinh viên học lại thấy điểm hoặc hạn của lần cũ | Sai: một hàng theo mã học phần → Đúng: truy về sinh viên, lần đăng ký, loại kết quả, lần thi nếu có và bản công bố; hiển thị lớp/kỳ tương ứng |
| Bắt đầu đếm từ giờ duyệt, giờ dự kiến hoặc giờ gửi email | Nhầm sự kiện nội bộ với hiệu lực; quyền phúc khảo bị rút ngắn khi phát hành trễ | Chọn sự kiện theo phiên bản chính sách; với An Minh, lưu giờ nội dung và quyền xem thực sự có hiệu lực rồi tính hạn |
| Đợt có 198/200 bản thành công nhưng ghi tất cả đã công bố | Gộp trạng thái đợt thay cho trạng thái từng bản; hai người chưa truy cập được vẫn bị tính hạn | Ghi kết quả từng người nếu chính sách cho phép; nếu yêu cầu nguyên đợt thì chặn hiệu lực cả đợt khi còn lỗi |
| Dùng điều kiện tiếp nhận nhỏ hơn hoặc bằng hạn cuối | Không đặc tả đầu mút; đơn lúc 09:00:00 bị nhận trái quy tắc khoảng nửa kín | Dùng `mở ≤ tiếp_nhận < hạn_hiệu_lực` trong ví dụ; thử tại mốc mở, sát hạn và đúng hạn, lấy thời điểm biên nhận phía máy chủ |
| Gửi lại email hoặc thao tác lại công bố làm mở thêm 7 ngày | Đồng nhất nhắc thông báo với phát hành mới; tạo nhiều hạn cho cùng quyền | Giữ mã bản công bố và khoảng gốc, chỉ thêm lần gửi; yêu cầu lặp đã thành công phải trở về cùng kết quả nghiệp vụ |
| Sửa điểm, hạn hoặc thu hồi bằng cách xóa đè bản cũ | Thiếu lịch sử phiên bản và quyết định; không giải thích được đơn đã nộp hoặc điểm sinh viên từng thấy | Tạo bản thay thế có phê duyệt, lý do và liên kết; gia hạn lưu cả hạn gốc lẫn hạn hiệu lực; đơn đã nhận không tự bị hủy |
| Gán `AM-PK-2026.2` cho cả lớp có sinh viên khóa cũ học lại | Chọn chính sách theo lớp/năm hiện tại; có thể áp sai điều khoản chuyển tiếp | Xác định chương trình theo khóa và chính sách cho từng lần đăng ký; thiếu căn cứ thì giữ lại để xác minh, không đoán hoặc dùng quy định mới nhất |

## Bài thực hành

Các bài độc lập, không cộng dồn sửa điểm, gửi lại hoặc gia hạn giữa các bài. Mỗi bài dùng cơ sở An Minh; trừ bài 5 đang thiếu căn cứ riêng, SV050 thuộc `CNTT-K2026-v1`, đăng ký `DK-SV050-01`, thi L1 học phần `CSDL201`, áp dụng `AM-PK-2026.2`. Tất cả thời điểm dưới đây thuộc năm 2026, múi giờ UTC+07:00.

1. **Xác định sự kiện:** Điểm được duyệt 02/11 lúc 08:40, dự kiến công bố 09:00; bản điểm và quyền xem chỉ có hiệu lực lúc 09:12. Email gửi 09:15, sinh viên mở xem 20:00. Không sửa điểm, không gia hạn. Lập bảng mốc mở, hạn gốc, điều kiện đúng hạn và giải thích vì sao loại từng mốc còn lại.
2. **Gửi lại thông báo:** Bản công bố của SV050 có hiệu lực 02/11 lúc 09:12, hạn 09/11 lúc 09:12. Email được gửi lại 05/11; giá trị, người nhận, phiên bản kết quả và quyền trên cổng không đổi. Nêu dữ liệu được thay đổi, dữ liệu phải giữ nguyên và một tiêu chí nghiệm thu để phát hiện việc mở sai hạn.
3. **Hai đầu mút thời gian:** Công bố có hiệu lực 02/11 lúc 09:12; hạn 09/11 lúc 09:12. Các yêu cầu A, B, C là ba ca kiểm tra độc lập, đúng đối tượng và đủ nội dung: A được máy chủ ghi nhận 09/11 lúc 09:11:59; B ghi nhận 09/11 lúc 09:12:00; C ghi nhận 02/11 lúc 09:12:00. Không gia hạn. Lập bảng đúng hạn/ngoài hạn và bằng chứng thời gian phải giữ cho từng ca.
4. **Sửa sai giá trị trước khi có đơn:** Bản v1 của SV050 có hiệu lực 02/11 lúc 09:12, hạn 09/11 lúc 09:12. Sinh viên chưa có đơn; bản v2 sửa sai giá trị đã được duyệt và có hiệu lực 04/11 lúc 15:30. Xác định hạn v2; lập danh sách dữ liệu lịch sử, liên kết thay thế và thông tin sinh viên phải thấy. Nêu xử lý nếu phát hiện đã có đơn trước lúc phát hành v2 thay vì điều kiện chưa có đơn.
5. **Thiết kế chốt kiểm soát học lại:** Lớp có SV051 khóa 2024, đăng ký học lại `DK-SV051-02`, thi L1, kết quả nội bộ đã duyệt. Chỉ biết lớp đang áp dụng cấu hình `AM-PK-2026.2` cho khóa 2026; chưa có phiên bản chương trình, quy định khóa 2024 và điều khoản chuyển tiếp. Lập ma trận căn cứ đã có/còn thiếu, quyết định có được tự tính hạn không và ít nhất hai tiêu chí nghiệm thu khi bổ sung đủ căn cứ. Không tự đặt thời hạn cho SV051.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Mở **02/11/2026 09:12:00**, hạn gốc **09/11/2026 09:12:00**, UTC+07:00; điều kiện `mở ≤ tiếp_nhận < hạn`. Giờ duyệt chỉ xác nhận phiên bản, giờ dự kiến là kế hoạch, giờ email là thông báo và giờ xem là hành vi cá nhân. Chỉ 09:12 có đủ nội dung lẫn quyền xem có hiệu lực theo chính sách giả định.
2. Chỉ thêm lịch sử gửi lại ngày 05/11 và trạng thái chuyển phát; giữ mã bản công bố, phiên bản điểm, mốc 02/11 09:12 và hạn 09/11 09:12. Tiêu chí: Given cùng bản đã có hiệu lực, When gửi lại email hai lần, Then không tạo bản công bố hoặc khoảng phúc khảo mới. Lý do: lời nhắc không phải sự kiện phát hành kết quả mới.
3. A đúng hạn vì trước mốc cuối một giây; B ngoài hạn vì bằng mốc cuối; C đúng hạn vì bao gồm mốc mở. Mỗi ca giữ thời điểm máy chủ ghi nhận, mã biên nhận nếu được tiếp nhận, bản công bố và căn cứ chính sách; ca B giữ nhật ký từ chối cùng lý do. Không thay thời điểm này bằng giờ bấm nút hoặc giờ hiển thị phản hồi vì chúng không phải bằng chứng nộp theo đề.
4. Hạn v2 là **11/11/2026 15:30:00**, theo nhánh mở lại 7 × 24 giờ khi sửa sai giá trị trước khi có đơn. Giữ v1 với mốc mở 02/11 09:12 và hạn 09/11 09:12; thêm v2 với mốc 04/11 15:30, hạn mới, phê duyệt, người thực hiện, lý do và liên kết thay thế. Giao diện chỉ rõ bản hiện hành, giá trị mới, căn cứ thay đổi và hạn đang áp dụng, không xóa lịch sử v1. Nếu đã có đơn, chuyển người có thẩm quyền giải quyết liên kết hồ sơ theo quy định; không tự đóng đơn hoặc tự áp nhánh chưa có đơn vì điều kiện đã khác.
5. Đã có: sinh viên, khóa 2024, lần đăng ký học lại, lần thi, lớp và kết quả đã duyệt. Còn thiếu: phiên bản chương trình của khóa, phạm vi chính sách cho học lại, ngày hiệu lực, điều khoản chuyển tiếp, ngoại lệ nếu có và phê chuẩn căn cứ áp dụng. Chưa được tự tính hạn hoặc phát hành dựa trên cấu hình khóa 2026 vì lớp không quyết định chính sách từng người. Tiêu chí thứ nhất: khi thiếu căn cứ thì kết quả bị giữ lại, không sinh mốc mở giả. Tiêu chí thứ hai: khi đã xác minh đủ, bản công bố lưu đúng chương trình/chính sách SV051 và tính hạn từ sự kiện mà chính sách đó chọn, không sao chép hạn của SV050. Việc thời lượng có bằng bảy ngày hay không còn phải tra căn cứ, không suy đoán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao điểm đã duyệt vẫn có thể chưa đủ căn cứ để tuyên bố sinh viên đã được công bố điểm?
2. Phúc khảo một bài thi có tạo lần thi mới hoặc lần đăng ký học lại không? Cần liên kết hồ sơ tới đâu?
3. Vì sao quyền xem điểm có thể còn tồn tại sau khi đã hết hạn nộp phúc khảo?
4. Với công bố hàng loạt, điều gì quyết định được cho một phần kết quả có hiệu lực khi vẫn còn lỗi?
5. Kết quả công nhận tín chỉ có mặc nhiên tạo quyền phúc khảo bài thi nội bộ không?
6. Khi chính sách thay đổi sau ngày công bố, vì sao không tính lại mọi hồ sơ theo phiên bản mới nhất?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phê duyệt xác nhận phiên bản được phép phát hành, chưa chứng minh đúng người đã có quyền tiếp cận trên kênh chính thức. Cần bằng chứng hiệu lực và đúng căn cứ chính sách, nếu không có thể đếm hạn trong lúc sinh viên chưa được cung cấp kết quả.
2. Không. Phúc khảo là quy trình xem xét lại kết quả gắn với lần thi và lần đăng ký đã có; hồ sơ cần trỏ tới kết quả, phiên bản và bản công bố liên quan để không lẫn với lần học/lần thi khác.
3. Đây là hai quyền có mục đích và vòng đời khác nhau: xem để tra cứu kết quả; phúc khảo để yêu cầu xem xét trong khoảng quy định. Hết hạn nhận đơn không tự thu hồi điểm hoặc hủy đơn đang giải quyết.
4. Chính sách của cơ sở về tính toàn vẹn của đợt quyết định. Nếu cho phép từng kết quả, chỉ bản đủ điều kiện mới có mốc mở; nếu yêu cầu nguyên đợt, còn lỗi thì chưa cho toàn đợt có hiệu lực. Số người thành công không thay thế được căn cứ này.
5. Không. Kết quả công nhận tín chỉ có thể không gắn với bài thi nội bộ; phải dùng chương trình theo khóa và quy trình xem xét/công nhận tương ứng để xác định đúng quyền, nội dung và cơ quan giải quyết.
6. Quyền đã phát sinh cần tái hiện theo phạm vi, hiệu lực và điều khoản chuyển tiếp của chính sách. Chỉ dùng bản mới khi có căn cứ áp dụng phù hợp; thay tham chiếu thành “mới nhất” có thể sửa ngược quyền hoặc làm mất khả năng giải thích quyết định cũ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản công bố truy về đúng sinh viên, học phần, lớp, kỳ, lần đăng ký, loại điểm và lần thi nếu có; đã thử ít nhất một ca học lại.
- [ ] Phiên bản giá trị phát hành khớp phê duyệt; sửa sau duyệt không thể lén dùng phê duyệt của bản trước.
- [ ] Căn cứ lưu đủ cơ sở, chương trình theo khóa, phiên bản chính sách và ngoại lệ; thiếu căn cứ thì giữ lại để xác minh.
- [ ] Đã xác minh cả nội dung và quyền xem trên kênh chính thức trước khi ghi nhận hiệu lực, không thay bằng giờ gửi email.
- [ ] Đợt công bố một phần được xử lý đúng chính sách từng kết quả hoặc nguyên đợt; người thất bại không có mốc mở giả.
- [ ] Mốc mở, hạn gốc, hạn hiệu lực và múi giờ hiển thị tái tính được từ sự kiện cùng quy tắc đã lưu.
- [ ] Đã nghiệm thu tại mốc mở, sát mốc cuối, đúng mốc cuối và trường hợp phản hồi chậm sau khi đơn đã có biên nhận.
- [ ] Gửi lại thông báo và lặp yêu cầu công bố đã thành công không tạo bản trùng hoặc tự đổi hạn.
- [ ] Bản sửa, thu hồi và gia hạn giữ nguyên lịch sử, liên kết thay thế, lý do, thẩm quyền và đúng phạm vi người bị tác động.
- [ ] Đơn đã tiếp nhận không tự bị hủy khi hết hạn, thu hồi hoặc sửa điểm; nhánh đã có đơn được chuyển đúng thẩm quyền.
- [ ] Sinh viên chỉ xem/nộp cho kết quả được phép của mình; sửa mã bản công bố không vượt quyền và thông báo không lộ điểm cả lớp.
- [ ] Màn hình chỉ rõ bản hiện hành, lần học/lần thi, mốc công bố, quyền phúc khảo, hạn đang áp dụng và biên nhận liên quan.

## 13. Điểm chốt

Công bố điểm không phải là một cờ hiển thị đơn giản. Đó là sự kiện phát hành một phiên bản kết quả cho đúng người học, đúng lần đăng ký và lần thi, theo căn cứ học vụ của cơ sở đào tạo. Mốc mở và hạn phúc khảo phải có thể tái hiện từ sự kiện có hiệu lực, phiên bản chính sách và quyết định điều chỉnh. Gửi thông báo, xem điểm, công bố lại và giải quyết phúc khảo là các việc liên quan nhưng không được dùng thay thế lẫn nhau.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**, tra cứu tại [Cổng thông tin Bộ GDĐT](https://moet.gov.vn/).
   Dùng để tra cứu khung đánh giá kết quả học tập và trách nhiệm ban hành quy định cụ thể của cơ sở; khi áp dụng phải kiểm tra văn bản sửa đổi, hiệu lực và quy chế trường, không suy ra thời hạn bảy ngày từ ví dụ.
2. **Standards and Guidelines for Quality Assurance in the European Higher Education Area (ESG), bản 2015, mục 1.3 về học tập, giảng dạy và đánh giá lấy người học làm trung tâm**, do [ENQA](https://www.enqa.eu/) công bố.
   Dùng để đối chiếu yêu cầu minh bạch tiêu chí, quy trình đánh giá và cơ chế khiếu nại; đây là nguồn tham chiếu chất lượng, không thay thế chính sách phúc khảo của một cơ sở tại Việt Nam.
3. **1EdTech — OneRoster, phần Gradebook**, tra cứu tại [1EdTech Consortium](https://www.1edtech.org/).
   Dùng để đối chiếu định danh người học, lớp, hạng mục đánh giá và kết quả khi trao đổi dữ liệu điểm; chuẩn trao đổi dữ liệu không tự xác lập hiệu lực công bố hoặc hạn phúc khảo học vụ.
