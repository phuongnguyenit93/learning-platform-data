# Điều chỉnh chứng từ liên quan theo quy trình tài chính đang áp dụng

> **Trọng tâm bài học:** xác định trọn bộ hiện vật hành chính bị ảnh hưởng khi hủy một dòng dịch vụ, rồi đối chiếu nghĩa vụ và phần thu mô phỏng của từng bên. **Nguyên tắc cốt lõi:** mọi bản điều chỉnh phải nối được về phạm vi hủy, bản nguồn và quyết định duyệt đúng phiên bản; không viết đè bằng chứng cũ. Giảm phần chờ thu và lập đề nghị hoàn là hai đầu ra khác nhau, không đầu ra nào tự chứng minh tiền đã được hoàn.

## Mục tiêu học tập

- Lập danh sách hiện vật bị ảnh hưởng bởi một yêu cầu hủy dịch vụ đã có bằng chứng thu giả lập.
- Phân biệt yêu cầu điều chỉnh, bản điều chỉnh đã được duyệt và hồ sơ đã hoàn tất đối soát hành chính.
- Chỉ rõ phần nghĩa vụ của từng bên và phân biệt khoản đề nghị hoàn với khoản chờ thu được giảm.
- Thiết kế quan hệ phiên bản, căn cứ phê duyệt, quyền truy cập và các điểm dừng khi dữ liệu mâu thuẫn.
- Kiểm tra sự nhất quán mà không xóa bằng chứng cũ hoặc tạo tác động tiền thật.

## 1. Phạm vi bài học và cách hiểu “đang áp dụng”

Khi một dịch vụ đã được ghi nhận thu tiền rồi mới bị hủy, đổi trạng thái chỉ định sang “đã hủy” chưa làm cho các hồ sơ liên quan nhất quán. Có thể còn bản phân bổ phần người bệnh chịu, phần bên bảo trợ chịu, phiếu thu nội bộ, đề nghị hoàn và hồ sơ đối soát đang tham chiếu phiên bản trước khi hủy.

Bài học tập trung vào việc BA xác định **hồ sơ nào bị ảnh hưởng, ai được đề nghị hoặc phê duyệt thay đổi, thay đổi được ghi nhận dưới phiên bản nào và làm sao giữ nguyên nguồn gốc**. Đây là quy trình vận hành hành chính giả lập trong cơ sở y tế, không phải hướng dẫn nghiệp vụ kế toán thực tế.

> **Quy ước bắt buộc:** Trong bài, “quy trình tài chính đang áp dụng” chỉ là **phiên bản chính sách nội bộ giả lập đã được phê duyệt và được chỉ định có hiệu lực cho hồ sơ trong bài tập**. Cụm từ này không chỉ chính sách thực tế của cơ sở y tế, quy định kế toán, thuế, bảo hiểm hoặc pháp luật. Các “chứng từ” dưới đây chỉ là hiện vật hành chính mô phỏng, không có giá trị thanh toán hoặc pháp lý.

Không sử dụng bài để lập, điều chỉnh hay nộp hóa đơn thật; không hướng dẫn kê khai thuế, ghi sổ kế toán, thủ tục pháp lý, chuyển tiền hoặc hoàn tiền thật. Những quyết định liên quan tính phù hợp chuyên môn của dịch vụ không nằm trong phạm vi bài. Kết quả lâm sàng không được sửa vì lý do tài chính.

## 2. Xác định đúng đối tượng trước khi điều chỉnh

Không dùng “hồ sơ” như một tên gọi chung cho mọi thứ. Một tình huống có thể chứa các đối tượng sau:

| Đối tượng | Vai trò trong quy trình này | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể của yêu cầu và giới hạn quyền xem | Hai bản ghi cùng tên là một người |
| Lịch hẹn | Bằng chứng sắp xếp thời gian tiếp nhận | Hủy lịch hẹn đồng nghĩa hủy mọi dịch vụ |
| Lượt khám/lượt phục vụ | Ngữ cảnh vận hành phát sinh chỉ định | Hủy một dịch vụ đồng nghĩa xóa lượt |
| Dòng chỉ định dịch vụ | Đơn vị xác định chính xác phạm vi hủy | Hủy một dòng đồng nghĩa hủy toàn bộ chỉ định |
| Kết quả | Đối tượng riêng, nếu đã phát sinh thì cần bảo toàn liên kết và phiên bản | Được sửa nội dung kết quả để khớp hồ sơ tài chính |
| Hồ sơ phân bổ nghĩa vụ giả lập | Cho biết mỗi bên được gán bao nhiêu nghĩa vụ tại một phiên bản | Mọi khoản giảm nghĩa vụ đều là khoản phải hoàn |
| Bằng chứng thu giả lập | Hiện vật mô phỏng đã được xác nhận cho một bên và phạm vi cụ thể | Số tiền dự kiến thu là số đã thu |
| Đề nghị hoàn giả lập | Đề xuất hành chính cần kiểm tra, phê duyệt | Đã có đề nghị tức là đã thực hiện hoàn |

Trong bài này, “bên bảo trợ” là nhãn vai trò mô phỏng của một bên chịu một phần chi phí. Có thể dùng nhãn “BH giả lập” trên màn hình bài tập, nhưng không suy ra quyền lợi hay quy tắc chi trả của bất kỳ chương trình bảo hiểm thật nào.

**Nguyên tắc phạm vi:** mỗi dòng điều chỉnh phải truy được đến đúng người bệnh giả lập, lượt, dòng dịch vụ và bản phân bổ gốc. Nếu một khoản thu mô phỏng bao phủ nhiều dòng, cần bảng gắn khoản thu với từng dòng; không giảm toàn bộ khoản thu chỉ vì một dòng bị hủy.

## 3. “Chứng từ liên quan” là một tập quan hệ, không phải một tệp đơn lẻ

Trong mô hình bài tập, BA có thể quy định các loại hiện vật sau:

| Hiện vật hành chính giả lập | Nội dung cần giữ | Thay đổi hợp lệ trong mô hình |
|---|---|---|
| Phiếu xác nhận thu nội bộ | Mã gốc, bên nộp giả lập, số đã ghi nhận, liên kết phạm vi | Giữ bản gốc; thêm liên kết tới hồ sơ điều chỉnh, không viết đè số cũ |
| Bảng phân bổ nghĩa vụ | Từng dòng dịch vụ, từng bên chịu, tổng phiên bản | Tạo bản kế tiếp thể hiện phần được giảm và phần còn lại |
| Phiếu đề nghị điều chỉnh | Lý do, căn cứ hủy, chênh lệch, người đề nghị | Sửa nháp có lưu vết; khi đã duyệt thì tạo bản kế tiếp nếu cần thay đổi |
| Đề nghị hoàn giả lập | Bên nhận dự kiến, nguồn thu liên quan, số đề nghị, trạng thái | Tạo hoặc cập nhật theo một bản điều chỉnh đã duyệt; không thực hiện chi tiền |
| Gói đối soát hành chính | Các tham chiếu phiên bản, kết quả kiểm tra, ngoại lệ | Lập bản kiểm tra mới, giữ kết quả kiểm tra cũ để truy vết |

