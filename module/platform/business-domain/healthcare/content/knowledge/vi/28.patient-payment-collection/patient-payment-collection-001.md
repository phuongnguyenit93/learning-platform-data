# Phiếu thu, giao dịch thanh toán và phân bổ tiền vào khoản phải thu

> **Trọng tâm bài học:** Phân biệt tài liệu phiếu thu, sự kiện tiền được xác nhận trong mô hình và dòng phân bổ để trả lời đúng khoản phải thu nào đã được đáp ứng. **Nguyên tắc cốt lõi:** Mỗi thay đổi phải truy vết được đến nguồn tiền, khoản đích và bên chịu phí; in lại tài liệu, hủy dịch vụ hoặc điều chỉnh kết quả không tự tạo ra một thay đổi tiền.

## Mục tiêu học tập

- Phân biệt được phiếu thu, bằng chứng giả lập, sự kiện nhận tiền và phân bổ qua từng trạng thái của một ca thu.
- Thiết lập được quan hệ một nguồn tiền với nhiều khoản phải thu, có kiểm tra trách nhiệm người bệnh và bên bảo trợ.
- Tính được dư phải thu từng bên, tiền chưa phân bổ và tiền có thể đề xuất phân bổ mới từ các bất biến của bài.
- Kiểm chứng được chuỗi hủy dịch vụ đã thu tiền, đảo phân bổ, hoàn và đảo hoàn mô phỏng mà không cộng trùng số thu.
- Xác định được giới hạn truy cập, dấu vết và điều kiện nghiệm thu cho tình huống hồ sơ trùng, lịch hẹn trùng hoặc kết quả có phiên bản mới.

## 1. Phạm vi bài học

Trong vận hành cơ sở y tế, câu nói “người bệnh đã thanh toán” có thể che khuất ba câu hỏi khác nhau:

1. Đã có **sự kiện nhận tiền được xác nhận trong dữ liệu học tập** hay mới có một chứng từ được lập?
2. Số tiền đó đã được **phân bổ cho khoản phải thu nào, thuộc trách nhiệm của bên nào**?
3. Sau hủy dịch vụ, thay đổi trách nhiệm chi trả hoặc hoàn trả, số tiền còn được giữ và số phải thu còn lại là bao nhiêu?

Bài học tách **phiếu thu hành chính**, **bằng chứng giao dịch** và **ghi nhận phân bổ vào khoản phải thu** thành ba đối tượng có liên kết nhưng không thay thế nhau. Đây là kiến thức phân tích nghiệp vụ chuyên biệt cho luồng thu tiền y tế, không phải bài nhắc lại kỹ thuật BA cơ bản.

> **Giới hạn thực hành:** Toàn bộ mã, số tiền, bên chi trả và trạng thái dưới đây đều giả lập. “Xác nhận”, “hoàn trả” và “đảo” chỉ là trạng thái trong sổ theo dõi nghiệp vụ học tập, không thực hiện chuyển tiền. Không sử dụng thông tin thanh toán thật, không hướng dẫn kết nối hoặc vượt kiểm soát hệ thống, không diễn giải quy định pháp luật hay hạch toán thực tế. Không có nội dung chẩn đoán hoặc điều trị.

Sau bài học, người học cần giải thích được vì sao một phiếu thu không đủ để kết luận công nợ đã giảm; thiết kế quan hệ một giao dịch cho nhiều khoản phải thu; và đối chiếu được một ca hủy dịch vụ đã thu tiền, có hoàn trả rồi đảo hoàn trả mô phỏng.

## 2. Giữ đúng ranh giới của các đối tượng y tế

Trước khi phân tích tiền, phải biết khoản tiền đang liên quan đến đối tượng nghiệp vụ nào.

| Đối tượng | Vai trò trong luồng thu tiền | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Xác định chủ thể hành chính của các lượt phục vụ | Một lịch hẹn hoặc một lần nhận tiền |
| Lịch hẹn | Giữ chỗ cho một thời điểm hoặc nguồn lực | Khoản phải thu chắc chắn phát sinh |
| Lượt khám/lượt phục vụ | Gom các hoạt động trong một lần tiếp nhận | Một giao dịch thanh toán duy nhất |
| Chỉ định/yêu cầu dịch vụ | Chỉ ra dịch vụ dự kiến hoặc đã được thực hiện về mặt vận hành | Kết quả dịch vụ, phiếu thu hoặc bằng chứng nhận tiền |
| Kết quả | Lưu nội dung đầu ra và phiên bản kết quả, thuộc phạm vi truy cập riêng | Căn cứ tự động kết luận số tiền đã thu hoặc phải hoàn |
| Khoản phải thu | Số tiền một bên có trách nhiệm chi trả trong phạm vi giả định đã duyệt | Toàn bộ giá trị dịch vụ hoặc toàn bộ tiền đã nhận |

Một lượt phục vụ có thể có nhiều yêu cầu dịch vụ, nhiều khoản phải thu, nhiều lần thu và nhiều bên chịu phí. Một khoản thu có thể được phân bổ cho nhiều khoản phải thu nếu phạm vi được phép và trách nhiệm chi trả đều phù hợp.

**Ví dụ về sai ranh giới:** Người bệnh có hai lịch hẹn trùng cho cùng nhu cầu. Nếu gắn “đã trả tiền” trực tiếp vào từng lịch hẹn, người thao tác có thể đánh dấu cả hai lịch đã trả hoặc phát sinh hai khoản phải thu giống nhau. Mô hình đúng phải kiểm tra lịch nào được giữ, yêu cầu dịch vụ nào thực sự hợp lệ và khoản phải thu nào được phê duyệt; việc bỏ một lịch hẹn không tự động chứng minh giao dịch tiền đã bị hủy.

## 3. Ba lớp không thể thay thế nhau

### 3.1. Phiếu thu hành chính: tài liệu mô tả một nghiệp vụ thu

Trong mô hình bài học, phiếu thu là tài liệu hành chính có mã riêng, thể hiện người lập, thời điểm lập giả định, số tiền, người nộp theo vai trò và sự kiện nhận tiền được tham chiếu. Phiếu có thể cần trình bày phân bổ tại thời điểm phát hành nhưng thông tin trình bày đó không thay thế lịch sử phân bổ.

Các trạng thái minh họa:

- **Bản nháp:** Chưa phát hành; chưa được dùng để kết luận đã nhận tiền.
- **Đã phát hành:** Tài liệu đã được xác lập theo quy tắc giả lập, có tham chiếu đến sự kiện nhận tiền đã được xác nhận trong bộ dữ liệu.
- **Đã vô hiệu tài liệu:** Không dùng bản này như bản hiện hành; vẫn giữ mã và lý do.
- **Được thay thế:** Có quan hệ đến tài liệu mới; không xóa bản cũ.

Vô hiệu một tài liệu vì sai thông tin in không có nghĩa là tiền đã rời cơ sở. In lại một phiếu cũng không tạo ra lần thu mới. Bài học không coi phiếu thu là hóa đơn hoặc đưa ra kết luận về hiệu lực pháp lý của bất kỳ chứng từ thật nào.

### 3.2. Giao dịch thanh toán: sự kiện tiền và căn cứ xác nhận

Giao dịch trả lời “trong bộ dữ liệu này, sự kiện tiền nào đã được ghi nhận, với số tiền và trạng thái nào?”. Bằng chứng giao dịch là căn cứ để người có quyền xác nhận trạng thái sự kiện đó.

