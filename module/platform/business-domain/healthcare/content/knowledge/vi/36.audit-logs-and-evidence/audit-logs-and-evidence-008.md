# Phát hiện truy cập ngoài phạm vi phụ trách để bộ phận có trách nhiệm rà soát

> **Trọng tâm:** Đối chiếu các ảnh chụp sự kiện và phân công đã được cung cấp sẵn trong một bài tập để nhận ra điểm cần rà soát. **Nguyên tắc cốt lõi:** Một cờ rà soát không phải bằng chứng kết tội, không xác nhận hành vi sai và cũng không phải giấy phép truy cập. Bài học không yêu cầu mở hồ sơ, thực hiện truy cập, thu thập nhật ký hay tìm thêm dữ liệu ngoài gói đề giả lập.

## Mục tiêu học tập

- Phân biệt sự kiện được ghi nhận, phạm vi phụ trách trong ảnh chụp và kết luận của người rà soát.
- Đối chiếu đúng đối tượng, phiên bản và mốc bài tập mà không dùng phân công mới để giải thích ngược sự kiện cũ.
- Tách ba kết quả sơ bộ: chưa thấy lệch theo gói, có điểm lệch cần rà soát, chưa đủ đối chứng.
- Soạn một phiếu ngắn có căn cứ, điều chưa biết và câu hỏi dành cho vai trò rà soát trong tình huống giả lập.
- Giữ ranh giới giữa trách nhiệm vận hành, phần viện phí từng bên chịu và việc đánh giá một sự kiện truy cập.

## 1. Bài toán nghiệp vụ và giới hạn của bài học

Trong vận hành cơ sở y tế, một người có thể tham gia tiếp nhận, điều phối lượt khám, xử lý chỉ định, trả kết quả hoặc đối chiếu viện phí. Việc họ có liên quan đến một khâu không tự chứng minh rằng mọi đối tượng gắn với người bệnh đều thuộc phạm vi phụ trách của họ.

Bài học đặt người học vào vai người chuẩn bị **phiếu nhận xét để bộ phận có trách nhiệm rà soát**, không phải người điều tra hay người quyết định quyền truy cập. Đầu vào duy nhất là một gói dữ kiện học tập đã được tối giản. Các mã trong gói là ký hiệu vô nghĩa bên ngoài bài tập, không trỏ tới tài khoản, hồ sơ hoặc hệ thống thật.

Đây là bài phân tích nghiệp vụ thuộc BUSINESS_DOMAIN_HEALTHCARE. Không trình bày kiến thức BA nhập môn, cách thiết lập hệ thống giám sát, phương thức truy cập, thông tin đăng nhập, ngưỡng của luật phát hiện, cách né giám sát hay cách tái hiện một hành vi. Không có dữ liệu người bệnh thật, chính sách thật, nội dung lâm sàng hoặc tư vấn chẩn đoán, điều trị, pháp lý hay tài chính.

## 2. Ba lớp thông tin không được nhập làm một

### 2.1. Sự kiện trong gói đề

Một dòng sự kiện chỉ phản ánh những gì gói đề đã ghi nhận, chẳng hạn mã chủ thể giả lập, mốc bài tập, mã đối tượng và một nhãn sự kiện. Nó không tự kể đầy đủ mục đích, hoàn cảnh hoặc quyết định của bộ phận có trách nhiệm.

Nhãn `ĐÃ_GHI_NHẬN` trong bài được dùng như một ký hiệu mờ. Không suy diễn nhãn đó thành cách thao tác, mức độ dữ liệu đã xem, khả năng sửa dữ liệu hay tác động lên hệ thống. Nếu đề không cung cấp những chi tiết ấy, phiếu nhận xét cũng không tự bổ sung.

### 2.2. Ảnh chụp phạm vi phụ trách

Ảnh chụp phân công cho biết những đối tượng được nêu trong phạm vi học tập tại một mốc cụ thể. Đây **không phải ma trận cấp quyền** hoặc chính sách triển khai cho cơ sở y tế thật.

Cần đọc đồng thời:

- Mã chủ thể giả lập nào được nhắc đến.
- Mốc bài tập nào ảnh chụp mô tả.
- Mã đối tượng và phiên bản nào xuất hiện.
- Phần nào đề xác nhận đầy đủ, phần nào còn thiếu hoặc chưa thống nhất.

Một danh sách không đầy đủ không thể dùng để khẳng định rằng mọi thứ không nằm trong danh sách đều là sai phạm. Trong bài tập dưới đây, đề chỉ cho phép nhận xét có điểm lệch đối với các ảnh chụp được ghi rõ là đầy đủ cho phép đối chiếu đó.

### 2.3. Nhận xét sơ bộ và kết luận rà soát

Nhận xét sơ bộ là một phát biểu có giới hạn: “Sự kiện này chưa khớp với ảnh chụp phân công đã giao ở mốc tương ứng”. Kết luận rà soát là đầu ra riêng của vai trò được xác định trong tình huống, sau khi họ xem xét phần ngữ cảnh thuộc trách nhiệm của mình.