Không cố tạo tất cả loại hiện vật cho mọi yêu cầu. Ví dụ, nếu nghĩa vụ của bên bảo trợ giảm 200.000 đơn vị nhưng khoản đó chưa được ghi nhận thu, mô hình chỉ cần phản ánh giảm phần chờ thu. Không tạo đề nghị hoàn 200.000 cho bên đó.

Một hiện vật có thể liên quan nhiều dòng dịch vụ. Ngược lại, một dòng dịch vụ có thể được thanh toán mô phỏng qua nhiều bằng chứng thu. BA cần biểu diễn quan hệ nhiều-nhiều bằng danh sách phân bổ có số liệu, không chỉ bằng một liên kết văn bản.

### 3.1. Trường dữ liệu tối thiểu

Một dòng điều chỉnh trong bài tập cần có:

| Nhóm | Trường gợi ý |
|---|---|
| Nhận diện | Mã hồ sơ điều chỉnh, mã dòng điều chỉnh, mã người bệnh giả lập |
| Phạm vi | Mã lượt, mã chỉ định, mã dòng dịch vụ, số lượng bị hủy |
| Nguồn gốc | Mã hiện vật gốc, phiên bản gốc, mã căn cứ hủy đã được chấp thuận |
| Số liệu | Giá trị trước điều chỉnh, mức giảm theo từng bên, giá trị sau điều chỉnh |
| Thu mô phỏng | Bằng chứng thu liên quan, phần đã gắn với dòng, phần còn khả dụng cho đề nghị hoàn |
| Chính sách giả lập | Mã phiên bản, căn cứ chọn phiên bản cho trường hợp này |
| Kiểm soát | Người đề nghị, người duyệt, quyết định, trạng thái, lý do từ chối hoặc trả lại |
| Truy vết | Mã sự kiện, số thứ tự sự kiện, phiên bản trước/sau, liên kết hồ sơ thay thế |

Các mã sự kiện như `evt_Q7m2` và `evt_F4n8` là **mã mờ, không mang ý nghĩa nghiệp vụ**. Không giải mã thời điểm, thứ tự, cơ sở hoặc người bệnh từ mã. Nếu cần thứ tự, đọc trường thứ tự sự kiện đã được hệ thống ghi nhận; nếu cần thời điểm, dùng trường thời điểm riêng được cấp quyền xem.

## 4. Ràng buộc phiên bản chính sách giả lập

Ví dụ bài tập có chính sách `CS-MP-v3` được phê duyệt cho phạm vi “hủy dòng dịch vụ đã ghi nhận thu”. Nội dung mô phỏng chỉ quy định:

1. Một yêu cầu phải chỉ rõ dòng dịch vụ và nguồn thu giả lập liên quan.
2. Người đề nghị không đồng thời phê duyệt chính yêu cầu đó.
3. Phải tạo phiên bản mới của bảng phân bổ sau khi yêu cầu được duyệt.
4. Phần đã thu vượt nghĩa vụ còn lại được đưa vào đề nghị hoàn hành chính; phần chưa thu được giảm khỏi số chờ thu.
5. Bài tập dừng trước mọi tác động tiền thật.

Đây không phải một chính sách áp dụng ngoài bài học. Không thêm thuế suất, lệ phí, thời hạn pháp lý hay phương thức điều chỉnh hóa đơn thật vào bộ quy tắc này.

### 4.1. Chọn phiên bản nào cho một hồ sơ?

Cần tách ba khái niệm:

- **Mới nhất:** có số phiên bản hoặc thời điểm tạo sau cùng.
- **Đã phê duyệt:** đã có quyết định trong mô hình bài tập.
- **Được áp dụng cho hồ sơ:** đã phê duyệt, phù hợp phạm vi và được quy tắc hiệu lực giả lập gán cho trường hợp đang xử lý.

Một bản `CS-MP-v4` còn nháp không thay thế `CS-MP-v3` chỉ vì số 4 lớn hơn 3. Nếu trong quá trình xử lý có bản mới được duyệt, hệ thống không âm thầm đổi bản chính sách của hồ sơ.

Đối với tình huống ở mục 7, đề bài **chỉ định `CS-MP-v3` là phiên bản được phê duyệt đang áp dụng cho hồ sơ**. Nếu xuất hiện thông báo đổi chính sách nhưng không có căn cứ chuyển tiếp cho hồ sơ này, chuyển yêu cầu sang chờ xác minh. Không tự chọn quy tắc “luôn dùng mới nhất” hoặc “luôn giữ bản cũ” cho mọi trường hợp.

Một quyết định chuyển hồ sơ sang chính sách mới, nếu được bài tập cho phép, phải có người có quyền duyệt, lý do, ảnh hưởng số liệu, liên kết bản trước và bản tính lại. Không sửa ngược dấu vết để làm như hồ sơ luôn được xử lý theo phiên bản mới.

## 5. Luồng xử lý hành chính và điểm kiểm soát

```mermaid
flowchart TD
    A[Nhận căn cứ hủy đã được chấp thuận] --> B[Khoanh đúng dòng và phiên bản nguồn]
    B --> C{Đủ căn cứ và quyền truy cập?}
    C -->|Không| X[Chờ xác minh, không tạo bản chính thức]
    C -->|Có| D[Tính chênh lệch theo từng bên]
    D --> E[Lập bộ điều chỉnh nháp và gắn chính sách giả lập]
    E --> F[Kiểm tra độc lập và phê duyệt]
    F -->|Trả lại| E
    F -->|Từ chối| Y[Lưu quyết định, không thay nghĩa vụ]
    F -->|Duyệt| G[Phát hành phiên bản hành chính kế tiếp]
    G --> H[Đối chiếu nguồn gốc, số liệu và đề nghị hoàn]
    H --> I{Còn ngoại lệ?}
    I -->|Có| J[Giữ hồ sơ mở để xử lý ngoại lệ]
    I -->|Không| K[Hoàn tất điều chỉnh hành chính]
```

### Bước 1: Xác nhận căn cứ hủy

Căn cứ phải chỉ rõ phần nào đã được chấp thuận hủy. BA không thiết kế bước này thành một cách tự phê duyệt tính phù hợp lâm sàng. Nếu chỉ có yêu cầu từ người dùng nhưng chưa có căn cứ vận hành được duyệt, không tiếp tục như thể dịch vụ đã hủy.

### Bước 2: Chụp phạm vi dữ liệu nguồn

Đọc đúng phiên bản bảng phân bổ và bằng chứng thu mô phỏng. Ghi nhận các liên kết nguồn cùng phiên bản dự kiến sẽ điều chỉnh. Nếu hồ sơ người bệnh đang có nghi vấn trùng, không gộp bản ghi để “giải quyết nhanh” đề nghị hoàn. Chuyển việc xác minh định danh cho quy trình có thẩm quyền; chỉ tiếp tục khi liên kết chủ thể đã rõ.

### Bước 3: Tính ảnh hưởng theo từng bên