Để tránh nhầm với hoạt động thật, bài dùng **mã sự kiện thanh toán mờ** như `PE-Q7` và **mã bằng chứng giả lập** như `EV-N4`. Đây chỉ là nhãn truy vết, không phải mã xác thực, tài khoản, phương tiện thanh toán hay dữ liệu dùng để vận hành hệ thống thanh toán.

Các mốc nghiệp vụ minh họa là “đã tạo”, “đang chờ xác nhận”, “đã xác nhận mô phỏng”, “không thành công mô phỏng” và “cần làm rõ”. Chỉ trạng thái đã xác nhận trong bộ dữ liệu mới được tính vào tổng nhận tiền. Trạng thái chờ hoặc ảnh tài liệu do người nộp cung cấp không được tự coi là tiền đã nhận.

Nếu một sự kiện đã xác nhận sau đó cần đảo trong tình huống học tập, giữ nguyên sự kiện gốc và thêm sự kiện điều chỉnh có tham chiếu. Không sửa số tiền gốc để làm mất dấu lịch sử. Tên và chuyển trạng thái ở đây là quy ước của tình huống, không phải mô tả trạng thái của một nhà cung cấp thanh toán thật.

### 3.3. Phân bổ: tiền đã nhận được dùng để cấn trừ khoản nào

Phân bổ là quan hệ giữa **nguồn tiền đã xác nhận mô phỏng** và **khoản phải thu xác định**. Mỗi dòng phân bổ ghi số tiền và trách nhiệm chi trả được đáp ứng. Việc ghi một dòng phân bổ hợp lệ vào sổ theo dõi của bài học mới làm giảm dư phải thu tương ứng; phát hành phiếu thu đơn thuần không làm việc đó.

Một khoản nhận tiền có thể đã xác nhận nhưng chưa phân bổ. Ngược lại, có thể có đề xuất phân bổ nhưng chưa đủ căn cứ nhận tiền để chấp nhận. Hai trạng thái này phải xuất hiện rõ trong báo cáo, không bị gom thành “đã thanh toán”.

| Tình huống | Có tài liệu? | Có tiền được xác nhận trong mô hình? | Có phân bổ hiệu lực? | Kết luận nghiệp vụ |
|---|---|---|---|---|
| Lập phiếu nháp | Có bản nháp | Chưa chắc | Chưa | Chưa kết luận đã thu |
| Nhận tiền, chờ xác định khoản phải thu | Có thể chưa phát hành | Có | Chưa | Tiền chưa phân bổ, công nợ vẫn còn |
| Nhận tiền và phân bổ đủ | Có phiếu hiện hành | Có | Có | Các khoản được phân bổ mới được coi là đã được đáp ứng |
| In lại phiếu | Có thêm bản thể hiện cùng tài liệu | Không có khoản nhận mới | Không đổi | Không tăng tổng thu |
| Vô hiệu phiếu sai tên hiển thị | Tài liệu cũ không còn hiện hành | Không tự thay đổi | Không tự thay đổi | Xử lý tài liệu riêng với xử lý tiền |

## 4. Mô hình thông tin tối thiểu

Không cần đưa dữ liệu lâm sàng vào hồ sơ thu tiền để truy vết đúng. Các trường sau là dữ liệu khái niệm của tình huống, không phải thiết kế tích hợp.

| Đối tượng | Thông tin cần giữ | Quan hệ quan trọng |
|---|---|---|
| Khoản phải thu | Mã khoản, chủ thể hành chính, lượt phục vụ, yêu cầu dịch vụ, bên chịu phí, số tiền được duyệt, điều chỉnh | Một yêu cầu dịch vụ có thể tách nhiều bên chịu phí |
| Sự kiện nhận tiền | Mã sự kiện, số tiền, trạng thái mô phỏng, người nộp theo vai trò, chủ thể hưởng phân bổ, căn cứ xác nhận | Một sự kiện có nhiều dòng phân bổ |
| Phiếu thu hành chính | Mã tài liệu, sự kiện được tham chiếu, số tiền trình bày, phiên bản, trạng thái tài liệu, người lập | In lại không tạo mã sự kiện nhận tiền mới |
| Dòng phân bổ | Mã dòng, sự kiện nguồn, khoản phải thu đích, số tiền, trạng thái, người duyệt | Mỗi dòng chỉ có một khoản phải thu đích |
| Dòng đảo phân bổ | Mã dòng riêng, dòng gốc, số tiền được đảo, lý do, quyết định phê duyệt | Không xóa hoặc sửa âm thầm dòng gốc |
| Điều chỉnh khoản phải thu | Mã điều chỉnh, khoản gốc, số tăng/giảm, lý do và căn cứ được duyệt | Tách khỏi sự kiện tiền |
| Hoàn trả mô phỏng | Mã hoàn trả, nguồn tiền, số tiền, nghĩa vụ hoàn, trạng thái, căn cứ giả lập | Hoàn trả thành công mô phỏng mới làm giảm tiền còn giữ |
| Đảo hoàn trả mô phỏng | Mã đảo, hoàn trả gốc, số tiền đảo, lý do, người phê duyệt | Khôi phục nghĩa vụ hoàn nếu khoản hoàn trước bị đảo |
| Nhật ký kiểm soát | Ai, vai trò nào, thao tác gì, giá trị trước/sau, lý do, liên kết hồ sơ quyết định | Người đọc được truy vết mà không cần xem kết quả chuyên môn |

Người nộp tiền có thể khác người bệnh và khác bên có trách nhiệm cuối cùng. Ví dụ, người đại diện nộp tiền cho phần người bệnh chịu, nhưng không vì thế mà bên bảo trợ được coi là đã trả phần của họ. Cần giữ riêng ba câu hỏi: **ai nộp, tiền phục vụ chủ thể nào và đáp ứng nghĩa vụ của bên nào**.

### Quan hệ một-nhiều cần giữ rõ

- Một phiếu thu hiện hành trong ca đơn giản này tham chiếu một sự kiện nhận tiền đã xác nhận; các bản in lại cùng thuộc tài liệu đó.
- Một sự kiện nhận tiền có thể có nhiều dòng phân bổ và có thể còn dư chưa phân bổ.
- Một khoản phải thu có thể được đáp ứng bằng nhiều sự kiện nhận tiền qua các lần thu khác nhau.
- Một khoản giảm phải thu không tự sinh hoàn trả. Phải kiểm tra tiền đã phân bổ, khoản chưa phân bổ, quyền hưởng và quyết định hoàn.
- Một việc hoàn trả không tự giảm lần nữa giá trị khoản phải thu. Việc điều chỉnh phải thu và việc tiền ra là hai nhánh khác nhau.

## 5. Điều kiện chấp nhận một phân bổ

### 5.1. Điều kiện về nguồn tiền

Nguồn tiền phải có trạng thái xác nhận mô phỏng, không bị đình chỉ phân bổ và còn số tiền có thể dùng. Không dùng cùng một khoản tiền hai lần chỉ vì có hai chứng từ hoặc hai bản hiển thị.

Số tiền chưa phân bổ chưa chắc là số tiền được phép dùng cho khoản khác. Nếu đang dành để hoàn trả, đang tranh chấp hoặc chưa làm rõ chủ thể, phải thể hiện phần giữ riêng trong sổ theo dõi.

### 5.2. Điều kiện về khoản phải thu

Khoản phải thu phải tồn tại, thuộc phạm vi được phép thu và còn số dư dương. Cần nhận diện đúng người bệnh, lượt phục vụ, yêu cầu dịch vụ và bên chịu phí. Một dòng mang trách nhiệm người bệnh không được tự chuyển sang bên bảo trợ chỉ để làm báo cáo “hết nợ”.