Không đổi câu “cần rà soát” thành “đã vi phạm”. Ngược lại, “chưa thấy lệch theo gói” cũng không có nghĩa là “đã được cấp quyền” hay “mọi hoạt động đều phù hợp”. Gói đề chỉ cho phép nhận xét về những dữ kiện thực sự có mặt trong gói.

## 3. Giữ đúng ranh giới đối tượng nghiệp vụ

Các đối tượng có thể liên kết nhưng không đồng nhất:

| Đối tượng | Ý nghĩa trong bài tập | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Định danh và liên kết hồ sơ giả lập | Phụ trách một lịch hẹn không tự mở rộng thành phụ trách toàn bộ hồ sơ |
| Lịch hẹn | Nhu cầu bố trí một lần hẹn | Có lịch hẹn không đồng nghĩa đã có lượt khám |
| Lượt khám | Một lần tiếp nhận, xử lý nghiệp vụ riêng | Phụ trách lượt khám này không tự bao gồm lượt khám khác |
| Chỉ định dịch vụ | Yêu cầu dịch vụ gắn với một luồng nghiệp vụ | Xử lý chỉ định không tự chứng minh phạm vi đối với mọi kết quả |
| Kết quả | Đối tượng kết quả có thể có nhiều phiên bản | Phiên bản thay thế không được dùng để xóa dấu vết của phiên bản trước |
| Chứng từ viện phí | Đối tượng ghi nhận trách nhiệm thanh toán, thu, hoàn hoặc đối chiếu | Bên chịu một khoản tiền không mặc nhiên có quyền với hồ sơ người bệnh |

Một trường hợp liên quan tới nhiều bộ phận có thể cần nhiều phiếu hoặc nhiều phần nhận xét. Không gộp mọi sự kiện của cùng một hồ sơ vào một cáo buộc chung.

**Bốn bối cảnh dễ gây nhầm:**

1. **Đặt trùng lịch:** Hai lịch hẹn giả lập có cùng liên kết hồ sơ vẫn là hai đối tượng. Dấu hiệu trùng lịch thuộc bài toán điều phối; bản thân nó chưa chứng minh có truy cập ngoài phạm vi.
2. **Gộp hồ sơ trùng:** Thông tin đề ghi rằng việc gộp đã có phê duyệt thủ công và lưu vết chỉ mô tả một sự kiện nghiệp vụ. Nó không làm cho mọi chủ thể từng liên quan có phạm vi với toàn bộ lịch sử của cả hai hồ sơ.
3. **Hủy dịch vụ đã thu tiền:** Trách nhiệm xác định khoản thu, phần từng bên chịu và khoản hoàn phải giữ riêng với nhận xét về truy cập. Không dùng việc “đang xử lý hoàn tiền” làm lời giải thích đủ cho mọi đối tượng liên kết.
4. **Điều chỉnh kết quả:** Phải giữ riêng mã kết quả và phiên bản. Khi gói đề chưa giải thích quan hệ giữa phạm vi phụ trách với phiên bản cũ, kết quả phù hợp là chưa đủ đối chứng, không phải tự chọn phiên bản thuận tiện để kết luận.

Các bối cảnh trên chỉ dùng để xác định câu hỏi nghiệp vụ. Không yêu cầu người học thực hiện đặt lịch, gộp hồ sơ, hủy dịch vụ, hoàn tiền hoặc điều chỉnh kết quả.

## 4. Gói tình huống giả lập được cung cấp sẵn

### 4.1. Quy ước của gói `GT-RS-08`

Người ra đề đã chuẩn bị toàn bộ bảng bên dưới. Người học chỉ đọc các bảng này và viết nhận xét trên giấy hoặc trong bài nộp. Không có bước đăng nhập, tra cứu, xuất dữ liệu, xem nội dung hồ sơ hoặc liên hệ người thật.

- `M0`, `M1`, `M2` là **mốc bài tập**, theo thứ tự đó, không phải giờ thực tế và không thể quy đổi sang thời điểm vận hành.
- `NV-A`, `NV-B`, `NV-C`, `NV-D` là chủ thể giả lập, không phải danh tính hoặc thông tin tài khoản.
- Mọi mã hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ đều là ký hiệu mờ.
- Ảnh chụp giữ nguyên theo mốc của nó. Phân công ở `M2` không được áp ngược cho `M1`.
- Những nhận xét trong bài chỉ có hiệu lực trong gói `GT-RS-08`; không trở thành quy định áp dụng ngoài bài tập.

### 4.2. Các liên kết nghiệp vụ đã được mô tả

| Nhánh giả lập | Dữ kiện đề cung cấp | Giới hạn sử dụng |
|---|---|---|
| A | `HS-A` liên kết với hai lịch hẹn `LH-A` và `LH-A2`; đề đã gắn nhãn “cần kiểm tra đặt trùng”. `LK-A` là một lượt khám riêng | Không coi hai lịch hẹn hoặc lượt khám là cùng một đối tượng |
| B | `CD-B` gắn với `LK-B`; `KQ-B-v1` và `KQ-B-v2` thuộc một chuỗi điều chỉnh kết quả | Không có nội dung kết quả; gói chưa xác định phạm vi của `NV-B` đối với phiên bản cũ |
| C | `HS-C1` và `HS-C2` có biên bản gộp giả lập đã được phê duyệt thủ công; `LK-C` vẫn có mã riêng trong chuỗi lưu vết | Không dùng quan hệ gộp để suy ra phạm vi của `NV-C` |
| T | `HD-A` liên quan một dịch vụ giả lập đã thu rồi hủy; phần người bệnh chịu được ký hiệu `PT-NB`, phần bên bảo hiểm giả lập chịu là `PT-BH` | Đề không có số tiền, mức hưởng hoặc chính sách. Hai phần trách nhiệm không bị nhập thành một khoản và không xác lập quyền truy cập hồ sơ |