Với mỗi bên chịu chi phí, tách riêng:

- Nghĩa vụ trước điều chỉnh.
- Phần nghĩa vụ được giảm theo căn cứ hủy.
- Nghĩa vụ còn lại.
- Phần thu mô phỏng đã gắn với phạm vi này.
- Phần đề nghị hoàn đã tồn tại và còn hiệu lực.
- Phần cần giảm khỏi số chờ thu.

Không tự chuyển phần bị từ chối của bên bảo trợ sang người bệnh. Một thay đổi về bên chịu cần một căn cứ phân bổ được phê duyệt riêng trong mô hình; hủy dịch vụ tự nó không tạo căn cứ ấy.

### Bước 4: Kiểm tra độc lập

Người duyệt xem được dữ liệu cần thiết để xác minh chênh lệch nhưng không vì thế được xem nội dung lâm sàng không liên quan. Quyết định duyệt phải gắn với đúng bản nháp. Nếu tác giả sửa số tiền sau khi người duyệt đã xem, quyết định cũ không được áp cho bản mới.

### Bước 5: Phát hành bản kế tiếp

Bản mới trỏ tới bản bị thay thế; bản cũ vẫn truy xuất được cho người có quyền. Hệ thống công bố rõ bản nào hiện dùng cho đối soát hành chính. “Thay thế” không có nghĩa xóa bản gốc, tạo lại phiếu thu gốc hoặc che khuất lịch sử.

Nếu lưu bộ điều chỉnh bị lỗi giữa chừng, phải nhìn thấy trạng thái chưa hoàn tất và danh sách hiện vật đã/chưa tạo. Không hiển thị “hoàn tất” khi bảng phân bổ đã đổi nhưng đề nghị hoàn vẫn tham chiếu bản cũ. Việc thử lại phải kiểm tra hiện vật đã có, không sinh một bản đề nghị hoàn trùng.

### Bước 6: Đối soát và kết thúc đúng phạm vi

Kiểm tra lại liên kết, phiên bản và số liệu của tất cả dòng bị ảnh hưởng. Một hồ sơ có thể **hoàn tất điều chỉnh hành chính** nhưng vẫn còn **đề nghị hoàn đang chờ**. Nhãn trạng thái phải nêu đúng điều đó, không dùng “đã hoàn tiền” hoặc “đã tất toán” khi bài tập không có bằng chứng tương ứng và không thực hiện tác động tiền.

## 6. Trạng thái, quyền hạn và dấu vết

### 6.1. Trạng thái không được gộp

| Đối tượng | Ví dụ trạng thái trong bài | Ý nghĩa cần phân biệt |
|---|---|---|
| Căn cứ hủy | Chờ xét / Được chấp thuận / Bị từ chối | Kết quả xem xét phạm vi hủy |
| Bộ điều chỉnh | Nháp / Chờ duyệt / Trả lại / Đã duyệt / Đã phát hành / Bị thay thế | Vòng đời hiện vật hành chính |
| Kiểm tra đối soát | Chưa kiểm tra / Có ngoại lệ / Đạt | Chất lượng đối chiếu bộ điều chỉnh |
| Đề nghị hoàn giả lập | Nháp / Chờ duyệt / Đã duyệt đề nghị / Bị thay thế | Không chứng minh đã chi tiền |

Một bộ điều chỉnh “đã duyệt” chưa chắc đã “đã phát hành”. Một dòng “đã hủy” chưa chắc đã hết ngoại lệ tài chính. Một đề nghị hoàn “đã duyệt đề nghị” không được hiển thị thành “đã nhận tiền”.

### 6.2. Phân quyền tối thiểu trong bài tập

- **Nhân sự tiếp nhận:** gửi căn cứ yêu cầu, xem tiến độ phù hợp; không sửa bằng chứng thu hoặc quyết định phân bổ đã duyệt.
- **Nhân sự lập hồ sơ điều chỉnh:** đọc các hiện vật hành chính trong phạm vi được giao, lập nháp, giải trình chênh lệch.
- **Người phê duyệt:** quyết định trên đúng phiên bản, không duyệt hồ sơ do chính mình đề nghị.
- **Người đối soát:** kiểm tra bộ đã phát hành, mở ngoại lệ nếu phát hiện thiếu hoặc lệch.
- **Người kiểm tra có thẩm quyền:** xem lịch sử liên quan theo quyền, không mặc nhiên được sửa bản đã phát hành.
- **Người bệnh hoặc bên bảo trợ giả lập:** chỉ xem bản thông báo phù hợp với phần của mình; không thấy chi tiết không cần thiết của bên khác.

Bản tóm tắt cho người bệnh có thể ghi phần nghĩa vụ còn lại và trạng thái đề nghị hoàn của họ. Không đính kèm toàn bộ bảng phân bổ nội bộ có thông tin của bên khác nếu không có căn cứ chia sẻ.

### 6.3. Dấu vết tối thiểu cho mỗi thay đổi

Ghi nhận ai thực hiện, hành động gì, bản trước/bản sau, căn cứ, quyết định và mã sự kiện. Không cho người lập nháp tự sửa lịch sử đã ghi để xóa một lần từ chối.

Ví dụ minh họa, chỉ là dữ liệu hành chính:

```text
eventId: evt_Q7m2
eventSequence: 14
caseRef: HS-MP-A7
action: APPROVE_ADMIN_ADJUSTMENT
sourceVersion: PHANBO-MP-A7/v1
approvedDraftVersion: DIEUCHINH-MP-A7/v2
policyVersion: CS-MP-v3
decisionRef: DUYET-MP-K6
nextVersion: PHANBO-MP-A7/v2
```

Mã trên không yêu cầu gọi một dịch vụ thật và không chứa lệnh chi tiền. Việc thiếu phiên bản nguồn hoặc thiếu bản nháp được duyệt là lỗi cần chặn phát hành.

## 7. Sản phẩm mẫu: hủy một dòng đã ghi nhận thu

### 7.1. Dữ kiện và giả định

Toàn bộ số liệu sau dùng **đơn vị học tập (ĐV)**, không phải tiền thật. Không có thuế, phí, chiết khấu, tỷ giá hay làm tròn trong tình huống này.

- Người bệnh giả lập: `NB-MP-K2`; lượt: `LUOT-MP-R5`.
- Chỉ định: `CD-MP-H8`, gồm hai dòng dịch vụ hành chính ký hiệu A và B.
- Căn cứ `HUY-MP-T3` đã chấp thuận hủy toàn bộ dòng A; dòng B giữ nguyên.
- Không có kết quả cho dòng A trong dữ kiện bài tập; không cần và không được tạo kết quả để giải tình huống.
- `CS-MP-v3` là phiên bản chính sách giả lập được phê duyệt đang áp dụng cho hồ sơ này.
- Chưa có đề nghị hoàn trước đó, không có hồ sơ điều chỉnh khác đang giữ cùng phạm vi.
- Bằng chứng thu mô phỏng đã được xác nhận và đã gắn tới từng dòng theo bảng dưới.

**Bảng phân bổ gốc `PHANBO-MP-A7/v1`:**