Đối với khoản đang điều chỉnh, người thao tác không nên phân bổ tiếp trên số dư cũ. Trong tình huống có giữ xử lý, báo cáo phải thể hiện số tiền đang chờ quyết định, không giả vờ đây là khoản đã đóng.

### 5.3. Điều kiện về số tiền và lịch sử

- Tổng phân bổ hiệu lực không vượt số tiền nguồn còn dùng được.
- Phân bổ ròng cho từng khoản không vượt giá trị phải thu sau các điều chỉnh đã duyệt.
- Đảo phân bổ phải chỉ đúng dòng gốc và không vượt phần chưa bị đảo của dòng đó.
- Một yêu cầu xử lý lặp cùng sự kiện không tạo thêm lần nhận tiền hoặc dòng phân bổ trùng.
- Nếu cần chia lại, giữ dòng gốc, ghi dòng đảo rồi ghi dòng phân bổ mới; có lý do và quyền phê duyệt tương ứng.

Trong bài học, mọi số tiền là số nguyên VND. Không dùng giá lẻ hoặc tự làm tròn khác nhau giữa các bên. Nếu một tình huống khác có quy tắc làm tròn, phải nêu quy tắc và phần chênh do bên nào chịu trước khi phân bổ.

## 6. Các bất biến để đối chiếu

Đây là phép kiểm tra số học cho sổ nghiệp vụ mô phỏng, không phải công thức định khoản hoặc báo cáo tài chính.

Với mỗi khoản phải thu:

```text
Phải thu hiện hành = Phải thu gốc + Tổng điều chỉnh tăng - Tổng điều chỉnh giảm
Phân bổ ròng       = Tổng dòng phân bổ - Tổng dòng đảo phân bổ
Dư phải thu        = Phải thu hiện hành - Phân bổ ròng
```

Nếu dư phải thu âm, không tự sửa thành 0 để che chênh lệch. Đó là ngoại lệ cần kiểm tra giảm phải thu chưa đi cùng giải phóng phân bổ, phân bổ lặp hoặc trách nhiệm chi trả chưa được cập nhật đúng.

Với một nguồn tiền:

```text
C = Tổng nhận tiền đã xác nhận mô phỏng
T = Tổng đảo nhận tiền đã được chấp nhận
F = Tổng hoàn trả thành công mô phỏng
V = Tổng đảo hoàn trả đã được chấp nhận
A = Tổng phân bổ ròng còn hiệu lực
U = Tiền còn giữ chưa phân bổ

U = C - T - F + V - A
```

Trong mô hình này, `U` bao gồm cả tiền đang dành để hoàn trả. Gọi `H` là số tiền được giữ riêng cho nghĩa vụ đã xác định, với `0 ≤ H ≤ U`. Số tiền có thể đề xuất phân bổ mới là `U - H`, còn phải qua kiểm tra quyền và phạm vi. Không coi `U` là doanh thu hoặc là tiền tùy ý sử dụng.

Phép đối chiếu kiểm tra chéo:

```text
Tiền còn giữ = C - T - F + V = A + U
Hoàn trả ròng = F - V
```

Phiếu thu hành chính không xuất hiện như một số hạng cộng tiền trong công thức. Nếu cộng cả giá trị giao dịch và giá trị phiếu thu, số thu sẽ bị nhân đôi.

## 7. Luồng nghiệp vụ từ xác nhận nhận tiền đến hết dư phải thu

Sơ đồ mô tả quyết định nghiệp vụ trong bộ dữ liệu giả lập. Nhánh kiểm tra tài liệu và nhánh phân bổ được theo dõi riêng, không lấy trạng thái một nhánh để suy ra nhánh kia hoàn tất.

```mermaid
flowchart TD
    A["Xác định người bệnh, lượt và bên chịu phí"] --> B["Rà soát khoản phải thu và nghi vấn trùng"]
    B --> C{"Nguồn tiền đã xác nhận mô phỏng?"}
    C -->|Chưa| D["Giữ chờ xác nhận, chưa ghi nhận tiền"]
    C -->|Rồi| E["Ghi nhận nguồn tiền duy nhất"]
    E --> F["Phát hành tài liệu tham chiếu nguồn tiền"]
    E --> G{"Khoản đích, quyền và số khả dụng hợp lệ?"}
    G -->|Không| H["Giữ chưa phân bổ và giao xử lý ngoại lệ"]
    G -->|Có| I["Chấp nhận dòng phân bổ theo từng bên"]
    F --> J["Đối chiếu tài liệu, nguồn tiền và công nợ tại mốc chốt"]
    H --> J
    I --> J
    J --> K{"Có hủy dịch vụ đã được duyệt?"}
    K -->|Không| L["Công bố số dư và việc còn chờ"]
    K -->|Có| M["Giảm phải thu, đảo phân bổ và giữ nghĩa vụ hoàn"]
    M --> N["Theo dõi hoàn và đảo hoàn mô phỏng có tham chiếu"]
    N --> L
```

### 7.1. Chuẩn bị và kiểm tra

1. Xác định hồ sơ người bệnh, lượt phục vụ và danh sách khoản phải thu hợp lệ.
2. Kiểm tra trùng lịch hẹn, trùng yêu cầu dịch vụ hoặc trùng khoản phải thu đang bị nghi vấn.
3. Xác định số tiền của từng bên, không chỉ nhìn tổng lượt phục vụ.
4. Tạo đề xuất thu và phân bổ trong bộ dữ liệu; nếu tiền chưa được xác nhận, chỉ thể hiện dự kiến.

### 7.2. Xác nhận, phát hành tài liệu và phân bổ

5. Người có quyền kiểm tra bằng chứng giả lập và xác nhận sự kiện nhận tiền.
6. Người lập tài liệu phát hành phiếu thu hành chính liên kết sự kiện đó theo giả định của ca.
7. Ghi nhận các dòng phân bổ đủ điều kiện; phần chưa rõ để riêng, không gán tạm vào khoản bất kỳ.
8. Tính lại dư phải thu từng khoản và số chưa phân bổ của từng nguồn tiền.
9. Đối chiếu tổng theo nguồn tiền và theo bên chịu phí, lưu kết quả kiểm soát.

Các bước 6 và 7 là hai trách nhiệm khác nhau. Nếu một bước bị treo, trạng thái phải cho thấy chính xác phần nào đã xong. Ví dụ “đã xác nhận nhận tiền, chờ phát hành phiếu” không đồng nghĩa “chưa thu”; “đã phát hành phiếu, chờ phân bổ” không đồng nghĩa mọi khoản nợ đã được đáp ứng.

### 7.3. Khi có ngoại lệ

- **Không xác định được khoản phải thu:** Giữ tiền chưa phân bổ, đánh dấu cần làm rõ và giao người xử lý.
- **Nhận lại cùng một thông tin sự kiện:** So sánh với sự kiện đã ghi; không tự tạo lần thu mới. Nếu chưa chắc là trùng hay là khoản nhận khác, chuyển kiểm tra thay vì tự gộp.
- **Khoản phải thu thay đổi khi đang lập đề xuất:** Không dùng số dư chụp từ trước; đề xuất phải được kiểm tra lại theo trạng thái hiện hành.
- **Phiếu thu sai thông tin trình bày:** Xử lý phiên bản tài liệu, không tự đảo tiền và phân bổ.
- **Chưa đủ căn cứ xác nhận tiền:** Không dùng tài liệu thu để vượt bước xác nhận.

## 8. Sản phẩm mẫu: thu nhiều khoản và hủy dịch vụ đã thu tiền

### 8.1. Dữ kiện ban đầu

Hồ sơ giả lập `PR-M1` có lượt phục vụ `EN-D2`. Hai yêu cầu dịch vụ hành chính A và B chỉ dùng để mô tả phân loại phí, không mang nội dung chuyên môn.