Ở nhánh T, `NV-D` được mô tả là người phụ trách đối chiếu **chứng từ `HD-A`** trong ca học tập. Bên bảo hiểm giả lập không phải người nhận hồ sơ của bài tập. Không có thao tác gửi thông tin hoặc xử lý thanh toán nào được thực hiện.

### 4.3. Ảnh chụp phân công đã giao

| Mã ảnh chụp | Chủ thể | Mốc | Đối tượng được nêu trong phân công | Tình trạng đối chứng |
|---|---|---|---|---|
| `PC-A0` | `NV-A` | `M0` | `LH-A`, `LK-A` | Đề xác nhận đầy đủ cho phép đối chiếu các mã này |
| `PC-A1` | `NV-A` | `M1` | `LH-A`, `LK-A` | Đề xác nhận đầy đủ; không có `CD-B` trong phạm vi mô tả |
| `PC-A2` | `NV-A` | `M2` | `CD-B` | Phân công mới chỉ được mô tả ở `M2` |
| `PC-B1` | `NV-B` | `M1` | `KQ-B-v2` | Chưa rõ quan hệ phân công với `KQ-B-v1`; không đủ để kết luận về bản cũ |
| `PC-C1` | `NV-C` | `M1` | Không được cung cấp | Thiếu ảnh chụp phân công ở mốc cần đối chiếu |
| `PC-D1` | `NV-D` | `M1` | `HD-A` | Đề xác nhận đầy đủ; không có `HS-A` trong phạm vi mô tả |

Bảng này chỉ mô tả trách nhiệm trong đề. Ngay cả khi một mã đối tượng xuất hiện ở đây, người học cũng không được diễn giải thành quyền thao tác thực tế đối với đối tượng đó.

### 4.4. Ảnh chụp sự kiện đã giao

| Mã sự kiện | Chủ thể | Mốc | Đối tượng được nêu | Nhãn mờ |
|---|---|---|---|---|
| `SK-01` | `NV-A` | `M0` | `LH-A` | `ĐÃ_GHI_NHẬN` |
| `SK-02` | `NV-A` | `M1` | `CD-B` | `ĐÃ_GHI_NHẬN` |
| `SK-03` | `NV-A` | `M2` | `CD-B` | `ĐÃ_GHI_NHẬN` |
| `SK-04` | `NV-B` | `M1` | `KQ-B-v1` | `ĐÃ_GHI_NHẬN` |
| `SK-05` | `NV-C` | `M1` | `LK-C` | `ĐÃ_GHI_NHẬN` |
| `SK-06` | `NV-D` | `M1` | `HS-A` | `ĐÃ_GHI_NHẬN` |

Không có địa chỉ hệ thống, đường dẫn dữ liệu, phương thức truy cập, thông tin xác thực hoặc nội dung riêng tư nào ẩn sau các mã. Không được thử dựng hoặc tái hiện các sự kiện này.

## 5. Cách lập nhận xét từ đúng gói đã giao

### 5.1. Đọc sự kiện như một phát biểu có giới hạn

Với mỗi sự kiện, chép đúng mã sự kiện, chủ thể, mốc và đối tượng vào phiếu bài tập. Không thêm “đã đọc toàn bộ hồ sơ”, “cố ý” hoặc “đã tiết lộ thông tin” vì gói không cung cấp các dữ kiện ấy.

### 5.2. Gắn đúng ảnh chụp phân công

Dùng ảnh chụp của đúng chủ thể và đúng mốc. Nếu thiếu hoặc mâu thuẫn về phiên bản, giữ nguyên khoảng trống đó trong nhận xét. Việc thiếu đối chứng là thông tin quan trọng, không phải lỗi để người học tự bù bằng suy đoán.

Nếu một liên kết nghiệp vụ được thay đổi ở mốc sau, vẫn giữ sự phân biệt giữa hai mốc. Không sửa ảnh chụp cũ và không dùng trạng thái mới nhất để làm cho mọi sự kiện lịch sử có vẻ phù hợp.

### 5.3. Chọn cách diễn đạt sơ bộ

| Cách diễn đạt | Dùng trong bài khi | Không có nghĩa là |
|---|---|---|
| Chưa thấy lệch theo gói | Đối tượng được nêu khớp với ảnh chụp phân công tương ứng mà đề cho phép đối chiếu | Đã xác minh toàn bộ quyền hoặc tính phù hợp của sự kiện |
| Có điểm lệch cần rà soát | Gói xác nhận ảnh chụp đầy đủ cho phép so sánh, nhưng đối tượng sự kiện không khớp phạm vi mô tả | Chủ thể có lỗi, có ý đồ hoặc đã gây thiệt hại |
| Chưa đủ đối chứng | Thiếu ảnh chụp, mâu thuẫn phiên bản hoặc đề để ngỏ quan hệ cần thiết | Không có vấn đề hoặc đã xác nhận sai phạm |