| Dòng | Người bệnh chịu (ĐV) | Bên bảo trợ chịu (ĐV) | Tổng (ĐV) |
|---|---:|---:|---:|
| A — hủy toàn bộ | 400.000 | 200.000 | 600.000 |
| B — giữ nguyên | 300.000 | 100.000 | 400.000 |
| Tổng | 700.000 | 300.000 | 1.000.000 |

**Bằng chứng thu và gắn phạm vi giả lập:**

| Bên | Gắn dòng A (ĐV) | Gắn dòng B (ĐV) | Tổng đã ghi nhận thu (ĐV) | Chờ thu theo bản gốc (ĐV) |
|---|---:|---:|---:|---:|
| Người bệnh | 400.000 | 300.000 | 700.000 | 0 |
| Bên bảo trợ | 0 | 100.000 | 100.000 | 200.000 |
| Tổng | 400.000 | 400.000 | 800.000 | 200.000 |

Không đọc ô “bên bảo trợ chịu 200.000 ở dòng A” thành “bên bảo trợ đã nộp 200.000”. Bảng đầu mô tả nghĩa vụ; bảng sau mô tả bằng chứng thu mô phỏng. Hai ý nghĩa khác nhau.

### 7.2. Phân tích chênh lệch

Vì hủy toàn bộ dòng A, phần nghĩa vụ sau điều chỉnh của dòng A bằng 0 cho cả hai bên. Dòng B giữ nguyên.

**Bảng dự kiến `PHANBO-MP-A7/v2`:**

| Dòng | Người bệnh chịu (ĐV) | Bên bảo trợ chịu (ĐV) | Tổng (ĐV) |
|---|---:|---:|---:|
| A — đã hủy theo căn cứ | 0 | 0 | 0 |
| B — giữ nguyên | 300.000 | 100.000 | 400.000 |
| Tổng sau điều chỉnh | 300.000 | 100.000 | 400.000 |

**Tóm tắt ảnh hưởng:**

| Bên | Giảm nghĩa vụ (ĐV) | Phần đưa vào đề nghị hoàn (ĐV) | Giảm phần chờ thu (ĐV) |
|---|---:|---:|---:|
| Người bệnh | 400.000 | 400.000 | 0 |
| Bên bảo trợ | 200.000 | 0 | 200.000 |
| Tổng | 600.000 | 400.000 | 200.000 |

Đối chiếu:

- Nghĩa vụ gốc 1.000.000 − mức giảm 600.000 = nghĩa vụ còn lại 400.000 ĐV.
- Nghĩa vụ người bệnh còn 300.000 ĐV; bằng chứng thu của họ vẫn giữ lịch sử 700.000 ĐV; chênh lệch 400.000 ĐV được đưa vào đề nghị hoàn.
- Nghĩa vụ bên bảo trợ còn 100.000 ĐV, bằng đúng phần đã ghi nhận thu của bên đó. Phần chờ thu 200.000 ĐV được giảm, không biến thành đề nghị hoàn.
- Tổng bằng chứng thu lịch sử vẫn là 800.000 ĐV. Không sửa thành 400.000 chỉ để bằng nghĩa vụ mới.
- 800.000 ĐV bằng nghĩa vụ còn lại 400.000 cộng phần đề nghị hoàn 400.000 trong giả định chưa có đề nghị hoàn khác. Đây là phép kiểm tra mô hình, **không chứng minh tiền đã được trả**.

### 7.3. Bộ hiện vật cần có sau khi được duyệt

1. Giữ nguyên bản gốc `PHANBO-MP-A7/v1` và các bằng chứng thu giả lập.
2. Phiếu điều chỉnh ghi rõ dòng A, mức giảm từng bên và căn cứ `HUY-MP-T3`.
3. Quyết định duyệt liên kết đúng phiên bản phiếu điều chỉnh và `CS-MP-v3`.
4. Bản `PHANBO-MP-A7/v2` trỏ tới `v1`, hiển thị là bản hiện dùng sau phát hành.
5. Đề nghị hoàn hành chính 400.000 ĐV cho người bệnh, gắn đúng nguồn thu mô phỏng và bản điều chỉnh đã duyệt.
6. Hiện vật đối soát ghi giảm phần chờ thu của bên bảo trợ 200.000 ĐV, không tạo đề nghị hoàn cho bên này.
7. Dấu vết liên kết bản nguồn, bản kế tiếp, người duyệt và kết quả kiểm tra.

**Điểm kết thúc bài tập:** bộ điều chỉnh đã phát hành, đối soát hành chính đạt, đề nghị hoàn đang chờ xử lý ngoài phạm vi bài. Không có hành động chuyển tiền, ghi sổ, phát hành hóa đơn pháp lý hoặc nộp hồ sơ bên ngoài.

### 7.4. Tiêu chí chấp nhận cho tình huống

- Dòng A về 0 cho cả hai bên; dòng B không bị sửa.
- Tổng giảm nghĩa vụ đúng 600.000 ĐV và phân tách đúng từng bên.
- Chỉ một đề nghị hoàn còn hiệu lực cho phần 400.000 ĐV đã xác định; gửi lại cùng yêu cầu không nhân đôi đề nghị.
- Không có đề nghị hoàn 200.000 ĐV cho bên bảo trợ.
- Mọi bản mới liên kết được bản nguồn và quyết định duyệt đúng phiên bản.
- Người xem bị giới hạn đúng vai trò; kết quả, lịch hẹn và lượt không bị xóa theo thao tác tài chính.
- Màn hình không tuyên bố “đã hoàn tiền”; các bằng chứng thu gốc không bị viết đè.

### 7.5. Những lựa chọn thiết kế cần giải thích được

1. **Giữ bằng chứng thu và bảng nghĩa vụ thành hai tập riêng.** Nếu thay tổng thu lịch sử 800.000 bằng nghĩa vụ mới 400.000 ĐV, người đối soát sẽ mất căn cứ giải thích đề nghị hoàn 400.000 ĐV. Do đó bản thu vẫn nguyên vẹn, còn `PHANBO-MP-A7/v2` diễn tả nghĩa vụ hiện dùng.
2. **Duyệt theo bản nháp xác định, không chỉ theo mã hồ sơ.** Liên kết `DUYET-MP-K6` với `DIEUCHINH-MP-A7/v2` giúp phân biệt bản đã duyệt với bản tính lại. Nếu nội dung thay đổi, cần kiểm tra và duyệt lại bản thay đổi, không mượn quyết định cũ.
3. **Đối chiếu từng bên và từng dòng trước khi cộng tổng.** Bằng chứng thu của bên bảo trợ chỉ nằm ở B; vì thế mức giảm 200.000 ĐV của A phải giảm phần chờ thu, không sinh đề nghị hoàn cho bên này. Cùng một tổng giảm 600.000 ĐV nhưng chia sai hai loại đầu ra vẫn là sai nghiệp vụ.
4. **Tách kết thúc hành chính khỏi trạng thái đề nghị hoàn.** Việc đối soát bộ phiên bản đã đạt không cho phép giao diện đổi đề nghị đang chờ thành “đã hoàn tiền”. Bản xem cho người bệnh chỉ hiển thị phần nghĩa vụ 300.000 ĐV và đề nghị 400.000 ĐV của họ, không kèm chi tiết nội bộ của bên bảo trợ.