| Khoản phải thu | Yêu cầu dịch vụ | Bên chịu phí theo giả định được duyệt | Phải thu gốc |
|---|---|---|---:|
| `AR-A1` | A | Người bệnh | 600.000 |
| `AR-B2` | B | Người bệnh | 400.000 |
| `AR-C3` | B | Bên bảo trợ giả lập | 300.000 |
| **Tổng** | | | **1.300.000** |

Người đại diện nộp 1.000.000 cho phần người bệnh. Sự kiện `PE-Q7` được xác nhận trong bộ dữ liệu nhờ bằng chứng giả lập `EV-N4`. Phiếu thu hành chính `RC-H2` ghi 1.000.000 và tham chiếu `PE-Q7`.

Hai dòng phân bổ được chấp nhận:

| Dòng | Nguồn | Khoản đích | Phân bổ |
|---|---|---|---:|
| `AL-L5` | `PE-Q7` | `AR-A1` | 600.000 |
| `AL-M6` | `PE-Q7` | `AR-B2` | 400.000 |

Sau phân bổ, người bệnh không còn dư phải thu cho hai khoản của mình; bên bảo trợ vẫn còn 300.000. Không được kết luận “cả lượt đã thanh toán đủ”. Nguồn `PE-Q7` có `A = 1.000.000`, `U = 0`.

### 8.2. Quyết định hủy B sau khi phần người bệnh đã thu

Trong tình huống này, yêu cầu dịch vụ B được phép hủy theo quyết định hành chính giả lập. Quyết định phê duyệt xác định:

- Giảm toàn bộ 400.000 phần người bệnh ở `AR-B2`.
- Giảm toàn bộ 300.000 phần bảo trợ ở `AR-C3`.
- Giải phóng 400.000 đã phân bổ từ `PE-Q7` để xử lý nghĩa vụ hoàn trả cho đúng người có quyền nhận theo hồ sơ giả lập.
- Không thay đổi 600.000 của A.

Việc hủy lịch hẹn, hủy yêu cầu dịch vụ và điều chỉnh tiền phải được liên kết nhưng không coi là cùng một thao tác. Chỉ quyết định hủy có đủ phạm vi và phê duyệt trong ca mới cho phép lập các điều chỉnh tương ứng.

### 8.3. Gói thay đổi nghiệp vụ phải nhất quán

Gói điều chỉnh gồm dòng giảm 400.000 cho `AR-B2`, dòng giảm 300.000 cho `AR-C3` và dòng đảo phân bổ `AL-R7` số tiền 400.000 tham chiếu `AL-M6`. Chỉ công bố trạng thái sau thay đổi khi các thành phần đã được kiểm tra đủ.

Đây là yêu cầu về tính nhất quán nghiệp vụ, không phải hướng dẫn triển khai hệ thống. Nếu thiếu một thành phần, giữ trạng thái “đang xử lý điều chỉnh” và không báo hoàn tất. Không để báo cáo coi khoản phải thu bằng 0 nhưng vẫn bị phân bổ 400.000 mà không hiển thị ngoại lệ.

| Khoản | Phải thu sau giảm | Phân bổ gốc | Đảo phân bổ | Phân bổ ròng | Dư phải thu |
|---|---:|---:|---:|---:|---:|
| `AR-A1` | 600.000 | 600.000 | 0 | 600.000 | 0 |
| `AR-B2` | 0 | 400.000 | 400.000 | 0 | 0 |
| `AR-C3` | 0 | 0 | 0 | 0 | 0 |

Nguồn tiền có `C = 1.000.000`, `A = 600.000`, `U = 400.000`. Trong đó `H = 400.000` dành cho nghĩa vụ hoàn trả, nên tiền có thể đề xuất phân bổ mới là 0.

Bên bảo trợ chưa từng nộp 300.000. Giảm khoản phải thu của họ không sinh khoản hoàn tiền 300.000 cho họ. Tương tự, không hoàn 700.000 chỉ vì tổng giá trị B bị hủy là 700.000: tiền đã nhận cho B chỉ là 400.000 của phần người bệnh.

### 8.4. Tài liệu không bị xóa theo thay đổi tiền

`RC-H2` vẫn là tài liệu ghi nhận sự kiện thu gốc 1.000.000 trong ca. Hồ sơ điều chỉnh và tài liệu hoàn trả mô phỏng được liên kết để người đọc thấy trạng thái hiện hành. Không sửa phiếu gốc thành 600.000 rồi xóa dấu đã nhận 1.000.000.

Nếu giả định quản lý tài liệu yêu cầu một bản thể hiện điều chỉnh, bản đó phải có mã và quan hệ đến tài liệu cũ. Không lấy việc phát hành bản điều chỉnh làm căn cứ cộng thêm hoặc trừ tiền lần nữa.

### 8.5. Bộ tiêu chí nghiệm thu cho sản phẩm mẫu

Sản phẩm đầu ra là sổ liên kết các bảng ở mục 8–9, báo cáo chốt ở mục 12 và bộ tiêu chí dưới đây. Tình huống bắt đầu ở lần nhận tiền, đi qua hủy B, hoàn rồi đảo hoàn, và kết thúc sau khoản hoàn thay thế được xác nhận mô phỏng; mọi giá trị VND đều là số giả lập.

| Mã | Given — trạng thái đầu vào | When — sự kiện trong mô hình | Then — kết quả phải kiểm chứng |
|---|---|---|---|
| AC-01 | Nguồn `PE-Q7` đã xác nhận 1.000.000; chưa phân bổ | Phát hành `RC-H2` và in lại một bản | Tổng nhận vẫn là 1.000.000; chưa có dòng phân bổ thì dư phải thu chưa giảm |
| AC-02 | Hai dòng `AL-L5`, `AL-M6` đủ điều kiện | Chấp nhận phân bổ 600.000 và 400.000 | Phần người bệnh còn 0, bên bảo trợ còn 300.000; `A = 1.000.000`, `U = 0` |
| AC-03 | Quyết định hủy B giảm hai khoản 400.000 và 300.000 | Gói giảm phải thu và đảo `AL-M6` được kiểm tra đủ | Chỉ A còn phải thu 600.000 đã được phân bổ; `U = H = 400.000`, không sinh nghĩa vụ hoàn cho bên bảo trợ chưa nộp |
| AC-04 | `RF-P4` đã hoàn mô phỏng 400.000 | Duyệt `RV-S6` đảo đúng khoản gốc | `F = V = 400.000`, `U = H = 400.000`; mở lại nghĩa vụ hoàn, không tăng `C` hoặc nợ người bệnh |
| AC-05 | Ngoại lệ đã làm rõ, khoản hoàn thay thế `RF-T8` hoàn tất | Chốt báo cáo cuối ca | `C = 1.000.000`, `F = 800.000`, `V = 400.000`, `A = 600.000`, `U = H = 0`; hoàn ròng 400.000 và dư phải thu 0 |
| AC-06 | Gói điều chỉnh thiếu dòng đảo hoặc khoản hoàn còn chưa rõ trạng thái | Yêu cầu đóng ca hoặc dùng lại tiền đang giữ | Chưa nghiệm thu hoàn tất; thể hiện thành phần còn chờ và người xử lý, không tự giải phóng tiền hoặc tạo bản hoàn thay thế |

### 8.6. Vì sao chọn cách thiết kế này?