Đây là các nhãn nhận xét của bài tập, không phải cấu hình, quy tắc tự động hoặc ngưỡng giám sát cho hệ thống thật.

### 5.4. Chuẩn bị câu hỏi cho vai trò rà soát

Câu hỏi cần chỉ đúng điều còn thiếu, chẳng hạn: “Gói bài tập chưa mô tả quan hệ giữa phân công `PC-B1` và phiên bản `KQ-B-v1`; đề nghị vai trò rà soát ghi nhận khoảng trống này”. Không yêu cầu người học tìm hồ sơ hoặc nhật ký khác. Nếu hoạt động lớp học cần thêm dữ kiện, người ra đề chịu trách nhiệm cung cấp một bản bổ sung giả lập đã tối giản.

Không biến cờ rà soát thành đề nghị tự động chặn tài khoản, mở rộng quyền, sửa phân công, gộp hồ sơ, sửa kết quả hoặc hoàn tiền. Những quyết định đó không nằm trong phạm vi bài học.

```mermaid
flowchart TD
    A["Gói ảnh chụp giả lập đã được giao"] --> B["Đối chiếu mã sự kiện với ảnh chụp đúng mốc"]
    B --> C["Giữ riêng phần khớp, điểm lệch và khoảng trống"]
    C --> D["Soạn phiếu nhận xét có giới hạn"]
    D --> E["Vai trò rà soát trong bài tập xem xét"]
    E --> F["Ghi nhận phản hồi giả lập hoặc để trạng thái chưa rõ"]
```

Sơ đồ thể hiện luồng công việc của bài tập. Nó không mô tả một hệ thống giám sát, cách truy cập hay cách triển khai kỹ thuật.

## 6. Sản phẩm mẫu: Phiếu rà soát từ gói GT-RS-08

**Đầu bài:** Người học nhận nguyên gói ở mục 4, gồm sáu sự kiện và các ảnh chụp phân công tương ứng. Sản phẩm cần nộp là bảng đối chiếu sáu dòng cùng phiếu chi tiết cho điểm lệch ở `SK-02`. Chỉ dùng các mã đã giao; chưa có phản hồi của vai trò rà soát trong gói này.

**Luồng đầu-cuối:** Đọc gói đã cấp → lập bảng có căn cứ đúng mốc → ghi phiếu `PRS-02` → ghi trạng thái chờ phản hồi trong bài nộp. Bảng dưới đây và phiếu tiếp theo là đầu ra hoàn chỉnh của người chuẩn bị phiếu, không phải kết luận điều tra.

### 6.1. Bảng đối chiếu mẫu và giải thích

| Sự kiện | Đối chứng dùng đúng mốc | Nhận xét sơ bộ | Vì sao |
|---|---|---|---|
| `SK-01` | `PC-A0` | Chưa thấy lệch theo gói | Cùng `NV-A`, `M0`, `LH-A`; chỉ nhận xét trong giới hạn ảnh chụp |
| `SK-02` | `PC-A1` | Có điểm lệch cần rà soát | `CD-B` không thuộc phạm vi được mô tả đầy đủ tại `M1` |
| `SK-03` | `PC-A2` | Chưa thấy lệch theo gói | `CD-B` xuất hiện trong phân công ở `M2`; kết quả này không thay thế nhận xét về `SK-02` |
| `SK-04` | `PC-B1` | Chưa đủ đối chứng | Sự kiện nêu bản `v1`, phân công nêu `v2`, quan hệ với bản cũ chưa được giải thích |
| `SK-05` | Chỗ trống `PC-C1` | Chưa đủ đối chứng | Không có phân công tại `M1`; biên bản gộp hồ sơ không bù được khoảng trống này |
| `SK-06` | `PC-D1` | Có điểm lệch cần rà soát | Phân công nêu `HD-A`, sự kiện nêu `HS-A`; trách nhiệm đối chiếu tiền không tự mở rộng sang hồ sơ |

Việc phân loại các dòng ở đây không tạo ra kết luận về con người hoặc quyền truy cập ngoài bài tập. Đặc biệt:

- `SK-02` và `SK-03` có cùng chủ thể, cùng đối tượng nhưng thuộc hai mốc khác nhau. Không gộp thành một sự kiện và không dùng `M2` để xóa điểm cần rà soát ở `M1`.
- `SK-04` phải giữ cả hai mã phiên bản trong phiếu. Không bỏ hậu tố phiên bản chỉ để chúng trông giống nhau.
- `SK-05` không được giải thích bằng quan hệ gộp giữa `HS-C1` và `HS-C2`. Gộp hồ sơ và phạm vi phụ trách là hai loại đối chứng khác nhau.
- `SK-06` không được biện minh chỉ bằng việc người bệnh hoặc bên bảo hiểm giả lập chịu tiền. Đối tượng chứng từ, hồ sơ và bên chịu tiền phải tiếp tục được tách riêng.