### 7.6. Bộ kiểm thử chấp nhận đầu-cuối

Các điều kiện dưới đây dùng đúng đầu vào mục 7.1 và đầu ra mục 7.2–7.3, chỉ kiểm chứng mô hình hành chính.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | Căn cứ `HUY-MP-T3`, bản nguồn `v1` và `CS-MP-v3` hợp lệ; người duyệt khác người lập | Duyệt đúng `DIEUCHINH-MP-A7/v2`, kiểm tra đủ bộ hiện vật rồi phát hành hành chính | `PHANBO-MP-A7/v2` là bản hiện dùng; A bằng 0, B giữ 400.000 ĐV; bản `v1` và bằng chứng thu 800.000 ĐV vẫn truy được |
| AC-02 | Cùng bộ điều chỉnh vừa phát hành | Đối chiếu ảnh hưởng từng bên | Chỉ có đề nghị 400.000 ĐV cho người bệnh và giảm chờ thu 200.000 ĐV cho bên bảo trợ; đối soát đạt, đề nghị hoàn vẫn đang chờ |
| AC-03 | Đề nghị 400.000 ĐV còn hiệu lực đã phủ toàn bộ phần được xác định của A | Nhận lại yêu cầu cùng người bệnh, dòng A, nguồn và căn cứ, dù mã gửi mới | Nhận diện trùng phạm vi, trả tham chiếu hồ sơ hiện có; không tạo thêm đề nghị hoặc giảm nghĩa vụ lần nữa |
| AC-04 | Bản nháp đang chờ phát hành dựa trên `v1`, nhưng bản nguồn hiện dùng đã đổi do một điều chỉnh khác | Kiểm tra phiên bản nguồn | Dừng phát hành bản nháp cũ, giữ lịch sử, mở đối chiếu và yêu cầu duyệt bản tính lại; không lấy phê duyệt cũ áp vào số liệu mới |
| AC-05 | Bản phân bổ dự kiến đã lưu nhưng đề nghị hoàn cần thiết còn thiếu | Người dùng thử kết thúc hồ sơ | Hiển thị chưa hoàn tất và hiện vật còn thiếu; không báo đối soát đạt. Thử lại phải kiểm tra bản đã có để không nhân đôi |
| AC-06 | Nhân sự tiếp nhận chỉ được xem tiến độ, không được phê duyệt | Người này thử phê duyệt bộ điều chỉnh | Từ chối theo quyền, giữ bản nguồn và ghi dấu vết kết quả; không cấp thêm quyền chỉ vì yêu cầu đang chờ |

## 8. Nhánh ngoại lệ cần thiết kế trước

| Ngoại lệ | Rủi ro nếu xử lý tắt | Cách xử lý hành chính trong mô hình |
|---|---|---|
| Chỉ hủy một phần số lượng | Giảm toàn bộ giá trị dòng | Gắn số lượng được hủy và quy tắc phân bổ giả lập đã duyệt; thiếu dữ kiện thì chờ xác minh |
| Có nhiều bằng chứng thu cho cùng dòng | Đề nghị hoàn lặp hoặc vượt phần có thể gắn nguồn | Liệt kê nguồn và phần đã được sử dụng trong đề nghị còn hiệu lực |
| Có yêu cầu điều chỉnh đang chờ | Hai hồ sơ cùng làm giảm một nghĩa vụ | Cảnh báo trùng phạm vi, kiểm tra hồ sơ hiện có; không tự mở hai bản chính thức |
| Bản phân bổ nguồn vừa đổi | Duyệt trên số liệu đã cũ | Chặn phát hành theo phiên bản cũ, trả lại để đối chiếu và phê duyệt bản mới |
| Đã có kết quả hoặc có bản kết quả sửa | Xóa dấu vết để hợp thức hóa hủy | Giữ kết quả và lịch sử; yêu cầu căn cứ xử lý vận hành riêng, không tự sửa nội dung |
| Hồ sơ định danh nghi trùng | Gắn đề nghị hoàn sai chủ thể | Tạm dừng, chờ xác minh định danh theo quy trình riêng có quyền duyệt |
| Bên bảo trợ thay đổi phản hồi | Đẩy phần giảm/từ chối sang người bệnh | Tách thành yêu cầu xác minh phân bổ; không tự dịch chuyển nghĩa vụ |
| Chính sách mới xuất hiện giữa chừng | Tính lại âm thầm, mất căn cứ quyết định cũ | Kiểm tra căn cứ hiệu lực và quyết định chuyển tiếp giả lập |
| Hủy lại yêu cầu đã duyệt nhưng chưa phát hành | Tạo phiên bản không còn nhu cầu | Ghi quyết định dừng theo quyền, giữ lịch sử phê duyệt và lý do không phát hành |
| Phát hiện sai sau phát hành | Sửa bản cũ khiến đối soát mất nguồn gốc | Mở yêu cầu kế tiếp có liên kết thay thế và đánh giá ảnh hưởng |

Nếu tổng đề nghị hoàn còn hiệu lực đã bao phủ 400.000 ĐV trong tình huống trên, một yêu cầu lặp lại không được tạo thêm 400.000 ĐV. Nếu số liệu nguồn không giải thích được chênh lệch, không ép về 0 bằng cách tạo một dòng “điều chỉnh khác” không có căn cứ.

## 9. Lỗi thường gặp và cách sửa

**Gộp “hủy dịch vụ” và “hoàn tiền” thành một trạng thái.** Do dùng chung một nhãn kết thúc, màn hình có thể báo đã trả tiền ngay sau khi hủy dòng dịch vụ, dù chỉ mới có đề nghị hành chính. Sửa bằng các vòng đời riêng, liên kết bằng mã hồ sơ và bản nguồn. Chỉ hiển thị kết luận mà bằng chứng hiện có hỗ trợ.

**Sửa số trên phiếu thu gốc cho khớp nghĩa vụ mới.** Cách làm này đánh đồng nghĩa vụ hiện dùng với số đã ghi nhận thu, khiến chênh lệch không còn truy được nguồn. Sửa thiết kế bằng quan hệ phiên bản và hiện vật điều chỉnh riêng. Bằng chứng lịch sử và nghĩa vụ hiện tại trả lời hai câu hỏi khác nhau.

**Chỉ kiểm tổng, bỏ qua từng bên.** Tổng đúng vẫn có thể che việc người bệnh bị gán thêm phần của bên bảo trợ. Kiểm từng bên, từng dòng và nguồn thu trước khi cộng tổng.

**Dùng chính sách mới nhất nhưng chưa duyệt.** Việc chỉ so số phiên bản có thể làm bản tính thay đổi theo một bản nháp chưa có căn cứ áp dụng. Thêm kiểm tra phạm vi, phê duyệt và căn cứ hiệu lực giả lập. Lưu phiên bản được dùng cho chính hồ sơ, không chỉ liên kết tới một trang có thể thay đổi.