1. **Tách mã tài liệu khỏi mã sự kiện tiền:** `RC-H2` mô tả `PE-Q7`, không phải nguồn tiền thứ hai. Nhờ vậy in lại hoặc thay bản trình bày không nhân đôi tổng nhận và vẫn giải thích được số thu gốc sau hoàn.
2. **Phân bổ theo khoản đích và bên chịu phí:** Hai phần của B có giá trị 400.000 và 300.000 nhưng chỉ phần đầu đã được đáp ứng bằng tiền nhận. Tách dòng giúp giảm cả hai khoản đúng phạm vi mà không hoàn nhầm 700.000 hoặc đổi người phải trả.
3. **Giữ lịch sử và số tiền dành riêng:** `AL-R7`, `RF-P4`, `RV-S6` và `RF-T8` tham chiếu đúng nguồn/dòng gốc. Số `H` ngăn coi tiền chờ hoàn là tiền phân bổ được; chuỗi gốc–đảo–thay thế cho phép tính hoàn ròng và xác định nghĩa vụ còn mở.

## 9. Hoàn trả và đảo hoàn trả mô phỏng

### 9.1. Phân biệt ba loại đảo

| Nghiệp vụ | Tác động trong mô hình | Không tự động làm gì |
|---|---|---|
| Đảo phân bổ | Giảm phần tiền đang cấn trừ một khoản phải thu, tăng tiền chưa phân bổ | Không chuyển tiền ra ngoài |
| Đảo nhận tiền | Điều chỉnh lại hiệu lực của sự kiện nhận tiền gốc, phải xem cả phân bổ và hoàn liên quan | Không chỉ là sửa tài liệu phiếu thu |
| Đảo hoàn trả | Đảo hiệu lực của khoản hoàn đã được tính thành công mô phỏng, khôi phục tiền còn giữ và nghĩa vụ cần xử lý | Không tự xác lập một lần thu mới hoặc một khoản phải thu mới |

Phần này chỉ thực hành **đảo nghiệp vụ hoàn trả mô phỏng (mock reimbursement reversal)**. Không mô tả cơ chế hoàn tiền, truy đòi hoặc xử lý của bất kỳ hệ thống thanh toán thực tế nào.

### 9.2. Dòng thời gian của ca

1. `RF-P4` là đề nghị hoàn 400.000, liên kết nguồn `PE-Q7` và nghĩa vụ hoàn do hủy B.
2. Sau kiểm tra người có quyền hưởng và phê duyệt trong ca, bộ dữ liệu ghi `RF-P4` đã hoàn thành mô phỏng. Khi đó `F = 400.000`, `U = 0`, nghĩa vụ còn lại bằng 0.
3. Bản cập nhật bằng chứng giả lập sau đó xác định kết quả hoàn vừa ghi phải bị đảo. Người có quyền phê duyệt thêm sự kiện `RV-S6` số tiền 400.000, tham chiếu đúng `RF-P4`, với lý do và căn cứ. Không xóa `RF-P4`.
4. Lúc này `V = 400.000`; tiền chưa phân bổ quay về 400.000, nghĩa vụ hoàn lại mở ở mức 400.000 và toàn bộ khoản đó tiếp tục được giữ riêng. Không coi việc mở lại nghĩa vụ là người bệnh phát sinh thêm nợ.
5. Sau khi ngoại lệ được làm rõ, một khoản hoàn thay thế `RF-T8` số tiền 400.000 được phê duyệt và hoàn thành trong bộ dữ liệu. Đây là lần xử lý thay thế có liên kết đến hồ sơ ngoại lệ, không phải “thử lại” vô hạn bằng các bản sao không kiểm soát.

| Mốc | C | F lũy kế | V lũy kế | A | U | H | Nghĩa vụ hoàn còn lại |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sau giảm phải thu và đảo phân bổ | 1.000.000 | 0 | 0 | 600.000 | 400.000 | 400.000 | 400.000 |
| `RF-P4` hoàn thành mô phỏng | 1.000.000 | 400.000 | 0 | 600.000 | 0 | 0 | 0 |
| `RV-S6` đảo `RF-P4` | 1.000.000 | 400.000 | 400.000 | 600.000 | 400.000 | 400.000 | 400.000 |
| `RF-T8` hoàn thành mô phỏng | 1.000.000 | 800.000 | 400.000 | 600.000 | 0 | 0 | 0 |

Trong toàn bộ bảng, `T = 0` vì không có đảo nhận tiền. Kiểm tra cuối:

```text
Hoàn trả ròng = 800.000 - 400.000 = 400.000
Tiền còn giữ  = 1.000.000 - 0 - 800.000 + 400.000 = 600.000
U             = 600.000 - 600.000 = 0
```

Không kết luận đã hoàn 800.000 chỉ bằng tổng các dòng hoàn thành, vì còn dòng đảo 400.000. Cũng không cộng dòng đảo hoàn trả vào tiền thu mới: sự kiện nhận gốc vẫn chỉ là 1.000.000.

Nếu `RF-P4` mới chờ xử lý và chưa từng được tính thành công, việc đổi nó sang không thành công không được cộng thêm `V = 400.000`. Đảo chỉ áp dụng cho hiệu lực đã được ghi nhận; nếu cộng đảo cho khoản chưa được trừ, sổ theo dõi sẽ tự tạo ra tiền giả.

### 9.3. Điểm kiểm soát cho ca hoàn trả

- Số hoàn không vượt nghĩa vụ hoàn đã duyệt và nguồn chưa phân bổ được giữ riêng.
- Dòng đảo chỉ tác động phần hiệu lực của đúng khoản hoàn gốc, không đảo lặp vượt giá trị gốc.
- Khi trạng thái hoàn chưa rõ, không vừa cho phân bổ lại tiền vừa gửi hồ sơ hoàn thay thế.
- Việc hủy B không làm thay đổi quyền nhận khoản hoàn nếu chưa có hồ sơ kiểm tra phù hợp. Người nộp tiền, người bệnh và người nhận hoàn không mặc nhiên là một người.
- Không chứa số tài khoản, thông tin thẻ, mã bí mật hoặc dữ liệu thanh toán thật trong đề học tập, hình minh họa hay nhật ký mẫu.

## 10. Quyền truy cập và phân tách trách nhiệm

Bảng sau là phương án kiểm soát **giả lập**, không phải yêu cầu pháp lý hoặc cơ cấu bắt buộc của mọi cơ sở.

| Vai trò | Được xem hoặc thực hiện trong phạm vi được giao | Giới hạn |
|---|---|---|
| Tiếp nhận | Định danh hành chính, lịch hẹn, lượt phục vụ, trạng thái khoản phí cần cho tiếp nhận | Không tự xác nhận tiền, hoàn tiền hoặc đọc toàn bộ kết quả chuyên môn |
| Nhân viên thu | Lập phiếu, xem danh sách phải thu, đề xuất phân bổ từ nguồn hợp lệ | Không tự phê duyệt ngoại lệ do chính mình tạo |
| Người kiểm tra nguồn tiền | Kiểm tra bằng chứng giả lập, xác nhận trạng thái sự kiện theo phân quyền | Không dùng việc xác nhận để đổi bên chịu phí |
| Người duyệt điều chỉnh/hoàn | Xem căn cứ hủy, số đã thu, phân bổ và nghĩa vụ hoàn; duyệt theo phạm vi | Không được xóa lịch sử để khớp số |
| Người đối chiếu | Đọc chuỗi sự kiện, phát hiện chênh lệch và yêu cầu làm rõ | Không mặc nhiên được xem nội dung kết quả y tế |
| Đầu mối bên bảo trợ | Xem phần trách nhiệm và hồ sơ được cho phép của chính bên đó | Không thấy toàn bộ tiền của người bệnh hoặc khoản của bên khác nếu không cần |