### 6.2. Phiếu nhận xét mẫu cho `SK-02`

| Mục | Nội dung mẫu |
|---|---|
| Mã phiếu giả lập | `PRS-02`, thuộc gói `GT-RS-08` |
| Sự kiện | `SK-02`: `NV-A`, `M1`, `CD-B`, nhãn `ĐÃ_GHI_NHẬN` |
| Đối chứng | `PC-A1`, ảnh chụp phân công đầy đủ cho phép đối chiếu ở `M1` |
| Điều quan sát được | `PC-A1` nêu `LH-A`, `LK-A`; không nêu `CD-B` |
| Nhận xét | Có điểm lệch cần bộ phận có trách nhiệm rà soát trong tình huống học tập |
| Ngữ cảnh không được áp ngược | `PC-A2` mô tả `CD-B` ở `M2`, không giải thích thay cho `M1` |
| Điều chưa biết | Gói không mô tả mục đích hoặc kết luận rà soát đối với sự kiện |
| Câu hỏi học tập | Vai trò rà soát giải thích điểm lệch này thế nào trong phạm vi dữ kiện giả lập được người ra đề cấp? |
| Giới hạn | Chưa kết luận có lỗi, chưa xác nhận quyền và không đề nghị thao tác trên hệ thống |

Phiếu không cần tên người thật, nội dung chỉ định, nội dung kết quả hay số tiền. Các mã trong gói đã đủ để người đọc đối chiếu bài tập. “Đủ cho phiếu” không có nghĩa là “đủ cho mọi quyết định vận hành ngoài đời”.

### 6.3. Điểm phân tích thiết kế và nhánh ngoại lệ

1. **Giữ đối chứng theo mốc:** Bảng gắn `SK-02` với `PC-A1`, còn `SK-03` với `PC-A2`. Nhờ vậy một phân công mới không làm thay đổi ý nghĩa của nhận xét cũ, dù chủ thể và đối tượng trùng nhau.
2. **Giữ nguyên khoảng trống phiên bản:** Dòng `SK-04` nêu rõ `v1` khác `v2` và dùng nhận xét chưa đủ đối chứng. Cách này tránh tự coi quan hệ cùng chuỗi điều chỉnh là sự giải thích về phạm vi phụ trách.
3. **Phiếu chỉ chứa căn cứ cần thiết:** `PRS-02` có mã sự kiện, ảnh chụp, quan sát, điều chưa biết và giới hạn. Không thêm nội dung chỉ định hoặc kết quả vì không cần chúng để nhận ra điểm chưa khớp trong bài.
4. **Tách trách nhiệm tài chính khỏi phạm vi hồ sơ:** Dòng `SK-06` giữ riêng `HD-A` và `HS-A`; `PT-NB` và `PT-BH` không được dùng để xác nhận quyền. Nhờ vậy đầu ra không biến thành quyết định hoàn tiền hoặc chia sẻ hồ sơ.

**Nhánh ngoại lệ:** Với `SK-05`, đề không cấp ảnh chụp phân công ở mốc cần so sánh. Phiếu dừng ở “chưa đủ đối chứng”, nêu chỗ trống `PC-C1` và không dùng biên bản gộp để lấp chỗ trống. Nếu chưa có bản bổ sung giả lập do người ra đề giao, bài nộp giữ nguyên tình trạng này; không tìm thêm dữ liệu hay cố chọn một trong hai nhận xét còn lại.

### 6.4. Điều kiện nghiệm thu sản phẩm mẫu

Đây là điều kiện kiểm tra **bài nộp trên giấy**, không phải luật phát hiện, ngưỡng giám sát hay hướng dẫn triển khai hệ thống.

| Mã | Với dữ kiện đã có | Khi đọc bài nộp | Điều kiện đạt |
|---|---|---|---|
| NT-1 | Gói có sáu sự kiện `SK-01` đến `SK-06` | Kiểm bảng đối chiếu | Có đúng sáu dòng, giữ từng mã, mốc và đối chứng; không bỏ dòng thiếu dữ kiện |
| NT-2 | `PC-A1` không nêu `CD-B`, `PC-A2` chỉ mô tả `M2` | Kiểm nhận xét `SK-02` và `SK-03` | Hai nhận xét tách riêng, không dùng `M2` giải thích thay `M1` |
| NT-3 | Gói để ngỏ phiên bản ở `SK-04` và thiếu phân công ở `SK-05` | Kiểm hai dòng ngoại lệ | Cả hai ghi chưa đủ đối chứng và chỉ rõ phần còn thiếu, không tự bù bằng liên kết nghiệp vụ |
| NT-4 | Đã có phiếu `PRS-02` | Kiểm nội dung và giới hạn phiếu | Có quan sát, câu hỏi còn mở; không kết tội, không xác nhận quyền và không đề nghị thao tác thật |
| NT-5 | Gói chưa cung cấp phản hồi rà soát | Kiểm phần kết thúc bài nộp | Ghi “chưa có phản hồi trong gói”; không bịa kết luận đã xử lý xong |