**Cho mọi nhân viên xem toàn bộ gói hồ sơ.** Gộp quyền xem tiến độ với quyền xem chi tiết sẽ làm lộ dữ liệu ngoài nhiệm vụ được giao. Thiết kế bản xem theo nhiệm vụ, phân biệt quyền xem số tổng với quyền xem nguồn chi tiết. Không cần đọc kết quả lâm sàng để kiểm một phép cộng trong bảng phân bổ.

**Đánh dấu hoàn tất khi lưu mới được một phần.** Nếu thành công của một hiện vật bị hiểu là thành công của cả bộ, đối soát sẽ bỏ sót đề nghị chưa tạo hoặc còn gắn nguồn cũ. Thêm trạng thái chưa hoàn tất, khả năng đọc danh sách thiếu và kiểm tra chống tạo lặp khi thử lại. Không dùng thông báo thành công chung nếu còn ngoại lệ.

## 10. Bài thực hành

Mỗi bài dưới đây là **một ca độc lập**, không cộng số liệu hay dùng hồ sơ của ca khác. Chỉ có hiện vật hành chính giả lập, không có giao dịch thật; các đơn vị ĐV không phải tiền thật. Nếu đề không nói khác, định danh đã được xác minh và không có kết quả dịch vụ cần xử lý.

### Bài 1 — Hủy toàn bộ một dòng đã thu một phần theo bên chịu

Dùng đúng mô hình giả lập và quy tắc của bài, nhưng coi đây là một ca độc lập, không cộng với mục 7.

Một dòng dịch vụ X có nghĩa vụ 900.000 ĐV: người bệnh 500.000 và bên bảo trợ 400.000. Bằng chứng thu mô phỏng đã xác nhận của người bệnh là 500.000 ĐV; bên bảo trợ chưa có bằng chứng thu. Căn cứ đã chấp thuận hủy toàn bộ X. Không có dòng khác, đề nghị hoàn trước đó hoặc điều chỉnh đồng thời. Chính sách `CS-MP-v3` đã được chỉ định đang áp dụng cho ca này.

1. Lập bảng nghĩa vụ trước/sau và ảnh hưởng cho từng bên.
2. Xác định số đề nghị hoàn, phần chờ thu được giảm và bằng chứng nào phải giữ nguyên.
3. Nêu ba liên kết tối thiểu để truy từ bản phân bổ mới về căn cứ.
4. Sau khi bộ điều chỉnh phát hành, một yêu cầu giống hệt được gửi lại với cùng phạm vi. Hệ thống cần kiểm tra gì?
5. `CS-MP-v4` mới được tạo nhưng còn nháp. Có tự thay phiên bản của hồ sơ không? Vì sao?

### Bài 2 — Hủy một phần số lượng, phân bổ nguồn không đều

Ca `HS-MP-E2` có một dòng Y gồm 4 đơn vị, mỗi đơn vị 100.000 ĐV: người bệnh chịu 60.000, bên bảo trợ chịu 40.000. Chính sách giả lập đã duyệt `CS-MP-v3` được chỉ định đang áp dụng cho ca, cho phép giảm đúng nghĩa vụ của số đơn vị được chấp thuận hủy. Căn cứ `HUY-MP-E2` chỉ hủy đơn vị số 3 và 4; đơn vị số 1 và 2 giữ nguyên. Bản phân bổ nguồn là `PHANBO-MP-E2/v1`.

Bằng chứng thu người bệnh là 240.000 ĐV, gắn 60.000 vào mỗi đơn vị. Bằng chứng thu bên bảo trợ là 80.000 ĐV, chỉ gắn vào đơn vị số 1 và 2, mỗi đơn vị 40.000. Phần 80.000 ĐV của bên bảo trợ ở đơn vị số 3 và 4 chưa thu. Không có đề nghị hoàn hay điều chỉnh khác.

**Đầu ra:** lập bảng trước/sau, mức giảm nghĩa vụ, số đề nghị hoàn và phần chờ thu được giảm theo từng bên. Ghi hai phép kiểm chứng minh số liệu cân đối; chỉ rõ những bằng chứng cũ phải giữ và vì sao không được lấy phần thu của đơn vị số 1–2 làm nguồn hoàn cho đơn vị số 3–4.

### Bài 3 — Mã yêu cầu mới nhưng phạm vi đã được xử lý

Ca `HS-MP-E3` có một dòng Z: người bệnh chịu và đã ghi nhận thu giả lập 300.000 ĐV, bên bảo trợ bằng 0. Căn cứ `HUY-MP-E3` chấp thuận hủy toàn bộ Z, dùng chính sách giả lập đã duyệt `CS-MP-v3` được chỉ định đang áp dụng. Bộ điều chỉnh đã phát hành hành chính: `PHANBO-MP-E3/v2` là bản hiện dùng, nghĩa vụ Z bằng 0; `v1` được giữ lịch sử. Đề nghị `DN-MP-E3/v1` 300.000 ĐV còn hiệu lực, đang chờ, đã phủ toàn bộ phần thu của Z. Không có tác động tiền thật.

Một yêu cầu có **mã gửi mới** đến, nhưng vẫn cùng chủ thể giả lập, dòng Z, nguồn thu và căn cứ hủy; yêu cầu còn tham chiếu bản nguồn `v1`. Người lập muốn tạo thêm đề nghị 300.000 ĐV vì mã gửi không trùng.

**Đầu ra:** viết một quyết định xử lý có hai kiểm tra riêng: trùng phạm vi và bản nguồn lỗi thời. Nêu tham chiếu cần trả cho người có quyền, trạng thái đề nghị được giữ, số đề nghị mới được phép tạo và tối thiểu bốn nội dung dấu vết cần lưu. Không coi nghĩa vụ hiện bằng 0 là căn cứ xóa bằng chứng thu cũ.

### Bài 4 — Bộ hiện vật lưu dở và giới hạn quyền khi thử lại

Ca `HS-MP-E4` có một dòng W, bản nguồn hiện dùng `PHANBO-MP-E4/v1`: người bệnh chịu 200.000 ĐV, bên bảo trợ chịu 300.000 ĐV. Bằng chứng thu tương ứng 200.000 và 100.000 ĐV, đều gắn đúng W; phần bên bảo trợ chưa thu là 200.000 ĐV. Căn cứ `HUY-MP-E4` chấp thuận hủy toàn bộ W. Không có dòng khác, điều chỉnh đồng thời hoặc đề nghị hoàn trước bộ này.

`CS-MP-v3` là chính sách giả lập đã duyệt được chỉ định đang áp dụng cho ca; `v4` còn nháp, chưa có quyết định chuyển tiếp. Nhân sự lập A đã tạo nháp `DC-MP-E4/v1`, người B có quyền đã duyệt đúng nháp đó. Khi lưu bộ đầu ra, bản phân bổ dự kiến `PHANBO-MP-E4/v2` đã lưu nhưng **chưa công bố là bản hiện dùng**; đề nghị của người bệnh 200.000 ĐV đã lưu; đề nghị của bên bảo trợ còn thiếu do lỗi lưu. Không có thay đổi nội dung nháp sau phê duyệt và nguồn hiện dùng vẫn là `v1`. Nhân sự tiếp nhận C chỉ có quyền xem tiến độ ca được giao.