Một người có thể được phân nhiều vai trò theo mô hình tổ chức giả lập, nhưng hồ sơ cần thể hiện xung đột lợi ích và bước kiểm tra độc lập phù hợp. Không dùng tài khoản chung hoặc lý do “đã xem được phiếu thu” để suy ra có quyền sửa phân bổ.

Dữ liệu tối thiểu cần cho thu tiền thường là định danh hành chính được phép dùng, mã lượt, mã yêu cầu dịch vụ, mã khoản phải thu, bên chịu phí và số tiền. Quyền xem kết quả là một quyền riêng; thu tiền không phải lý do để mở rộng quyền đó. Nhật ký cũng phải được bảo vệ, không trở thành lối xem vòng dữ liệu bị hạn chế.

## 11. Liên hệ với hồ sơ trùng, lịch hẹn trùng và điều chỉnh kết quả

### 11.1. Hai lịch hẹn trùng

Đánh dấu nghi vấn trùng lịch và xác nhận lịch được giữ theo quy trình vận hành. Nếu hai lịch đã dẫn đến hai yêu cầu dịch vụ hoặc hai khoản phải thu, phải rà soát từng đối tượng. Không tự xóa một sự kiện tiền để “làm sạch” lịch. Tiền thừa chỉ được xác định sau khi có quyết định điều chỉnh khoản phải thu và kiểm tra phân bổ.

### 11.2. Hai hồ sơ người bệnh được xác định trùng

Gộp hồ sơ hành chính chỉ tiến hành sau khi người có thẩm quyền kiểm tra và phê duyệt theo ca giả lập. Giữ quan hệ mã cũ – mã đích, quyết định gộp và nhật ký; không sửa hàng loạt mã lịch sử để che nguồn gốc.

Các khoản phải thu và nguồn tiền phải được truy vết từ hồ sơ cũ sang hồ sơ hiện hành. Không dùng phép gộp hồ sơ để tự chuyển tiền từ trách nhiệm bên bảo trợ sang người bệnh, không nhân đôi phân bổ khi cả hồ sơ nguồn và đích cùng xuất hiện trong báo cáo. Sự kiện nhận tiền cũ vẫn chỉ được tính một lần. Việc tìm thấy hồ sơ liên quan cũng không tự cấp thêm quyền đọc dữ liệu cho mọi người đã xem hồ sơ nguồn.

### 11.3. Kết quả được điều chỉnh có lưu vết

Kết quả phiên bản sau phải liên kết phiên bản trước và lý do điều chỉnh theo quy trình kết quả. Từ góc nhìn thu tiền, điều chỉnh kết quả **không tự động** làm tăng/giảm khoản phải thu và không tự mở lại một khoản đã được phân bổ.

Nếu có quyết định hành chính riêng tác động phí, quyết định đó phải nêu khoản nào thay đổi, số tiền, bên chịu phí và căn cứ được phép dùng. Chỉ dẫn chiếu mã phiên bản cần thiết; không sao chép nội dung chuyên môn vào phiếu thu. Một báo cáo thu tiền không được ghi đè lịch sử nhận tiền chỉ vì kết quả có phiên bản mới.

## 12. Trạng thái báo cáo phải trả lời được câu hỏi vận hành

Thay vì một cột “đã thanh toán” cho cả lượt, nên tách các góc nhìn:

- **Theo nguồn tiền:** Đã xác nhận bao nhiêu, phân bổ ròng bao nhiêu, hoàn ròng bao nhiêu, chưa phân bổ bao nhiêu, bao nhiêu đang giữ riêng.
- **Theo khoản phải thu:** Giá trị hiện hành, bên chịu phí, phân bổ ròng, dư còn lại, điều chỉnh đang chờ.
- **Theo tài liệu:** Phiếu nào hiện hành, bản nào thay thế, bản nào chỉ là in lại; không cộng các bản in vào tổng tiền.
- **Theo nghĩa vụ hoàn:** Số được duyệt, đã hoàn ròng, còn phải xử lý, ngoại lệ đang mở.
- **Theo quyền:** Vai trò nào được xem chi tiết nào; bản chia sẻ cho bên bảo trợ có lọc đúng phạm vi không.

Báo cáo phải ghi mốc chốt dữ liệu. Cùng một ca có thể có số khác nhau ở mốc sau phân bổ, sau hủy B hoặc sau đảo hoàn trả. Khi giải thích chênh lệch, so sánh cùng phạm vi và cùng mốc, không kết luận sai chỉ vì hai ảnh chụp ở hai thời điểm khác nhau.

Với ca xuyên suốt, kết quả cuối phải thể hiện đồng thời: phải thu hiện hành 600.000; phân bổ ròng 600.000; dư phải thu 0; nhận gốc 1.000.000; hoàn ròng 400.000; tiền còn giữ 600.000; tiền chưa phân bổ 0; không có nghĩa vụ hoàn đang mở. Phiếu thu gốc vẫn truy vết được đến lần nhận 1.000.000.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có phiếu thu nghĩa là đã nhận tiền | Bản nháp hoặc tài liệu sai được dùng để đóng nợ | Tách trạng thái tài liệu khỏi trạng thái sự kiện tiền |
| Có tiền nghĩa là mọi khoản phải thu đã giảm | Bỏ sót tiền chưa phân bổ hoặc phân bổ sai bên | Đối chiếu từng dòng phân bổ và từng khoản đích |
| Cộng tiền giao dịch với tiền trên phiếu | Báo cáo thu bị nhân đôi | Chọn sự kiện tiền làm nguồn cộng; tài liệu chỉ tham chiếu |
| Sửa trực tiếp phân bổ gốc khi hủy dịch vụ | Không giải thích được lịch sử công nợ | Giữ dòng gốc, thêm dòng đảo và điều chỉnh có phê duyệt |
| Hoàn theo giá trị dịch vụ bị hủy | Hoàn cả phần bên bảo trợ chưa từng nộp | Tính từ tiền thực sự đã nhận trong mô hình, phân bổ được giải phóng và quyền hưởng |
| Coi đảo hoàn trả là khoản thu mới | Tăng sai số thu và che nghĩa vụ hoàn còn mở | Thể hiện đảo theo khoản hoàn gốc và cập nhật nghĩa vụ |
| Gộp hồ sơ là gộp mọi trách nhiệm chi trả | Lẫn tiền của các bên hoặc đếm hai lần | Giữ dòng lịch sử và định danh nghĩa vụ của từng bên |
| Sửa kết quả thì tự sửa tiền | Liên kết sai nghiệp vụ chuyên môn với tài chính | Yêu cầu quyết định điều chỉnh phí riêng khi thực sự có căn cứ |

## Bài thực hành

Bốn bài là bốn ca độc lập, không cộng số giữa các ca. Mọi số tiền tính bằng VND nguyên, trạng thái và sự kiện đều mô phỏng; không có giao dịch thật. Trừ khi nêu khác, `T = F = V = H = 0`.

### Bài 1 — Tách tài liệu khỏi tiền và công nợ

Khoản `AR-D1` của người bệnh có giá trị 240.000. Sự kiện `PE-J2` đang chờ xác nhận với số tiền 240.000; phiếu nháp `RC-K3` ghi 240.000 và có hai bản in. Chưa có dòng phân bổ. Sau đó, bằng chứng giả lập được người có quyền kiểm tra và `PE-J2` được xác nhận nhưng vẫn chưa phân bổ.

**Đầu ra:** Lập hai dòng so sánh trước/sau xác nhận gồm `C`, `A`, `U` và dư `AR-D1`; giải thích vì sao hai bản in không làm số nhận tăng. Nêu phần công việc còn chờ trước khi kết luận khoản phải thu đã được đáp ứng.