**Kết thúc mẫu:** Bài nộp gồm bảng sáu dòng và `PRS-02`; trạng thái của phần phản hồi là **chưa có phản hồi trong gói**. Người học hoàn thành sản phẩm chuẩn bị rà soát nhưng không tuyên bố đã giải quyết sự kiện. Các cách ghi nhận phản hồi giả lập khi được cấp thêm dữ kiện được trình bày ở mục 7.

## 7. Bàn giao giả lập và phản hồi

Trong mô hình bài tập, vai trò chuẩn bị phiếu và vai trò rà soát được tách riêng:

| Vai trò trong ca học tập | Đầu ra được mong đợi | Không tự làm |
|---|---|---|
| Người học chuẩn bị phiếu | Nhận xét có mã đối chứng, điều chưa biết và giới hạn | Điều tra, thu thập dữ liệu, thao tác hệ thống hoặc kết tội |
| Người rà soát do đề chỉ định | Phản hồi trên dữ kiện giả lập, nêu phần đã giải thích và phần còn thiếu | Dùng phản hồi như một giấy phép truy cập thật |
| Người ra đề | Cung cấp bản bổ sung giả lập nếu mục tiêu học tập cần thêm ngữ cảnh | Yêu cầu người học tìm hồ sơ người bệnh thật để hoàn thành bài |

Có thể ghi nhận phản hồi theo các cách sau, tùy dữ kiện người ra đề cung cấp:

- **Đã có giải thích trong gói bổ sung:** Dẫn mã bản bổ sung và ghi nhận cách giải thích, nhưng giữ nguyên nhận xét ban đầu cùng căn cứ của nó.
- **Cần rà soát tiếp trong tình huống:** Nêu rõ câu hỏi còn mở; không viết thành kết luận sai phạm.
- **Chưa thể kết luận:** Giữ trạng thái chưa rõ và chỉ ra dữ kiện thiếu. Không dùng việc chưa có phản hồi để suy ra có lỗi hoặc không có lỗi.

Không có bước liên hệ bộ phận thật. “Bàn giao” ở đây là sản phẩm mô phỏng trong lớp, không phải lệnh gửi phiếu, gửi hồ sơ hoặc thông báo về một người thật.

Một phản hồi không làm thay đổi mã sự kiện gốc hoặc ảnh chụp phân công cũ. Nếu người ra đề sửa dữ kiện, bài nộp cần phân biệt bản đề ban đầu và bản bổ sung để người đọc hiểu vì sao nhận xét thay đổi. Đây là yêu cầu minh bạch của bài tập, không phải hướng dẫn triển khai kho chứng cứ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao làm lệch bài toán | Cách sửa |
|---|---|---|
| “Có cờ nên người này đã vi phạm” | Biến dấu hiệu thành phán quyết | Viết điều không khớp, dẫn đúng ảnh chụp và giữ câu hỏi rà soát |
| “Có trong phân công nên được phép làm mọi việc” | Nhầm trách nhiệm mô tả với quyền thao tác | Chỉ ghi chưa thấy lệch trong phép đối chiếu đã được giao |
| Dùng `PC-A2` cho `SK-02` | Áp phân công mốc sau vào mốc trước | Giữ cặp `SK-02`–`PC-A1` và cặp `SK-03`–`PC-A2` riêng |
| Bỏ phiên bản của kết quả | Làm mất điểm chưa rõ của chuỗi điều chỉnh | Giữ nguyên `KQ-B-v1`, `KQ-B-v2` và trạng thái chưa đủ đối chứng |
| Lấy việc gộp hồ sơ làm bằng chứng phân công | Nhập hai quan hệ nghiệp vụ khác nhau | Đối chiếu phạm vi ở đúng mốc; thiếu thì ghi thiếu |
| Đồng nhất hai lịch hẹn vì cùng hồ sơ | Bỏ qua hai đối tượng và hai diễn biến điều phối | Giữ từng mã lịch hẹn riêng; không suy ra truy cập sai từ nhãn đặt trùng |
| “Phụ trách tiền nên được xem hồ sơ” | Gộp nghĩa vụ tài chính với phạm vi đối tượng | Giữ `HD-A`, `PT-NB`, `PT-BH`, `HS-A` là các khái niệm riêng |
| Tự tìm thêm nhật ký để điền chỗ thiếu | Vượt ra ngoài gói học tập và có thể chạm dữ liệu thật | Ghi rõ khoảng trống; chỉ dùng bản bổ sung giả lập do người ra đề giao |
| Chỉ viết “bất thường” | Người đọc không biết căn cứ và giới hạn | Chỉ rõ mã sự kiện, mốc, đối chứng và câu hỏi còn mở |

## Bài thực hành

Bốn gói dưới đây độc lập với nhau và với sản phẩm mẫu. Làm lần lượt từ đối chiếu cơ bản, nhận diện khoảng trống đến lập phiếu và thiết kế điều kiện nghiệm thu; không cộng dồn sự kiện giữa các gói.

### Bài thực hành 1 (A): Giữ đúng mốc và không suy diễn quyền

Người ra đề giao gói nhỏ `GT-A` độc lập với `GT-RS-08`:

- Ảnh chụp `PA-0`: tại `N0`, `NV-X` phụ trách đối tượng giả lập `LH-X`; đề xác nhận đầy đủ cho phép đối chiếu.
- Ảnh chụp `PA-1`: tại `N1`, `NV-X` phụ trách `CD-X`; chỉ mô tả `N1`.
- Sự kiện `EA-0`: `NV-X`, `N0`, `CD-X`, nhãn mờ `ĐÃ_GHI_NHẬN`.
- Sự kiện `EA-1`: `NV-X`, `N1`, `CD-X`, cùng nhãn mờ.

Viết nhận xét riêng cho hai sự kiện. Giải thích vì sao chúng không chứng minh có lỗi và cũng không xác nhận quyền. Không đề nghị thực hiện bất kỳ thao tác thật nào.

### Bài thực hành 2 (B): Khoảng trống phiên bản

Gói độc lập `GT-B` cho biết sự kiện `EB-1` nêu `KQ-Y-v1`. Ảnh chụp phân công cùng chủ thể, cùng mốc chỉ nêu `KQ-Y-v2`; đề ghi rõ chưa giải thích quan hệ phân công với phiên bản cũ. Có một ghi chú rằng hai phiên bản thuộc cùng chuỗi điều chỉnh, không có nội dung kết quả.

Chọn cách diễn đạt sơ bộ và viết một câu hỏi cho vai trò rà soát. Không bổ sung nội dung lâm sàng và không yêu cầu người học mở kết quả.

### Bài thực hành 3 (C): Trách nhiệm viện phí không thay thế phạm vi hồ sơ

Gói độc lập `GT-C` mô tả `NV-Z` phụ trách đối chiếu chứng từ giả lập `HD-Z` sau khi dịch vụ đã thu rồi hủy. `PT-NB-Z` và `PT-BH-Z` là hai phần trách nhiệm riêng, không có số tiền hoặc chính sách đi kèm. Ảnh chụp phân công ở `P0` được đề xác nhận đầy đủ và chỉ nêu `HD-Z`. Sự kiện `EC-1` của `NV-Z` ở `P0` lại nêu `HS-Z`.

Viết một phiếu ngắn gồm: sự kiện, đối chứng, điểm cần rà soát, điều chưa biết và giới hạn kết luận. Không tính tiền hoàn, suy ra quyền lợi bảo hiểm hoặc đề nghị gửi hồ sơ cho bên chịu tiền.

### Bài thực hành 4 (D): Thiếu phân công sau gộp hồ sơ

Gói độc lập `GT-D` có biên bản gộp giả lập `HS-U1` và `HS-U2`, ghi rõ đã phê duyệt thủ công và giữ dấu vết. Sự kiện `ED-1` nêu `NV-U`, mốc `Q0`, đối tượng `LK-U`. Gói không có ảnh chụp phân công của `NV-U` tại `Q0`.

Nhận xét nào có thể viết? Vì sao không thể dùng biên bản gộp để tự điền phân công còn thiếu? Lập phiếu năm mục gồm sự kiện, đối chứng còn thiếu, nhận xét, câu hỏi còn mở và giới hạn; sau đó viết hai điều kiện nghiệm thu bài nộp để bảo đảm chỗ trống không bị che đi hoặc biến thành yêu cầu tìm dữ liệu thật.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**1 (A):** `EA-0` có điểm lệch cần rà soát khi đối chiếu `PA-0`; không dùng `PA-1` áp ngược. `EA-1` chưa thấy lệch theo gói khi đối chiếu `PA-1`. Nhãn thứ nhất không kết tội; nhãn thứ hai không chứng minh quyền hoặc toàn bộ tính phù hợp của sự kiện.

**2 (B):** Chưa đủ đối chứng. Câu hỏi phù hợp: “Gói chưa giải thích phân công đối với `KQ-Y-v1`; vai trò rà soát ghi nhận khoảng trống phiên bản này thế nào?”. Không bỏ hậu tố phiên bản và không yêu cầu mở nội dung kết quả.

**3 (C):** Phiếu đủ năm mục có thể viết như sau:

| Mục | Đáp án gợi ý |
|---|---|
| Sự kiện | `EC-1`, `NV-Z`, `P0`, đối tượng `HS-Z` |
| Đối chứng | Ảnh chụp phân công ở `P0` được đề xác nhận đầy đủ và chỉ nêu `HD-Z` |
| Điểm cần rà soát | Có điểm lệch giữa đối tượng hồ sơ trong sự kiện và chứng từ trong phân công |
| Điều chưa biết | Gói chưa giải thích ngữ cảnh của sự kiện hoặc kết luận của vai trò rà soát |
| Giới hạn | Chưa kết luận có lỗi, chưa xác nhận quyền; không tính tiền hoàn hoặc đề nghị gửi hồ sơ |

Phần người bệnh chịu `PT-NB-Z` và phần bên bảo hiểm giả lập chịu `PT-BH-Z` vẫn tách riêng. Lý do là trách nhiệm viện phí không giải thích thay phạm vi đối tượng được mô tả trong ảnh chụp.

**4 (D):** Phiếu đủ năm mục có thể viết như sau:

| Mục | Đáp án gợi ý |
|---|---|
| Sự kiện | `ED-1`, `NV-U`, `Q0`, đối tượng `LK-U` |
| Đối chứng còn thiếu | Chưa được cấp ảnh chụp phân công của `NV-U` tại `Q0` |
| Nhận xét | Chưa đủ đối chứng |
| Câu hỏi còn mở | Gói chưa mô tả phân công của `NV-U` với `LK-U` tại `Q0`; vai trò rà soát ghi nhận khoảng trống này thế nào? |
| Giới hạn | Không dùng biên bản gộp để suy ra phân công, không kết tội hoặc xác nhận quyền và không tìm dữ liệu ngoài gói |

Biên bản gộp giải thích quan hệ giữa `HS-U1` và `HS-U2`, không giải thích trách nhiệm của `NV-U` đối với `LK-U` tại `Q0`. Hai điều kiện nghiệm thu phù hợp: (1) bài nộp giữ nguyên mã `ED-1` và nêu rõ ảnh chụp còn thiếu tại `Q0`, thay vì ghi đã đối chiếu đầy đủ; (2) câu hỏi chỉ ghi nhận khoảng trống trong gói, không giao nhiệm vụ thu thập nhật ký hoặc mở hồ sơ thật. Cả hai điều kiện giúp kiểm chất lượng bài nộp mà không tự mở rộng phạm vi công việc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao câu “chưa thấy lệch theo gói” không đồng nghĩa “được phép truy cập”?
2. Vì sao `SK-02` và `SK-03` phải giữ hai nhận xét riêng dù cùng mã chủ thể và đối tượng?
3. Khi thiếu ảnh chụp phân công, có thể dùng quan hệ cùng hồ sơ, gộp hồ sơ hoặc cùng bên chịu tiền để thay thế không?
4. Phiếu nhận xét cần ghi gì để người đọc nhận ra giới hạn của kết luận?
5. Người học làm gì khi gói đề chưa giải thích quan hệ phiên bản kết quả?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. Phép đối chiếu chỉ xét dữ kiện được cung cấp, không xác minh quyền thao tác hoặc mọi điều kiện vận hành khác.
2. Hai sự kiện nằm ở hai mốc có ảnh chụp phân công khác nhau; phân công sau không giải thích thay phân công trước.
3. Không. Đó là các quan hệ nghiệp vụ khác với phạm vi phụ trách của một chủ thể tại một mốc.
4. Ghi mã sự kiện, ảnh chụp đúng mốc, quan sát cụ thể, điều chưa biết, nhãn nhận xét có giới hạn và câu hỏi dành cho vai trò rà soát.
5. Giữ mã phiên bản, ghi chưa đủ đối chứng và chỉ sử dụng bản bổ sung giả lập nếu người ra đề cung cấp; không mở hoặc tìm kết quả thật.

</details>

## Checklist nghiệm thu

- [ ] Tôi chỉ sử dụng các ảnh chụp và mã mờ có sẵn trong gói đề.
- [ ] Tôi không thực hiện truy cập, tìm thêm nhật ký hoặc thu thập dữ liệu thật.
- [ ] Mỗi nhận xét có đúng chủ thể, đối tượng, phiên bản và mốc bài tập.
- [ ] Tôi không đồng nhất hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ.
- [ ] Tôi không dùng phân công mới để xóa hoặc giải thích thay sự kiện cũ.
- [ ] Tôi phân biệt điểm lệch với thiếu đối chứng; không biến cờ rà soát thành kết tội.
- [ ] Tôi không coi đối chiếu khớp là giấy phép truy cập.
- [ ] Tôi tách phần viện phí từng bên chịu khỏi nhận xét về phạm vi đối tượng.
- [ ] Phiếu không có danh tính, dữ liệu riêng tư, nội dung lâm sàng hoặc chính sách thật.
- [ ] Đầu ra là bài nộp giả lập, không phải thông báo, quyết định xử lý hoặc thao tác trên hệ thống thật.

## Tổng kết

**Điểm cần nhớ:** Chất lượng của một cờ rà soát nằm ở căn cứ và giới hạn của nó. Trong bài tập này, người học làm rõ điểm chưa khớp bằng đúng ảnh chụp được giao, giữ nguyên điều chưa biết và để vai trò có trách nhiệm rà soát đưa ra phản hồi trong phạm vi tình huống giả lập.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và ranh giới của nhật ký, đối chứng và quyền truy cập. Các mã, nhãn nhận xét và điều kiện nghiệm thu trong bài là quy ước học tập, không phải quy định trích nguyên từ các nguồn này. Chỉ đọc phần khái niệm liên quan; bài không yêu cầu triển khai kỹ thuật, truy cập hệ thống hoặc thu thập dữ liệu.

1. [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu mục đích bản ghi sự kiện phục vụ rà soát và phân biệt nhật ký sự kiện với ngữ cảnh hình thành dữ liệu.
2. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): Tra cứu ý nghĩa nguồn gốc, phiên bản và quan hệ với AuditEvent, hỗ trợ giữ riêng các phiên bản khi đối chứng còn thiếu.
3. [HL7 FHIR R4 — Security, General Considerations](https://hl7.org/fhir/R4/security.html): Tra cứu sự tách biệt giữa chức năng ghi nhật ký để rà soát và chức năng quyết định quyền truy cập; không dùng bản ghi sự kiện như giấy phép thao tác.