**Đầu ra:**

1. Tính bộ đầu ra đầy đủ theo từng bên và lập bảng hiện vật đã có/còn thiếu.
2. Mô tả trạng thái trước và sau khi khôi phục đủ bộ; nêu vì sao chưa được báo đối soát đạt ngay khi mới lưu bản phân bổ dự kiến.
3. Viết năm tiêu chí chấp nhận cho việc thử lại, bao gồm chống tạo lặp, kiểm nguồn/nháp được duyệt, chính sách, quyền và điểm kết thúc không tác động tiền thật.
4. Nêu C được xem gì và có được tự phê duyệt hoặc xem lịch sử chi tiết ngoài quyền hay không.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án sau khi làm đủ bốn bài</summary>

**Bài 1**

- Nghĩa vụ sau hủy của cả hai bên đều bằng 0. Tổng giảm 900.000 ĐV, trong đó người bệnh 500.000 và bên bảo trợ 400.000.
- Đề nghị hoàn hành chính cho người bệnh là 500.000 ĐV. Phần chờ thu của bên bảo trợ giảm 400.000 ĐV; không có đề nghị hoàn cho bên bảo trợ.
- Bằng chứng thu giả lập 500.000 ĐV của người bệnh và bản phân bổ cũ được giữ nguyên trong lịch sử. Không sửa thành 0.
- Các liên kết cần có gồm bản phân bổ nguồn, căn cứ hủy, quyết định duyệt đúng bản điều chỉnh; đồng thời lưu phiên bản chính sách và liên kết bản kế tiếp.
- Yêu cầu gửi lại phải được nhận diện theo phạm vi nghiệp vụ, nguồn và hồ sơ còn hiệu lực, không chỉ theo một mã yêu cầu mới. Không sinh đề nghị hoàn thứ hai cho cùng phần đã bao phủ.
- Không tự dùng `v4`: bản còn nháp chưa phải phiên bản được phê duyệt đang áp dụng cho hồ sơ. Giữ căn cứ `v3` theo giả định đề bài.

**Bài 2**

| Bên | Nghĩa vụ trước | Nghĩa vụ sau | Giảm nghĩa vụ | Đề nghị hoàn | Giảm chờ thu |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 240.000 | 120.000 | 120.000 | 120.000 | 0 |
| Bên bảo trợ | 160.000 | 80.000 | 80.000 | 0 | 80.000 |
| Tổng (ĐV) | 400.000 | 200.000 | 200.000 | 120.000 | 80.000 |

- Chỉ đơn vị số 3–4 bị hủy nên tổng giảm bằng `2 × 100.000 = 200.000` ĐV; `400.000 − 200.000 = 200.000` ĐV còn lại ở đơn vị số 1–2.
- Tổng bằng chứng thu 320.000 ĐV bằng nghĩa vụ còn lại 200.000 cộng đề nghị hoàn 120.000 ĐV, trong giả định của đề không có đề nghị khác và các nghĩa vụ giữ lại đã đủ bằng chứng thu. Đây là đối chiếu mô hình, không phải ghi nhận đã chi.
- Giữ bản `v1` và cả hai bằng chứng thu; bản mới giảm đúng hai đơn vị. Phần thu 80.000 ĐV của bên bảo trợ vẫn bao phủ nghĩa vụ đơn vị số 1–2, không phải phần thừa do hủy đơn vị số 3–4. Không được chuyển phạm vi nguồn để tự tạo đề nghị hoàn.

**Bài 3**

- Nhận diện trùng bằng chủ thể, dòng, căn cứ, bản nguồn và phần thu đã được đề nghị còn hiệu lực bao phủ, không chỉ so mã gửi. Đồng thời xác định `v1` không còn là bản hiện dùng, vì vậy không phát hành một điều chỉnh mới dựa trên bản đó.
- Trả tham chiếu bộ điều chỉnh đã có, `PHANBO-MP-E3/v2` và `DN-MP-E3/v1` theo quyền; giữ đề nghị ở trạng thái đang chờ, không tuyên bố đã hoàn tiền. Số đề nghị mới được tạo là **0**, số tăng thêm về đề nghị hoàn là **0 ĐV**.
- Dấu vết tối thiểu gồm người gửi hoặc vai trò được xác thực, mã gửi mới, phạm vi được yêu cầu, bản nguồn được gửi kèm, bản hiện dùng, hồ sơ/đề nghị đã bao phủ và kết quả chặn trùng/lỗi thời. Giữ số thứ tự sự kiện riêng để truy diễn biến; không sửa hay xóa lịch sử cũ.
- Nghĩa vụ hiện bằng 0 không làm mất ý nghĩa của bằng chứng thu 300.000 ĐV: nó vẫn giải thích nguồn của đề nghị đang chờ.

**Bài 4**

| Hiện vật/ảnh hưởng | Kết quả cần có (ĐV nếu là số liệu) | Hiện trạng đầu vào |
|---|---|---|
| Bản phân bổ kế tiếp | Nghĩa vụ W bằng 0 cho cả hai bên; giảm tổng 500.000 | `v2` đã lưu, chưa công bố hiện dùng |
| Đề nghị người bệnh | 200.000, gắn đúng nguồn và nháp đã duyệt | Đã có, giữ mã và không tạo lặp |
| Đề nghị bên bảo trợ | 100.000, chỉ bằng phần thu mô phỏng liên quan | Còn thiếu |
| Giảm phần chờ thu bên bảo trợ | 200.000; không biến thành đề nghị hoàn | Phải có hiện vật kiểm chứng trước khi kết thúc |
| Liên kết, duyệt và đối soát | Nối bản nguồn, căn cứ, nháp được duyệt và chính sách | Kiểm đủ cả bộ, không suy đạt chỉ từ bản phân bổ |

- Trước khôi phục: bộ chưa hoàn tất, có ngoại lệ thiếu đề nghị; `v1` vẫn là bản hiện dùng, `v2` là bản dự kiến chưa công bố. Sau khôi phục và kiểm đủ nguồn, quyền, số liệu, liên kết: công bố bản hành chính kế tiếp, đối soát đạt, hai đề nghị vẫn đang chờ. Bằng chứng thu lịch sử tổng 300.000 ĐV và bản gốc giữ nguyên.
- Năm tiêu chí chấp nhận: **(1)** thử lại nhận diện hiện vật đã có, không nhân đôi `v2` hoặc đề nghị người bệnh, chỉ hoàn thiện phần còn thiếu; **(2)** đối chiếu lại nguồn hiện dùng `v1` và nháp `DC-MP-E4/v1` đã duyệt, chặn nếu khác dữ kiện; **(3)** giữ `CS-MP-v3`, không tự chọn bản nháp `v4`; **(4)** chỉ vai trò được phép hoàn thiện/công bố, C bị chặn nếu thử phê duyệt; **(5)** chỉ công bố hoàn tất sau khi cả bộ đạt, vẫn ghi đề nghị đang chờ và không phát sinh giao dịch thật. Năm điều kiện này ngăn việc khôi phục lỗi biến thành thay đổi nghiệp vụ chưa được duyệt.
- C được xem mã ca và tiến độ trong phạm vi được giao, chẳng hạn nhãn “chưa hoàn tất, chờ bộ phận phụ trách”. C không được tự phê duyệt, xem nguồn thu hoặc lịch sử chi tiết ngoài quyền, cũng không được đọc kết quả lâm sàng không liên quan. Quyền xem tiến độ không bao hàm quyền sửa hồ sơ.