### Bài 2 — Phân bổ có số tiền đang giữ riêng

Cùng một lượt, hai khoản người bệnh chịu là `AR-U1 = 360.000`, `AR-U2 = 240.000`; bên bảo trợ chịu `AR-V3 = 150.000`. Nguồn `PE-U4` được xác nhận 500.000 chỉ cho phần người bệnh. Quyết định trong ca giữ riêng 40.000 để làm rõ chủ thể, nên `H = 40.000`. Chưa có phân bổ. Đề xuất hiện tại muốn phân bổ 360.000 vào `AR-U1` và 140.000 vào `AR-U2`.

**Đầu ra:** Chỉ ra điều kiện đề xuất vi phạm; đưa phương án dùng tối đa phần khả dụng, ưu tiên đáp ứng `AR-U1` trước, không đổi bên chịu phí. Báo cáo `A`, `U`, `H`, phần có thể đề xuất phân bổ mới sau đó và dư của cả ba khoản. Không tạo thêm quyết định hoàn trong bài này.

### Bài 3 — Đảo hoàn và nghĩa vụ còn mở

Một ca độc lập có khoản phải thu người bệnh `AR-X1` là 500.000 và khoản phải thu bên bảo trợ `AR-Y2` là 200.000. Nguồn tiền mô phỏng `PE-Z3` nhận 600.000 cho phần người bệnh, đã xác nhận. Có một phiếu thu hành chính 600.000 và một dòng phân bổ 500.000 vào `AR-X1`. Không có điều chỉnh khoản phải thu hoặc đảo nhận tiền.

Được duyệt hoàn 100.000 chưa phân bổ. Khoản hoàn thứ nhất 100.000 được tính thành công mô phỏng rồi bị đảo toàn bộ bằng một sự kiện có phê duyệt. Chưa có khoản hoàn thay thế. Hãy xác định:

1. Dư phải thu của từng bên ngay sau phân bổ.
2. Tiền chưa phân bổ sau phân bổ ban đầu.
3. `C`, `F`, `V`, `A`, `U`, `H` sau đảo hoàn trả; giả định toàn bộ nghĩa vụ hoàn còn lại được giữ riêng.
4. Vì sao không thể phân bổ 100.000 đó vào phần bên bảo trợ chỉ để đóng hết lượt?
5. Nếu phiếu thu được in lại, tổng nhận tiền có thay đổi không?

**Đầu ra:** Một bảng số dư theo bên và một bảng nguồn tiền sau đảo hoàn; giải thích đầy đủ năm yêu cầu trên, không chỉ liệt kê kết quả số.

### Bài 4 — Nghiệm thu hồ sơ trùng và quyền xem

Hai hồ sơ giả lập `PR-G0` và `PR-G9` đã có quyết định gộp được duyệt `MR-G1`, giữ `PR-G9` làm mã hiện hành. Hai ảnh báo cáo ở hồ sơ cũ và mới đều chứa cùng các mã `AR-G1`, `AR-G2`, `PE-G3` và `AL-G4`; đây là các đối tượng giống nhau hiển thị qua hai quan hệ hồ sơ, không phải các khoản mới. `AR-G1` người bệnh chịu 600.000 đã được phân bổ đủ từ `PE-G3 = 600.000` qua `AL-G4`; `AR-G2` bên bảo trợ chịu 300.000 chưa có tiền. Hai lịch `AP-G5`, `AP-G6` đang được rà soát trùng, cùng tham chiếu một yêu cầu dịch vụ hợp lệ `SR-G7`; chưa có quyết định hủy hoặc điều chỉnh phí. Kết quả của yêu cầu này có phiên bản `v2` thay `v1`, không có quyết định phí riêng. Đầu mối bên bảo trợ yêu cầu xem toàn bộ phiếu thu và nội dung kết quả, nhưng chỉ được duyệt xem khoản mình chịu.

**Đầu ra:** (a) Bảng chốt `C`, `A`, `U` và dư từng bên, tránh cộng hai ảnh báo cáo; (b) ít nhất ba tiêu chí Given–When–Then cho gộp hồ sơ, rà soát lịch và phiên bản kết quả; (c) quyết định phạm vi hiển thị cho bên bảo trợ và nội dung nhật ký tối thiểu. Chỉ tham chiếu mã đối tượng và phiên bản cần thiết, không tạo hay sao chép nội dung y tế.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Trước xác nhận: `C = A = U = 0`, dư `AR-D1 = 240.000`. Sau xác nhận, chưa phân bổ: `C = U = 240.000`, `A = 0`, dư vẫn 240.000. Phiếu nháp và hai bản in là tài liệu, không phải lần thu độc lập. Còn phải kiểm tra khoản đích, quyền và số khả dụng rồi chấp nhận phân bổ; phát hành phiếu liên kết nguồn đã xác nhận là một việc theo dõi riêng.

**Bài 2.** Khả dụng ban đầu `U - H = 500.000 - 40.000 = 460.000`; đề xuất 500.000 đã dùng cả phần đang giữ. Phương án theo thứ tự đề cho là 360.000 vào `AR-U1` và 100.000 vào `AR-U2`. Khi đó `A = 460.000`, `U = H = 40.000`, khả dụng mới 0; dư lần lượt là 0, 140.000 và 150.000. Bên bảo trợ vẫn chịu khoản của mình, còn 40.000 không được tự mang sang khoản khác vì đang có quyết định giữ riêng.

**Bài 3.** Đối chiếu đủ năm yêu cầu:

1. Người bệnh còn 0; bên bảo trợ còn 200.000. Người đại diện nộp cho phần người bệnh không làm thay nghĩa vụ của bên bảo trợ.
2. Tiền chưa phân bổ là 600.000 − 500.000 = 100.000.
3. Sau đảo hoàn: `C = 600.000`, `F = 100.000`, `V = 100.000`, `A = 500.000`, `U = 100.000`, `H = 100.000`. Số có thể đề xuất phân bổ mới là `U − H = 0`; nghĩa vụ hoàn vẫn còn 100.000.
4. Khoản này đang dành cho nghĩa vụ hoàn và không được tự thay đổi bên có trách nhiệm chi trả. Dù có đề xuất thay đổi, còn phải có căn cứ và phê duyệt; trong đề bài không có căn cứ đó.
5. Không. In lại tài liệu không phải sự kiện nhận tiền mới; tổng nhận vẫn là 600.000.

Ở cả hai mốc sau phân bổ và sau đảo hoàn, `T = 0`; dư người bệnh 0 và dư bảo trợ 200.000. Sau đảo, tiền còn giữ là 600.000 vì hoàn ròng bằng 0; 500.000 còn phân bổ và 100.000 giữ riêng cho nghĩa vụ hoàn, phù hợp `A + U = 600.000`.

**Bài 4.** Chỉ tính một lần các mã trùng ở hai ảnh: `C = 600.000`, `A = 600.000`, `U = 0`; dư người bệnh 0, bên bảo trợ 300.000. Không có căn cứ cho hoàn hoặc điều chỉnh phí.

- Given quyết định `MR-G1` đã duyệt, When hợp nhất góc nhìn báo cáo, Then giữ quan hệ `PR-G0 → PR-G9`, không tạo bản sao sự kiện hoặc phân bổ; tổng nhận vẫn 600.000.
- Given hai lịch cùng tham chiếu `SR-G7` và chưa có quyết định phí, When rà soát lịch trùng, Then đánh dấu việc chờ xử lý theo lịch, không xóa `PE-G3`, tự giảm `AR-G1` hoặc tự hoàn.
- Given kết quả `v2` thay `v1` nhưng không có quyết định điều chỉnh phí, When cập nhật tham chiếu phiên bản, Then giữ lịch sử kết quả theo quyền và không đổi số dư tiền.