Các con số chỉ phục vụ đối chiếu hành chính mô phỏng; không có hoàn tiền thật.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao hủy một dòng chỉ định không tự hủy lịch hẹn, xóa lượt hoặc sửa kết quả?
2. “Mới nhất”, “đã phê duyệt” và “được áp dụng cho hồ sơ” khác nhau ở điểm nào?
3. Một số tổng giảm nghĩa vụ đúng có đủ để kết luận phân bổ từng bên đúng không? Vì sao?
4. Tại sao người lập không đồng thời là người duyệt, dù hệ thống lưu đủ mã người thực hiện?
5. Dấu vết nguồn gốc của một bản điều chỉnh và nhật ký ai đã truy cập bản đó trả lời hai câu hỏi gì khác nhau?
6. Nếu xuất hiện kết quả đã có bản sửa trong khi hồ sơ điều chỉnh đang mở, BA có thể cho xóa bản cũ để khớp trạng thái hủy không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Đây là các đối tượng có vòng đời và phạm vi riêng. Căn cứ hủy một dòng chỉ cho phép điều chỉnh phạm vi đã duyệt; lịch hẹn, lượt và kết quả vẫn phải được bảo toàn hoặc xử lý bằng quy trình vận hành riêng có thẩm quyền.
2. “Mới nhất” nói về thứ tự phiên bản; “đã phê duyệt” nói về quyết định; “được áp dụng cho hồ sơ” còn cần phù hợp phạm vi và căn cứ hiệu lực giả lập. Một bản nháp mới hơn không đủ điều kiện thay thế phiên bản đã được chỉ định cho hồ sơ.
3. Không. Một bên có thể bị giảm ít hơn trong khi bên kia bị giảm nhiều hơn mà tổng không đổi. Phải so nghĩa vụ và nguồn thu theo từng bên, từng dòng, rồi mới kiểm tổng.
4. Phân tách vai trò tạo kiểm tra độc lập trước khi phát hành; chỉ biết ai đã làm không ngăn được người đó tự duyệt sai sót của mình. Nhật ký bổ sung khả năng truy vết chứ không thay thế ràng buộc quyền.
5. Nguồn gốc giải thích bản hiện tại được tạo hoặc sửa từ bản nào, bằng hoạt động và quyết định nào. Nhật ký truy cập giải thích ai đã xem hoặc thao tác, kết quả được cho phép hay bị từ chối. Cần cả hai khi kiểm tra phiên bản và sử dụng dữ liệu đúng quyền.
6. Không. Giữ cả chuỗi phiên bản và liên kết kết quả, mở ngoại lệ để người có thẩm quyền xem xét ảnh hưởng vận hành. Hồ sơ điều chỉnh hành chính không được sửa nội dung lâm sàng hoặc xóa lịch sử để hợp thức hóa hủy.

</details>

## 12. Checklist nghiệm thu

- [ ] Đã gọi đúng tên người bệnh giả lập, lịch hẹn, lượt, chỉ định, kết quả và hiện vật hành chính, không đánh đồng các đối tượng.
- [ ] Phạm vi hủy nằm ở đúng dòng, đúng số lượng và đúng phiên bản.
- [ ] “Đang áp dụng” được gắn với phiên bản chính sách giả lập đã duyệt cho hồ sơ, không suy ra quy định thực tế.
- [ ] Mỗi bên có nghĩa vụ trước/sau, nguồn thu liên quan và ảnh hưởng riêng.
- [ ] Khoản chưa thu chỉ được giảm khỏi phần chờ thu, không bị biến thành đề nghị hoàn.
- [ ] Bản gốc còn nguyên; bản mới, căn cứ và quyết định duyệt nối được với nhau.
- [ ] Người đề nghị, người duyệt và người đối soát có quyền được mô tả rõ.
- [ ] Đã chặn xử lý trùng phạm vi, bản nguồn lỗi thời và phát hành khi bộ hiện vật chưa đầy đủ.
- [ ] Trạng thái hồ sơ hành chính không bị diễn đạt thành tiền đã được hoàn.
- [ ] Không có hướng dẫn chẩn đoán, điều trị, ghi sổ, thuế, thủ tục pháp lý, hóa đơn thật hoặc giao dịch tiền thật.

**Kết luận:** điều chỉnh chứng từ trong phạm vi bài học là làm cho một tập hiện vật hành chính giả lập nhất quán với căn cứ hủy đã duyệt, trong khi giữ nguyên lịch sử. Chất lượng phân tích nằm ở phạm vi rõ, nghĩa vụ từng bên rõ, đúng phiên bản được áp dụng và mọi thay đổi đều truy được nguồn gốc.

## 13. Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để tra cứu mô hình thông tin, quan hệ và truy vết; **không phải** căn cứ xác nhận `CS-MP-v3`, quy trình hoàn tiền, thủ tục hóa đơn hay quy định tài chính thực tế. Bài dùng bản FHIR R4 v4.0.1 cố định để tham chiếu khái niệm, không yêu cầu triển khai kỹ thuật hoặc gửi dữ liệu ra ngoài.

1. [HL7 FHIR R4 — Account, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/account.html): tra vai trò của hồ sơ theo dõi tài chính và các bên chịu trách nhiệm; lưu ý Account không tự chứa toàn bộ thông tin chi tiết về khoản thu hay điều chỉnh. Dùng để đối chiếu việc tách các hiện vật trong bài, không suy ra công thức hoàn thực tế.
2. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tra cách mô tả nguồn, tác nhân và hoạt động tạo/sửa một phiên bản; hỗ trợ phân tích liên kết từ bản điều chỉnh về bản nguồn và quyết định liên quan.
3. [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html): tra mục đích nhật ký sự kiện, quyết định kiểm soát truy cập và bảo vệ tính toàn vẹn nhật ký; đối chiếu yêu cầu ghi nhận thao tác và tách quyền xem lịch sử khỏi quyền sửa hồ sơ.
4. [HL7 FHIR R4 — Financial Module, Security and Privacy](https://hl7.org/fhir/R4/financial-module.html): tra bối cảnh bảo vệ thông tin tài chính gắn với y tế; tham chiếu khi giới hạn dữ liệu trong bản xem người bệnh, bên bảo trợ và nhân sự nội bộ. Không dùng nguồn này để biến mô hình giả lập thành quy trình thanh toán hay bảo hiểm thật.