Bên bảo trợ chỉ thấy `AR-G2`, phần 300.000 mình chịu, số đã đáp ứng 0 và dư 300.000 cùng tham chiếu được phép. Yêu cầu xem toàn bộ phiếu của người bệnh và nội dung kết quả không được đáp ứng trong phạm vi đã cấp. Nhật ký cần ai/vai trò, hành động, đối tượng, quyết định gộp hoặc cấp quyền liên quan, thời điểm giả lập, trước/sau, lý do và kết quả cho phép/từ chối; không chép nội dung y tế để giải thích việc thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phiếu thu đã phát hành vẫn không đủ để kết luận mọi khoản của cả lượt đã hết dư phải thu?
2. Người nộp tiền, người bệnh và bên chịu phí khác nhau ở điểm nào khi xác định khoản đích?
3. Nếu `U = 80.000` và `H = 80.000`, có thể kết luận còn 80.000 để phân bổ mới không? Vì sao?
4. Đảo phân bổ khác đảo hoàn trả ở tác động lên tiền còn giữ và nghĩa vụ đang mở như thế nào?
5. Một đề nghị hoàn chưa từng được tính thành công sau đó bị từ chối có làm tăng `V` không?
6. Vì sao cần mốc chốt dữ liệu và giới hạn quyền xem ngay cả trong báo cáo đối chiếu?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Phiếu là tài liệu tham chiếu sự kiện nhận tiền, không thay dòng phân bổ. Cần kiểm tra số phân bổ ròng và dư từng khoản, từng bên; có thể người bệnh đã đủ nhưng bên bảo trợ còn nợ.
2. Người nộp là người thực hiện việc nộp theo vai trò trong ca; người bệnh là chủ thể hành chính được phục vụ; bên chịu phí là bên có nghĩa vụ được duyệt. Tiền do người đại diện nộp cho người bệnh không tự đáp ứng nghĩa vụ bảo trợ.
3. Không. Phần có thể đề xuất mới là `U - H = 0` vì toàn bộ tiền chưa phân bổ đang giữ cho nghĩa vụ hoặc việc cần làm rõ; nguồn còn tiền không đồng nghĩa có quyền dùng tiếp.
4. Đảo phân bổ giảm `A`, tăng `U` và không đổi tiền còn giữ. Đảo một khoản hoàn đã có hiệu lực làm tăng `V`, khôi phục tiền còn giữ và nghĩa vụ hoàn tương ứng; không tự tăng khoản phải thu hoặc tạo lần thu mới.
5. Không. Chỉ đảo hiệu lực đã được tính; khoản chưa hoàn thành chưa làm tăng `F`, nên ghi tăng `V` sẽ tạo thêm tiền không có căn cứ trong mô hình.
6. Mốc chốt giúp so đúng trạng thái trước/sau hủy hoặc đảo thay vì nhầm chênh lệch thời điểm. Giới hạn quyền ngăn báo cáo hoặc nhật ký trở thành nơi lộ khoản của bên khác và nội dung kết quả không cần cho đối chiếu.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt rõ phiếu thu, bằng chứng giả lập, nguồn tiền và dòng phân bổ bằng mã riêng.
- [ ] Duy trì liên kết người bệnh, lịch hẹn, lượt, yêu cầu dịch vụ và kết quả mà không đồng nhất các đối tượng.
- [ ] Chỉ tính vào `C` sự kiện đã xác nhận mô phỏng; hai bản in hoặc hai góc nhìn cùng mã không được cộng hai lần.
- [ ] Kiểm tra nguồn khả dụng, dư khoản đích và bên chịu phí trước từng phân bổ; tiền giữ riêng không được dùng lại.
- [ ] Đối chiếu từng khoản bằng phải thu hiện hành trừ phân bổ ròng; số âm phải được giải thích, không ép về 0.
- [ ] Với ca mẫu, xác minh giảm B 700.000 chỉ giải phóng 400.000 tiền đã nhận; bên bảo trợ chưa nộp không phát sinh hoàn.
- [ ] Kiểm tra gói điều chỉnh đủ dòng giảm và đảo có phê duyệt; nếu thiếu thì giữ ngoại lệ chưa hoàn tất.
- [ ] Đối chiếu `U = C - T - F + V - A` và `0 ≤ H ≤ U`; ca cuối có hoàn ròng 400.000, tiền còn giữ 600.000.
- [ ] Mỗi dòng đảo tham chiếu đúng dòng đã có hiệu lực; không đảo vượt gốc hoặc đảo khoản hoàn chỉ đang chờ.
- [ ] Gộp hồ sơ, hủy lịch hoặc phiên bản kết quả không tự đổi tiền; quyết định phí riêng phải truy vết được nếu có.
- [ ] Kiểm tra phạm vi xem của từng vai trò, bảo vệ cả nhật ký; không đưa tài khoản, thông tin thẻ, mã bí mật hoặc dữ liệu y tế thật vào bài.
- [ ] Ghi mốc chốt, số dư từng bên và nghĩa vụ còn mở; cả bốn bài thực hành và sáu câu tự kiểm tra có đáp án ẩn khớp số.

## Tổng kết

Tách được tài liệu, sự kiện tiền và phân bổ thì mới giải thích đúng công nợ y tế. Phiếu thu cho biết tài liệu nào mô tả nghiệp vụ; bằng chứng và sự kiện xác nhận cho biết số tiền được ghi nhận trong mô hình; dòng phân bổ cho biết nghĩa vụ nào đã được đáp ứng. Điều chỉnh phải thu, đảo phân bổ, hoàn trả và đảo hoàn trả là các thay đổi có mục tiêu khác nhau, cần liên kết và giữ vết thay vì xóa lịch sử.

Trong mọi ngoại lệ, giữ riêng định danh người bệnh, lịch hẹn, lượt phục vụ, yêu cầu dịch vụ và phiên bản kết quả; kiểm tra quyền truy cập; đối chiếu phần từng bên chịu; và chỉ kết luận hoàn tất khi cả số dư lẫn nghĩa vụ đang mở đều được giải thích.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây hỗ trợ việc phân biệt khái niệm và truy vết. Bài chọn FHIR R4 làm phiên bản tham chiếu cố định; các mã, trạng thái và công thức trong tình huống là quy ước học tập, không phải ánh xạ triển khai FHIR, chỉ dẫn tích hợp thanh toán hay quy tắc kế toán/pháp lý.

1. [HL7 FHIR R4 — PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html): Tra cứu phạm vi thông báo trạng thái thanh toán và ranh giới với đối chiếu khoản đã chi trả; không xem thông báo đơn thuần là bảng phân bổ công nợ.
2. [HL7 FHIR R4 — PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): Tra cứu quan hệ giữa tổng tiền chi trả, các khoản được đáp ứng và điều chỉnh trong bối cảnh bên chi trả; dùng để đối chiếu khái niệm, không đồng nhất với phiếu thu người bệnh.
3. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): Tra cứu vai trò hồ sơ theo dõi khoản phí và bên chịu trách nhiệm; nguồn nêu việc tính số dư và phân chia trách nhiệm là phần xử lý nội bộ, không cung cấp sẵn các bất biến riêng của bài.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu bản ghi sự kiện kiểm soát, giới hạn truy cập nhật ký và lý do bảo vệ tính toàn vẹn; hỗ trợ xác định yêu cầu lưu vết, không thay thế lịch sử điều chỉnh nghiệp vụ.
