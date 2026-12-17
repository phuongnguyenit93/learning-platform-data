# Kiểm tra đầy đủ trường dữ liệu và tệp báo cáo trước phát hành

> **Trọng tâm bài học:** Thiết kế cổng kiểm tra hành chính để chứng minh đúng trường, quan hệ, nguồn, phiên bản tệp và quyền của một gói kết quả trước phát hành. **Nguyên tắc cốt lõi:** Kết quả “Đạt” chỉ gắn với ảnh chụp đầu vào và bộ quy tắc đã kiểm; kiểm tra không thay cho phê duyệt, phát hành hoặc ACK.

## Mục tiêu học tập

- Phân biệt ít nhất bốn kết luận: đủ đầu vào kiểm tra, đạt hành chính, được duyệt và đã nhận ACK theo hợp đồng.
- Lập ma trận kiểm tra cho trường hành chính, quan hệ, nguồn, phiên bản, manifest và quyền; chỉ ra bằng chứng cho từng kết luận.
- Đối chiếu hai tệp theo mã, phiên bản và dấu vân tay, phát hiện trường hợp đủ số tệp nhưng vẫn phải chặn.
- Thiết kế việc vô hiệu hóa kết luận kiểm tra khi đầu vào thay đổi, giữ nguyên lịch sử và gắn quyết định mới với ảnh chụp mới.
- Viết điều kiện nghiệm thu cho cổng phát hành và ACK, đồng thời đối chiếu phí giả lập độc lập với tình trạng gói kết quả.

## 1. Phạm vi: kiểm tra gói kết quả ở góc độ vận hành

Trong quản lý kết quả, một bản ghi có chữ “hoàn thành” chưa chứng minh rằng gói sẽ phát hành có đủ trường hành chính, tham chiếu đúng đối tượng, đính kèm đúng tệp hoặc được phép chuyển cho đúng người nhận. Công việc của BA là làm rõ **đủ theo bộ quy tắc nào, đúng phiên bản nào, ai xác nhận, bằng chứng nằm ở đâu và điều gì xảy ra khi không đạt**.

Bài này thuộc nghiệp vụ vận hành dữ liệu y tế từ hồ sơ, lịch, lượt, chỉ định, kết quả tới viện phí/bảo hiểm. Các phương pháp BA tổng quát đã có ở BUSINESS_ANALYSIS; ở đây chỉ áp dụng chúng vào cổng kiểm tra hành chính trước phát hành kết quả.

> Tất cả mã, dữ liệu, tệp, số tiền và quy tắc dưới đây đều giả lập. “Kiểm tra đầy đủ” chỉ nói về cấu trúc hành chính, quan hệ, phiên bản, nguồn, quyền và tệp theo manifest mô phỏng. Không kiểm tra, yêu cầu bổ sung hoặc diễn giải chỉ số lâm sàng; không đánh giá kỹ thuật mẫu, xét nghiệm, chẩn đoán hay điều trị. Nếu có bước thẩm quyền chuyên môn trong quy trình thực tế, hệ thống chỉ theo dõi trạng thái và bằng chứng ủy quyền của bước đó, không thay người có thẩm quyền đánh giá nội dung.

Người học cần phân biệt được bốn kết luận:

- **Đủ điều kiện kiểm tra:** đầu vào có thể được đóng thành một ảnh chụp nhất quán để kiểm tra.
- **Đạt kiểm tra hành chính:** ảnh chụp đó đáp ứng bộ quy tắc áp dụng.
- **Được phê duyệt phát hành:** một hành vi có thẩm quyền riêng, trên đúng ảnh chụp đã đạt.
- **Đã chuyển và nhận xác nhận:** các sự kiện phân phối sau phát hành, không được suy ra từ kết quả kiểm tra.

Một kết luận không tự động thay thế kết luận kế tiếp.

## 2. Những đối tượng phải tách bạch

| Đối tượng | Câu hỏi nghiệp vụ | Không được đồng nhất với |
|---|---|---|
| Hồ sơ giả lập | Gói này thuộc đúng chủ thể hành chính nào? | Lịch, lượt tiếp nhận hoặc một tệp có cùng tên |
| Lịch hẹn | Có kế hoạch tiếp nhận nào liên quan? | Bằng chứng lượt đã xảy ra hoặc kết quả đã có |
| Lượt tiếp nhận | Gói được xử lý trong ngữ cảnh lượt nào? | Hồ sơ tổng thể hoặc hóa đơn |
| Chỉ định/yêu cầu dịch vụ | Kết quả này trả cho yêu cầu nào, phiên bản nào? | Tệp báo cáo hoặc quyền truy cập của người nhận |
| Bản ghi kết quả | Danh tính nghiệp vụ, phiên bản và trạng thái đang xét là gì? | Tất cả tệp mang tên “báo cáo” trong thư mục |
| Tệp báo cáo | Biểu diễn tệp nào thuộc đúng gói phát hành? | Một đường dẫn còn mở được hoặc một tên tệp giống mẫu |
| Gói phát hành | Tập phiên bản dữ liệu, manifest, phạm vi người nhận và quyết định được cố định | Bản ghi kết quả đang tiếp tục được chỉnh sửa |
| Bản ghi viện phí/bảo hiểm | Ai chịu khoản nào, đã thu bao nhiêu, còn phải thu bao nhiêu? | Điều kiện đủ của trường hành chính hay ACK |

Quan hệ cần được kiểm tra theo mã định danh và phiên bản được hệ thống quản lý. Tên hiển thị, tên tệp hoặc thời điểm gần nhau chỉ hỗ trợ con người tra cứu, không đủ để thay quan hệ chính thức.

Ví dụ, hai tệp cùng tên `bao-cao.pdf` có thể thuộc hai bản ghi khác nhau. Ngược lại, một gói có thể có tên tệp khác quy ước hiển thị nhưng vẫn đúng mã tệp, phiên bản và dấu vân tay được manifest chấp nhận. Quy tắc có bắt buộc tên tệp hay không phải được quy định riêng, không tự suy đoán.

## 3. “Đầy đủ” là một hợp đồng dữ liệu có phiên bản

### 3.1. Bộ quy tắc không chỉ là danh sách ô bắt buộc

Giả sử đơn vị vận hành mô phỏng ban hành `RULE-ADM-07/v3`. Mỗi quy tắc cần có:

| Thành phần | Ví dụ giả lập | Vì sao cần |
|---|---|---|
| Mã quy tắc | `ADM-FIELD-01` | Tra cứu được chính xác lỗi và lịch sử quyết định |
| Phạm vi áp dụng | Loại gói `GOI-HC-A`, cơ sở `CS-MO-PHONG-01` | Không áp nhầm quy tắc của gói khác |
| Điều kiện bắt buộc | Luôn có, hoặc chỉ khi có phụ lục hành chính | Tránh biến “không áp dụng” thành “thiếu” |
| Dữ liệu đầu vào | Trường, quan hệ, phiên bản hoặc mục manifest | Biết đang kiểm tra gì |
| Kết quả đạt | Có giá trị hợp lệ theo danh mục giả lập | Không chấp nhận mọi chuỗi khác rỗng |
| Mức chặn | Chặn phát hành hoặc cảnh báo phải được xử lý | Không bỏ qua lỗi bằng cảm tính |
| Người xử lý và phê duyệt | Người lập gói; người duyệt ngoại lệ được phân quyền | Không để người phát hiện tự cấp quyền cho mình |
| Bằng chứng | Mã lần kiểm tra, tham chiếu dữ liệu và quyết định | Có thể giải thích lại kết quả |

Trong mô hình bài học, các lỗi quan hệ chủ thể, sai phiên bản tệp, sai nguồn được phép hoặc thiếu quyền người nhận đều là lỗi chặn. Chúng không được miễn chỉ để đạt tiến độ.

Các loại trường hành chính có thể gồm `recordId`, `recordVersion`, `requestRef`, `visitRef`, `subjectRef`, `sourceRef`, `manifestRef` và mã đơn vị chịu trách nhiệm. Danh sách này là mô hình giả lập, không phải danh mục dữ liệu bắt buộc cho mọi cơ sở hay mọi chuẩn tích hợp.

### 3.2. Thiếu, rỗng, không áp dụng và chưa xác minh là các việc khác nhau

| Giá trị quan sát | Cách hiểu trong quy trình mô phỏng | Cách xử lý |
|---|---|---|
| Không có trường bắt buộc | Thiếu dữ liệu cấu trúc | Chặn, chuyển đúng đầu mối bổ sung |
| Có trường nhưng chuỗi rỗng hoặc chỉ khoảng trắng | Chưa cung cấp giá trị sử dụng được | Không coi là đã đủ |
| Có mã ngoài danh mục cho phép | Có dữ liệu nhưng không phù hợp quy tắc | Yêu cầu sửa hoặc xác minh nguồn danh mục |
| Có trạng thái “không áp dụng” được phép | Điều kiện yêu cầu trường không xảy ra | Ghi mã lý do và bằng chứng điều kiện |
| Có giá trị nhưng nguồn chưa xác minh | Chưa đủ căn cứ kết luận đúng nguồn | Giữ chờ xác minh, không tự đổi thành đạt |
| Không đọc được vì thiếu quyền | Không có khả năng kiểm tra trong phạm vi được cấp | Báo lỗi quyền, không gắn nhãn “không có dữ liệu” |

Không điền `0`, `N/A`, tên người thao tác hoặc giá trị của gói trước chỉ để vượt qua kiểm tra khác rỗng. Đặc biệt, trường không thuộc phạm vi hành chính không được người lập gói tự suy luận hoặc bổ sung.

Nếu một trường được phép vắng mặt theo điều kiện, lưu **kết luận không áp dụng** kèm mã quy tắc và người xác nhận. Không biến vắng mặt có lý do thành một giá trị giả trông giống dữ liệu thật.

### 3.3. Gắn quy tắc với đúng thời điểm và phiên bản

Mỗi lần kiểm tra phải ghi nhận phiên bản quy tắc đã sử dụng. Nếu `RULE-ADM-07/v4` được ban hành, người vận hành cần biết quy định áp dụng từ thời điểm nào và có yêu cầu kiểm tra lại gói đang chờ duyệt hay không. Không tự sửa hồi tố dấu vết của lần kiểm tra theo v3.

Điểm quan trọng là **truy nguyên được quyết định theo quy tắc có hiệu lực cho lần đó**, không phải làm mọi lần kiểm tra cũ có cùng kết quả với quy tắc mới.

## 4. Năm nhóm kiểm tra hành chính trước phát hành

### 4.1. Nhóm A: trường và danh tính của gói

Kiểm tra sự hiện diện, định dạng hành chính và quan hệ giữa các trường:

1. Có mã bản ghi kết quả và phiên bản cụ thể.
2. Tham chiếu hồ sơ, lượt và yêu cầu trỏ đến đối tượng tồn tại, được phép sử dụng.
3. Các tham chiếu thuộc cùng ngữ cảnh nghiệp vụ đã được xác định.
4. Mã nguồn và đơn vị chịu trách nhiệm có trong danh mục được phê duyệt.
5. Những trường giả lập bắt buộc theo loại gói đã có, hoặc có kết luận không áp dụng được phép.

Một bản ghi có `subjectRef=HS-007` nhưng yêu cầu được tham chiếu lại thuộc `HS-099` là mâu thuẫn danh tính. Không chọn một trong hai theo “giá trị mới hơn”, không tự gộp hồ sơ để chữa lỗi cổng kiểm tra. Chuyển đúng quy trình xác minh hồ sơ và chỉ kiểm tra lại khi quan hệ đã được xử lý có thẩm quyền.

### 4.2. Nhóm B: phiên bản, trạng thái và nguồn

Một tham chiếu tồn tại vẫn có thể không thích hợp để phát hành:

- Bản ghi đang được sửa có thể chưa phải ứng viên được đề nghị duyệt.
- Phiên bản cũ đã bị thay thế không trở lại thành hiện hành chỉ vì tệp vẫn còn.
- Nguồn gửi phải được công nhận cho loại gói và phạm vi tổ chức đang xét.
- Dữ liệu nhập lại từ một tệp khác phải giữ được liên kết nguồn, người nhập và thời điểm ghi nhận.
- Một trường thay đổi sau kiểm tra có thể làm mất hiệu lực kết luận cũ.

Theo dõi nguồn là theo dõi **dữ liệu đến từ đâu và ai chịu trách nhiệm trong luồng vận hành**. Đó không phải sự xác nhận về độ đúng chuyên môn của nội dung kết quả.

Trong gói có sửa đổi, giữ liên kết `replacesVersion` hoặc quan hệ tương đương trong mô hình nội bộ. Không xóa dấu vết phiên bản cũ, không chuyển ACK của bản cũ sang bản mới.

### 4.3. Nhóm C: manifest và các tệp bắt buộc

**Manifest** ở đây là bảng kê được quản lý phiên bản, mô tả chính xác các tệp được phép và phải có trong gói. Nó không phải danh sách mọi tệp tìm thấy trong thư mục.

Mỗi mục nên xác định tối thiểu:

| Thuộc tính mô phỏng | Ý nghĩa |
|---|---|
| `entryId` | Danh tính mục trong manifest |
| `role` | Vai trò như báo cáo chính hoặc phụ lục hành chính |
| `requiredWhen` | Điều kiện bắt buộc của mục |
| `documentId` và `documentVersion` | Đúng đối tượng tệp và phiên bản cần dùng |
| `representationType` | Loại biểu diễn được chấp nhận trong mô hình |
| `expectedSize` | Kích thước dự kiến, dùng theo quy tắc của gói |
| `fingerprint` | Dấu vân tay để đối chiếu với tệp đã đăng ký |
| `sourceRef` | Nguồn có thẩm quyền cung cấp mục tệp |
| `audienceScope` | Phạm vi người nhận được phép có mục đó |

Dấu vân tay giúp đối chiếu tính toàn vẹn với bản đã đăng ký; **không tự chứng minh đúng chủ thể, đúng quyền hoặc đúng thẩm quyền phê duyệt**. Bài học dùng nhãn dấu vân tay tượng trưng, không dùng nhãn đó làm giá trị băm thật.

Các bước kiểm tra tệp:

1. Xác định đúng manifest và phiên bản đã chốt cho ứng viên gói.
2. Tính tập mục bắt buộc theo điều kiện của gói.
3. Đối chiếu mã tệp, phiên bản, loại biểu diễn và dấu vân tay với từng mục.
4. Xác nhận biểu diễn tệp có thể được truy xuất bởi dịch vụ/nhân sự được phân quyền để kiểm tra, trong phạm vi cần thiết.
5. Kiểm tra tệp không rỗng và khả năng mở biểu diễn theo quy trình được phê duyệt; không đọc hay diễn giải nội dung lâm sàng.
6. Phát hiện mục thừa, trùng vai trò hoặc tệp ngoài manifest; cách ly khỏi gói, không tự phát hành kèm.
7. Kiểm tra tập tệp dành cho người nhận cụ thể; một tập nội bộ đầy đủ chưa chắc là tập được phép gửi ra ngoài.

Nếu quy trình cho phép một phiên bản dành riêng cho nhóm người nhận, biểu diễn đó cần mã/phiên bản, manifest và bằng chứng phê duyệt riêng. Không tùy tiện xóa trang khỏi tệp đã duyệt rồi giữ nguyên danh tính và dấu vân tay của tệp cũ.

### 4.4. Nhóm D: quyền và điều kiện phê duyệt

Tách ba loại quyền:

- **Quyền lập/kiểm tra gói:** người hoặc dịch vụ được phép xem những trường và tệp cần thiết để làm nhiệm vụ.
- **Quyền phê duyệt/phát hành:** đúng vai trò, phạm vi cơ sở, loại gói và hiệu lực ủy quyền.
- **Quyền nhận:** đúng bên nhận, đúng mục đích nghiệp vụ và đúng tập tài liệu được cho phép theo quy tắc áp dụng.

Không có quyền đọc toàn bộ gói không có nghĩa là dữ liệu bị thiếu. Ngược lại, người lập gói đọc được không chứng minh rằng người nhận cũng được nhận.

Quyền có thể thay đổi trong thời gian gói chờ duyệt hoặc chờ phát hành. Mô hình cần xác định thời điểm kiểm tra lại; ví dụ giả lập trong bài yêu cầu kiểm tra lại quyền ngay tại cổng phát hành. Quy tắc này không cho phép bỏ qua điều kiện chuyên trách hoặc nghĩa vụ thực tế tại cơ sở triển khai.

### 4.5. Nhóm E: bằng chứng kiểm tra và khả năng truy vết

Một nhãn “đã kiểm tra” không đủ. Bản ghi kiểm tra cần liên kết:

- Mã lần kiểm tra và thời điểm thực hiện.
- Danh tính tác nhân thực hiện, vai trò và phạm vi quyền.
- Bộ quy tắc và các phiên bản đầu vào.
- Mã từng phát hiện, mức chặn, dữ liệu tham chiếu và người xử lý.
- Quyết định xử lý ngoại lệ, nếu có, cùng người có thẩm quyền.
- Kết quả tổng hợp: đạt, bị chặn hoặc không còn hiệu lực do đầu vào đổi.

Nhật ký nên ghi mã tham chiếu và thông tin đủ để điều tra. Không sao chép toàn bộ báo cáo hoặc thông tin riêng tư vào thông báo lỗi, hàng đợi hay dashboard chỉ để chứng minh đã kiểm tra.

## 5. Mô hình trạng thái: không gộp kiểm tra, duyệt, phát hành và ACK

Các nhãn dưới đây là quy ước minh họa, không phải tiêu chuẩn trạng thái bắt buộc của mọi hệ thống.

| Trục theo dõi | Trạng thái minh họa | Điều kiện chuyển quan trọng |
|---|---|---|
| Gói ứng viên | Đang lập → Đã chốt ứng viên | Có ảnh chụp dữ liệu và manifest cụ thể |
| Kiểm tra hành chính | Chưa kiểm tra → Đang kiểm tra → Đạt/Bị chặn | Có kết quả cho mọi quy tắc áp dụng |
| Hiệu lực kiểm tra | Còn hiệu lực → Hết hiệu lực | Một đầu vào có ảnh hưởng bị thay đổi |
| Phê duyệt | Chưa duyệt → Đã duyệt/Từ chối | Người có thẩm quyền quyết định trên đúng ảnh chụp |
| Phát hành | Chưa phát hành → Đã phát hành | Kiểm tra và phê duyệt còn hiệu lực; quyền còn hợp lệ |
| Phân phối | Chưa gửi → Đã gửi/Thất bại | Có lần gửi gắn đúng phiên bản gói và bên nhận |
| Xác nhận | Chờ ACK → ACK hợp lệ/ACK từ chối/Quá hạn | Có thông điệp xác nhận đối chiếu được theo hợp đồng |

`ACK` là thông điệp xác nhận. ACK kỹ thuật có thể chỉ nói rằng hệ thống đích đã tiếp nhận thông điệp, không đồng nghĩa người nhận đã đọc hay đã chấp nhận xử lý nghiệp vụ. Muốn dùng ACK nghiệp vụ thì phải có định nghĩa riêng về ý nghĩa, bên gửi và dữ liệu đối chiếu.

```mermaid
flowchart TD
    A["Lập gói: bản ghi + phiên bản + manifest"] --> B["Chốt ảnh chụp ứng viên"]
    B --> C["Kiểm tra hành chính theo bộ quy tắc"]
    C --> D{"Có lỗi chặn?"}
    D -->|Có| E["Giữ gói, giao người xử lý, lưu phát hiện"]
    E --> F["Sửa đúng đối tượng, tạo phiên bản phù hợp"]
    F --> B
    D -->|Không| G["Đạt trên ảnh chụp cụ thể"]
    G --> H["Phê duyệt có thẩm quyền"]
    H --> I{"Đầu vào, quyền và quyết định còn hiệu lực?"}
    I -->|Không| E
    I -->|Có| J["Phát hành đúng gói đã duyệt"]
    J --> K["Gửi đúng bên nhận, theo dõi từng lần gửi"]
    K --> L["Đối chiếu ACK riêng cho đúng phiên bản"]
```

Nếu dữ liệu thay đổi trong lúc kiểm tra, không trộn nửa kết quả kiểm tra trước và nửa sau. Cách xử lý trong mô hình là đánh dấu lần đang chạy không còn dùng được, chốt ảnh chụp mới rồi chạy lại các quy tắc có liên quan theo chính sách đã phê duyệt.

Người duyệt phải nhìn được cùng ảnh chụp mà kết quả kiểm tra tham chiếu. Nếu màn hình luôn tải dữ liệu “mới nhất” nhưng quyết định lưu cho phiên bản cũ, bằng chứng phê duyệt sẽ không phản ánh thứ người đó đã xem.

## 6. Sản phẩm mẫu hoàn chỉnh: gói đủ hai tệp nhưng vẫn phải chặn

### 6.1. Dữ kiện đầu vào hoàn toàn giả lập

Cơ sở `CS-MO-PHONG-01` có gói ứng viên `PKG-007/c2`:

| Thành phần | Giá trị |
|---|---|
| Hồ sơ | `HS-007` |
| Lịch | `LH-007`, chỉ để tham chiếu kế hoạch tiếp nhận |
| Lượt | `LUOT-007` |
| Yêu cầu dịch vụ | `YC-007/v1`, liên kết `HS-007` và `LUOT-007` |
| Bản ghi kết quả | `KQ-007/v2`, đang đề nghị phát hành bản sửa đổi |
| Quan hệ phiên bản | v2 thay thế v1; v1 từng phát hành và có ACK riêng |
| Bộ quy tắc | `RULE-ADM-07/v3` |
| Manifest | `MAN-007/v2` |
| Nguồn được phép | `NGUON-A` |
| Phạm vi nhận | `NHOM-NHAN-A` |

Hai trường giả lập bắt buộc là `TRUONG-HC-A` và `TRUONG-HC-B`. Giá trị hợp lệ trong ca này là token `MO-PHONG-A` và `MO-PHONG-B`, không biểu thị bất kỳ chỉ số sức khỏe nào.

Manifest chốt cho ứng viên:

| Mục | Vai trò | Tệp/phiên bản phải có | Kích thước dự kiến | Dấu vân tay tượng trưng | Bắt buộc |
|---|---|---|---:|---|---|
| M1 | Báo cáo chính | `DOC-REP-007/v2` | 20.480 byte | `FP-REP-V2` | Có |
| M2 | Phụ lục hành chính | `DOC-APP-007/v2` | 4.096 byte | `FP-APP-V2` | Có cho loại gói này |

Kích thước chỉ là dữ kiện đối chiếu của ca giả lập. Tệp cùng kích thước vẫn có thể sai danh tính, sai phiên bản hoặc sai dấu vân tay.

### 6.2. Lần kiểm tra thứ nhất

Người lập gói thấy hai tên tệp và cho rằng đã đủ. Bộ kiểm tra phát hiện:

| Kiểm tra | Quan sát | Kết luận hành chính |
|---|---|---|
| `TRUONG-HC-A` | `MO-PHONG-A` | Đạt |
| `TRUONG-HC-B` | Chỉ có khoảng trắng | Thiếu giá trị sử dụng được, chặn |
| Quan hệ hồ sơ/lượt/yêu cầu | Cùng `HS-007`, `LUOT-007`, `YC-007/v1` | Đạt |
| M1: tệp báo cáo chính | Tên hiển thị ghi v2, nhưng mã phiên bản thật là `DOC-REP-007/v1`, dấu vân tay `FP-REP-V1` | Sai phiên bản, chặn |
| M2: phụ lục hành chính | Đúng mã, phiên bản và dấu vân tay | Đạt |
| Nguồn của ứng viên | Chưa có `sourceRef` được xác minh | Chưa chứng minh nguồn được phép, chặn |
| Phạm vi người nhận | Có đề nghị thêm `NHOM-NHAN-B`, chưa có quyền hợp lệ | Chặn phát hành cho đích đó |

Kết quả `CHK-007-01` là **Bị chặn**. Có hai tệp không đồng nghĩa đủ manifest. Có ACK của v1 không giải quyết được lỗi của ứng viên v2.

Trong mô hình này, toàn bộ ứng viên được giữ lại để xử lý. Không tự tách phát hành cho một nhóm khác khi chưa có quy tắc và phê duyệt riêng cho gói tách.

### 6.3. Xử lý có trách nhiệm, không “sửa cho xanh”

- Người quản trị dữ liệu được phân quyền bổ sung `TRUONG-HC-B=MO-PHONG-B` từ bản ghi hành chính giả lập có thẩm quyền; lưu tham chiếu nguồn, không tự đặt giá trị.
- Đầu mối quản lý tài liệu gắn đúng `DOC-REP-007/v2`; tên tệp không được dùng thay bằng chứng phiên bản.
- Đầu mối nguồn xác minh `NGUON-A` và bổ sung tham chiếu bằng chứng.
- Chủ yêu cầu phát hành rút đích `NHOM-NHAN-B` không được phép. Nếu muốn thêm lại sau này phải đi quy trình quyền riêng; không coi việc rút này là cấp quyền.
- Người lập gói chốt `PKG-007/c3`. Manifest vẫn là `MAN-007/v2` vì nội dung yêu cầu của manifest không đổi; ảnh chụp ứng viên thay đổi vì đầu vào được sửa.

`CHK-007-01` được giữ nguyên với kết quả Bị chặn, liên kết sang ca xử lý. Không chỉnh kết quả cũ thành “Đạt” để che lịch sử.

Lần `CHK-007-02` kiểm tra ứng viên c3 đạt toàn bộ quy tắc áp dụng, đúng hai tệp và chỉ phạm vi `NHOM-NHAN-A`. Người có quyền phê duyệt quyết định trên c3. Ngay trước phát hành, hệ thống xác nhận không có thay đổi ảnh chụp và quyền vẫn hợp lệ; sau đó tạo bản phát hành `REL-007/v2`.

Nếu tệp chính lại đổi sau phê duyệt, không dùng chữ ký/quyết định trên c3 để phát hành tệp mới. Hệ thống phải giữ gói, chốt ứng viên mới và tái kiểm tra, tái phê duyệt theo các ảnh hưởng được quy định.

### 6.4. Phân phối và ACK

Bản phát hành `REL-007/v2` được gửi bằng lần gửi `SEND-007-01`, chỉ cho `NHOM-NHAN-A`.

- Hệ thống đích trả ACK kỹ thuật hợp lệ: ghi nhận tiếp nhận kỹ thuật nếu đúng hợp đồng tích hợp.
- Nếu hợp đồng còn cần ACK nghiệp vụ mà chưa có: vẫn là chờ ACK nghiệp vụ.
- ACK đến có mã v1: lưu liên kết v1, không đóng công việc của v2.
- ACK bị lặp: đối chiếu khóa thông điệp và lần gửi, không tạo thêm lần phát hành.
- Hết thời hạn chờ mô phỏng mà chưa có ACK cần thiết: mở ngoại lệ phân phối, giữ nguyên bằng chứng đã phát hành; không tự gửi cho một nhóm khác để “có người nhận”.

Lỗi ACK sau phát hành không được ghi ngược thành “thiếu trường trước phát hành”. Hai lỗi xảy ra ở hai cổng khác nhau và có chủ xử lý khác nhau.

### 6.5. Sản phẩm đầu ra: phiếu kiểm soát gói và bàn giao phát hành

Phiếu dưới đây là **biểu mẫu nghiệp vụ nội bộ giả lập**, không phải resource FHIR hay định dạng trao đổi bắt buộc. Nó nối được đầu vào, lỗi, sửa chữa, quyết định và phân phối thay vì chỉ có một ô trạng thái chung. Với nhánh đầu ra này, giả định hợp đồng mô phỏng yêu cầu cả ACK kỹ thuật lẫn ACK nghiệp vụ; hiện chỉ ACK kỹ thuật đã tới.

| Thành phần trên phiếu | Kết quả hoàn chỉnh của ca |
|---|---|
| Phạm vi | Cơ sở `CS-MO-PHONG-01`; hồ sơ `HS-007`; lượt `LUOT-007`; yêu cầu `YC-007/v1` |
| Đối tượng được phát hành | `KQ-007/v2` thay v1; không sửa hoặc xóa bằng chứng phát hành v1 |
| Đầu vào bị chặn | `PKG-007/c2`, `MAN-007/v2`, `RULE-ADM-07/v3`; kiểm tra `CHK-007-01` |
| Phát hiện c2 còn lưu | B rỗng; M1 thực là v1; nguồn chưa xác minh; đích B không được phép |
| Ảnh chụp sau xử lý | `PKG-007/c3`; A=`MO-PHONG-A`, B=`MO-PHONG-B`; tham chiếu nguồn `NGUON-A` đã được xác minh |
| Tập tệp đối chiếu c3 | M1=`DOC-REP-007/v2`, 20.480 byte, `FP-REP-V2`; M2=`DOC-APP-007/v2`, 4.096 byte, `FP-APP-V2` |
| Phạm vi đích sau xử lý | Chỉ `NHOM-NHAN-A`; không gửi tệp hay thông báo có dữ liệu cho B |
| Kết luận kiểm tra mới | `CHK-007-02`: Đạt trên c3 và bộ quy tắc v3; lần 01 vẫn Bị chặn |
| Bằng chứng phê duyệt | Quyết định của đúng vai trò, trỏ c3 và tập tệp trên; phiếu lưu tham chiếu quyết định, người duyệt và hiệu lực ủy quyền |
| Chốt cổng phát hành | Đối chiếu lại c3, phiên bản tệp, quyết định và quyền còn hiệu lực ngay trước phát hành; không còn lỗi chặn |
| Phát hành và gửi | `REL-007/v2`; `SEND-007-01` trỏ đúng bản này, đúng đích A |
| ACK kỹ thuật | Đã nhận và đối chiếu đúng lần gửi/bản phát hành/đích theo hợp đồng mô phỏng |
| ACK nghiệp vụ | Chưa có; vẫn chờ, không hiển thị “người nhận đã đọc/chấp nhận” |
| Nhánh cần giữ mở | Quá hạn ACK nghiệp vụ thì giao đầu mối phân phối; nếu đầu vào đổi trước phát hành thì giữ gói và quay lại ảnh chụp mới |
| Bàn giao tài chính | Tham chiếu sổ riêng ở mục 7: phí ròng 600.000, đã thu 200.000, còn phải thu 400.000 đồng; không tạo thu/hoàn vì phiếu này |

Khi áp dụng thật phải có bản ghi bằng chứng có thể tra cứu, không chỉ gõ câu “đã xác minh” vào phiếu. Mẫu ở đây cố ý không chứa dữ liệu cá nhân thật hoặc nội dung báo cáo.

**Bảng quyết định của cổng phát hành** đọc từ trên xuống; gặp một dòng chặn thì không chạy hành động phát hành. Các điều kiện dưới đây là quy tắc mô phỏng của ca này, không áp làm chính sách chung cho cơ sở thực tế.

| Ưu tiên | Điều kiện | Quyết định và bằng chứng cần lưu |
|---|---|---|
| 1 | Thiếu/sai trường, quan hệ, nguồn, phiên bản tệp hoặc manifest | Giữ gói; ghi phát hiện, ảnh chụp và chủ xử lý; không tạo bản phát hành |
| 2 | Đã có kết quả đạt nhưng ảnh chụp bị thay đổi | Giữ gói; kết quả cũ không áp cho đầu vào mới; chốt lại ứng viên và kiểm tra theo ảnh hưởng |
| 3 | Kiểm tra còn hiệu lực nhưng thiếu quyết định duyệt hợp lệ | Giữ gói ở bước phê duyệt; không tự suy duyệt từ trạng thái “Đạt” |
| 4 | Có duyệt nhưng quyền phát hành/nhận không còn hợp lệ | Giữ gói, giao đầu mối quyền; không cấp quyền qua ngoại lệ kỹ thuật |
| 5 | Mọi cổng trên đều đạt trên cùng ảnh chụp | Tạo bản phát hành bất biến và lần gửi cho đúng đích; bắt đầu theo dõi ACK riêng |

Các điều kiện Given–When–Then ở mục 9 là bộ kiểm thử nghiệm thu cho phiếu và bảng quyết định này. Một đầu ra đạt cần đi qua cả đường bị chặn c2 lẫn đường phát hành c3, không chỉ chứng minh “đường thuận lợi”.

### 6.6. Vì sao chọn thiết kế này?

1. **Ảnh chụp thay vì màn hình mới nhất:** Gắn kiểm tra, tập tệp và phê duyệt với c3 để người kiểm tra và người duyệt cùng nói về một đối tượng. Nếu tệp đổi trong lúc chờ, kiểm tra tại cổng phát hành phải phát hiện và giữ gói, tránh phát hành thứ chưa được duyệt.
2. **Manifest giữ v2 khi chỉ sửa đầu vào cho đúng:** c2→c3 phản ánh việc ứng viên thay đổi; `MAN-007/v2` không đổi vì yêu cầu hai mục tệp không đổi. Trộn hai loại phiên bản sẽ làm mất khả năng biết do quy tắc đổi hay do dữ liệu được sửa.
3. **Bằng chứng append-only trong mô hình:** Giữ `CHK-007-01` và tạo lần 02 giúp thấy ai xử lý lỗi nào, theo nguồn nào. Việc đạt ở lần sau không được xóa lịch sử sai phiên bản hoặc tự hợp thức hóa quyền của đích B.
4. **Tách phát hành, ACK và phí:** Bản đã phát hành có thể vẫn chờ ACK; ACK v1 không đóng v2. Sổ phí giữ phép đối chiếu riêng, nên việc sửa tệp hoặc gửi lại không tạo hóa đơn dịch vụ thứ hai hay khoản hoàn không có căn cứ.

## 7. Tách độc lập nghiệp vụ phí, bảo hiểm và hoàn tiền

Giả sử dịch vụ liên quan trong ca giả lập có phí ròng **600.000 đồng**, được quy ước trong tình huống:

| Bên chịu phí | Nghĩa vụ giả lập | Đã thu | Còn phải thu |
|---|---:|---:|---:|
| Người sử dụng dịch vụ | 200.000 | 200.000 | 0 |
| Bên chi trả mô phỏng | 400.000 | 0 | 400.000 |
| Tổng | 600.000 | 200.000 | 400.000 |

Kiểm tra đối chiếu: 200.000 + 400.000 = 600.000; đã thu 200.000 cộng còn phải thu 400.000 cũng bằng 600.000.

Đây chỉ là bảng phân bổ giả lập, không xác định quyền lợi bảo hiểm thực tế. Các trạng thái độc lập cần giữ:

- Gói có lỗi tệp không tự tạo khoản hoàn 200.000 đồng.
- Gói đạt hành chính không chứng minh bên chi trả đã chấp nhận hồ sơ thanh toán.
- Có khoản còn phải thu không tự chứng minh phải chặn phát hành.
- ACK tiếp nhận kết quả không phải ACK thanh toán.
- Phát hành lại v2 không tự sinh lần tính phí dịch vụ thứ hai.

Nếu tình huống có hủy dịch vụ, điều chỉnh phí hoặc hoàn tiền, phải có sự kiện tài chính, căn cứ áp dụng, thẩm quyền và bằng chứng xử lý riêng. Từ ca thiếu tệp ở trên không suy ra dịch vụ đã hủy, đã hoàn hoặc được miễn phí.

BA cần làm rõ có quy tắc tài chính nào được phép ảnh hưởng đến phát hành trong phạm vi triển khai hay không, ai phê duyệt quy tắc đó và các giới hạn áp dụng. Không tự thêm điều kiện “phải thanh toán đủ mới trả kết quả” vào bộ kiểm tra hành chính.

## 8. Ngoại lệ thường gặp và đường xử lý

| Ngoại lệ | Điều không được làm | Đường xử lý trong mô hình |
|---|---|---|
| Thiếu một tệp bắt buộc | Dùng tệp từ gói gần nhất | Giữ gói, giao đầu mối tài liệu bổ sung đúng mục |
| Tệp đủ số lượng nhưng sai phiên bản | Đổi tên để trông giống phiên bản mới | Đối chiếu mã, phiên bản và dấu vân tay; thay đúng tệp qua quy trình |
| Đường dẫn hết hiệu lực | Kết luận không tồn tại tài liệu | Kiểm tra cơ chế truy xuất có quyền; giữ lỗi khả dụng riêng |
| Thiếu quyền kiểm tra | Mượn tài khoản hoặc tắt cổng quyền | Chuyển người/dịch vụ có phạm vi phù hợp |
| Không áp dụng nhưng thiếu bằng chứng | Điền một chuỗi bất kỳ | Xác minh điều kiện và mã lý do hợp lệ |
| Nguồn gửi chưa được công nhận | Chấp nhận chỉ vì tệp mở được | Chờ xác minh nguồn theo thẩm quyền |
| Tham chiếu sang hồ sơ khác | Tự đổi hồ sơ hoặc tự gộp | Chuyển xác minh danh tính, giữ nguyên dấu vết |
| Dữ liệu đổi trong lúc kiểm tra | Giữ kết quả đạt cũ | Vô hiệu hóa kết luận bị ảnh hưởng và kiểm tra lại ảnh chụp mới |
| Người duyệt hết ủy quyền trước phát hành | Dùng dấu duyệt đã lưu bất kể hiệu lực | Giữ gói, xác minh hiệu lực hoặc xin quyết định phù hợp |
| Tệp phát sinh ngoài manifest | Gửi kèm cho chắc | Cách ly, xác định nhu cầu và quyền trước khi lập gói mới |
| Hệ thống kiểm tra không hoạt động | Mặc định là đã đạt | Ghi trạng thái chưa kiểm tra/gián đoạn, không giả mạo kết quả |
| ACK từ chối sau gửi | Sửa nội dung của bản đã phát hành | Mở ca xử lý, tạo phiên bản mới nếu cần sửa, giữ bằng chứng cũ |

Có thể phân biệt cảnh báo và lỗi chặn, nhưng phải có danh mục và thẩm quyền rõ. Trong mô hình này, “được duyệt ngoại lệ” không xóa phát hiện ban đầu; quyết định cần chỉ rõ ai duyệt, giới hạn nào, thời hạn nào và ảnh chụp nào. Không cấp ngoại lệ cho sai chủ thể, sai tệp/phiên bản hoặc thiếu quyền người nhận.

## 9. Điều kiện nghiệm thu để BA làm việc với đội triển khai

Các ví dụ sau kiểm tra hành vi vận hành, không kiểm tra nội dung chuyên môn:

| Điều kiện cho trước | Khi thực hiện | Kết quả mong đợi |
|---|---|---|
| Trường hành chính bắt buộc chỉ có khoảng trắng | Chạy bộ quy tắc áp dụng | Gói bị chặn, trả mã phát hiện đúng trường và đúng người xử lý |
| Đúng tên tệp, sai phiên bản trong manifest | Chạy kiểm tra tệp | Không đạt; không tự đổi mã phiên bản hoặc bỏ qua dấu vân tay |
| Có mọi tệp nhưng người nhận không đủ quyền | Đề nghị phát hành | Chặn đích không hợp lệ theo quy trình, không tiết lộ tệp cho đích đó |
| Ảnh chụp c3 đã đạt nhưng có thay đổi đầu vào liên quan | Phát hành | Không dùng kết quả đạt c3 cho đầu vào mới; ghi lý do giữ gói |
| Kiểm tra đạt nhưng chưa có phê duyệt | Yêu cầu phát hành | Không phát hành, trả đúng bước còn thiếu |
| v1 có ACK, v2 chưa có | Xem trạng thái phân phối v2 | v2 vẫn chờ ACK tương ứng, không kế thừa ACK của v1 |
| Lỗi thiếu tệp được sửa bằng ứng viên mới | Kiểm tra lại | Có lần kiểm tra mới; lịch sử lỗi trước vẫn tra cứu được |
| Gửi lại đúng bản do lỗi phân phối được phép | Tiếp nhận ACK lặp | Xử lý lặp theo khóa đối chiếu; không tính thêm dịch vụ |
| Có khoản phải thu 400.000 đồng của bên chi trả | Kiểm tra hành chính | Giữ nghĩa vụ tài chính riêng, không tự sinh quy tắc chặn hoặc hoàn tiền |
| Một người chỉ được xem danh sách lỗi của đơn vị mình | Mở bảng điều khiển | Chỉ thấy phạm vi được phép, không lộ toàn bộ tệp hay hồ sơ của đơn vị khác |

Mỗi trường hợp cần truy xuất được mã gói, phiên bản, lần kiểm tra, bộ quy tắc, quyết định và người chịu trách nhiệm. Bộ đếm “số gói đã kiểm tra” không thay cho các bằng chứng này.

## 10. Điểm thiết kế cần chốt với chủ quy trình

Trước khi triển khai, BA cần có quyết định rõ cho các điểm còn phụ thuộc đơn vị:

1. Ai sở hữu danh sách trường và mục tệp bắt buộc của từng loại gói?
2. Những điều kiện nào cho phép “không áp dụng”, bằng chứng và người xác nhận là ai?
3. Dữ liệu nào bị cố định trong ảnh chụp; thay đổi nào làm hết hiệu lực kiểm tra hoặc phê duyệt?
4. Cách xác định đúng bản hiện hành, quan hệ thay thế và trường hợp cần phát hành bản sửa đổi?
5. Bộ quy tắc có hiệu lực khi nào, thay đổi quy tắc ảnh hưởng thế nào đến gói đang chờ?
6. Tác nhân kiểm tra, duyệt, phát hành và nhận có phạm vi quyền nào; thời điểm nào phải kiểm tra lại?
7. Manifest cho từng phạm vi người nhận có cần tách phiên bản không?
8. ACK kỹ thuật và ACK nghiệp vụ, nếu có, xác nhận điều gì; khóa đối chiếu, thời hạn và đầu mối ngoại lệ là gì?
9. Sự kiện nào thuộc tài chính độc lập; có hay không quy tắc liên thông được phê duyệt?
10. Nhật ký, bằng chứng và lịch sử phiên bản được bảo vệ, truy cập và lưu giữ theo chính sách nào?

Không biến câu hỏi chưa được trả lời thành mặc định của phần mềm. Có thể ghi rõ “chờ quyết định” và tác động tới phạm vi nghiệm thu thay vì bịa ra quy tắc.

## Lỗi thường gặp và cách sửa

Bảng này tập trung vào lỗi thiết kế/diễn giải của BA; bảng ngoại lệ ở mục 8 là đường xử lý vận hành tương ứng.

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có hai tệp là đánh dấu đủ | Đếm số lượng bỏ qua vai trò và phiên bản; có thể phát hành báo cáo v1 dưới nhãn v2 | Sai: “2/2 tệp”. Đúng: đối chiếu từng mục manifest theo mã, phiên bản, dấu vân tay và quyền của đúng đích |
| Chuỗi toàn khoảng trắng hoặc mọi giá trị `N/A` đều được coi là hợp lệ | Cổng khác rỗng che thiếu dữ liệu và lý do không áp dụng | Chuẩn hóa khoảng trắng để phát hiện rỗng; chỉ chấp nhận không áp dụng khi điều kiện, mã lý do và bằng chứng được cho phép |
| Dấu vân tay khớp thì bỏ qua quan hệ và nguồn | Tính toàn vẹn của tệp không chứng minh tệp thuộc đúng chủ thể hoặc nguồn được công nhận | Giữ phép kiểm độc lập cho `subjectRef`, yêu cầu/lượt, `sourceRef` và quyền; tất cả cùng gắn ảnh chụp |
| Sửa trường/tệp rồi ghi đè lần kiểm tra lỗi thành Đạt | Mất lịch sử và không biết quyết định đã áp lên dữ liệu nào | Giữ lần lỗi, chốt ứng viên mới, tạo lần kiểm tra mới và quyết định trên ảnh chụp tương ứng |
| Người lập gói đọc được thì mặc định người nhận được nhận | Nhầm quyền tác nghiệp với quyền nhận; dễ tiết lộ tài liệu | Kiểm quyền lập, duyệt/phát hành và quyền đích riêng; kiểm lại tại cổng phát hành, không mượn tài khoản |
| Gộp Đạt, Đã duyệt, Đã gửi và ACK vào một trạng thái “Xong” | Không thể chỉ ra bước còn thiếu; ACK cũ có thể đóng nhầm bản mới | Lưu các trục riêng, đối chiếu ACK theo bản phát hành/lần gửi/đích/loại; giữ lỗi phân phối ở đúng bước |
| Gói thiếu tệp thì hoàn tiền, hoặc còn nợ thì mặc định chặn phát hành | Tự suy quy tắc tài chính không được phê duyệt, làm sai sổ hoặc chính sách | Giữ sổ phí và quy tắc liên thông riêng; trong ca này không tự tạo thu, hoàn, miễn hoặc lần tính phí mới |

## Bài thực hành

Bốn bài dưới đây **độc lập**, dùng dữ liệu hành chính giả lập riêng. Không cộng mã, biến cố hoặc số tiền giữa các bài; không cần diễn giải bất kỳ chỉ số sức khỏe nào. Các thuộc tính không nêu lỗi được giả định đã hợp lệ theo bộ quy tắc riêng của từng bài.

### Bài 1 — Phân loại thiếu và không áp dụng

Gói `BT1/c1` có manifest và quyền đúng. Quy tắc `R1/v1` bắt buộc trường A và B; trường C chỉ được miễn khi `loaiGoi=KHONG-PHU-LUC` và có mã lý do `NA-C` cùng người xác nhận. Đầu vào: A=`TOKEN-A`, B chỉ có ba dấu cách, `loaiGoi=KHONG-PHU-LUC`, C vắng, chưa có mã lý do/người xác nhận.

**Đầu ra yêu cầu:** Lập ba dòng kiểm tra A/B/C gồm kết luận, lý do và chủ xử lý. Kết luận có được chuyển phê duyệt phát hành không; nêu dữ liệu/bằng chứng tối thiểu cần bổ sung mà không tự bịa giá trị.

### Bài 2 — Hai tệp nhưng không đủ manifest

Ứng viên `BT2/c1` dùng `MAN-BT2/v3`: M1 phải là `REP-BT2/v3` với dấu vân tay tượng trưng `FP-R3`; M2 phải là `APP-BT2/v3`, `FP-A3`. Thực tế có hai tệp: M1 hiển thị tên “v3” nhưng mã thật `REP-BT2/v2`, `FP-R2`; M2 đúng yêu cầu. Chưa phê duyệt. Đầu mối tài liệu sau đó cung cấp đúng M1/v3, không đổi yêu cầu manifest. Quy tắc của bài yêu cầu mọi thay đổi tệp tạo ứng viên và lần kiểm tra mới.

**Đầu ra yêu cầu:** Viết kết luận lần đầu; mô tả tối thiểu bốn bước từ sửa lỗi tới đủ điều kiện phát hành, chỉ rõ phiên bản nào đổi/không đổi, lịch sử nào giữ. Viết một Given–When–Then chống “đổi tên tệp là đạt”.

### Bài 3 — Quyền hết hiệu lực và ACK khác phiên bản

`BT3/c5` đã đạt, được duyệt cho bản kết quả v4, nhưng quyền nhận của đích A hết hiệu lực ngay trước phát hành. Quy tắc mô phỏng yêu cầu giữ gói khi đó; thay đổi bằng chứng quyền phải chốt ứng viên mới và kiểm tra/duyệt lại. Sau khi đầu mối quyền cấp lại hợp lệ, `BT3/c6` hoàn tất các cổng và được phát hành thành `REL-BT3/v4`, gửi `SEND-BT3-01`. Hợp đồng yêu cầu ACK kỹ thuật và ACK nghiệp vụ, khóa gồm bản phát hành, lần gửi, đích, loại và mã thông điệp. Lúc này nhận ACK kỹ thuật đúng v4/lần gửi/đích; nhận một ACK nghiệp vụ cho v3; sau đó ACK kỹ thuật v4 cũ được gửi lặp đúng mã.

**Đầu ra yêu cầu:** Lập bảng trạng thái tại ba thời điểm: quyền hết hiệu lực, sau gửi v4, sau xử lý toàn bộ ACK. Nêu xử lý ACK v3, ACK lặp và bằng chứng quyền phải giữ; không tự coi người nhận đã đọc.

### Bài 4 — Thiết kế nghiệm thu với sổ phí độc lập

Dịch vụ giả lập `DV-BT4` có phí ròng 600.000 đồng: NB chịu 200.000 đã thu đủ, bên chi trả BH mô phỏng chịu 400.000 chưa thu. Không có hủy, miễn, điều chỉnh phí hay quyết định hoàn. Gói `BT4/c1` đã đạt và duyệt; tệp chính thay đổi trước phát hành làm kết luận c1 không áp dụng cho tệp mới. Sau khi xử lý bằng `BT4/c2`, kiểm tra/duyệt/quyền đều hợp lệ. Hợp đồng chỉ yêu cầu ACK kỹ thuật và đã nhận đúng khóa cho bản mới. Không có chính sách tài chính được phê duyệt để chặn phát hành do khoản phải thu này.

**Đầu ra yêu cầu:** Lập bảng phân bổ nghĩa vụ/đã thu/còn thu và hai phép đối chiếu. Viết ba Given–When–Then cho thay đổi tệp, đường thành công c2 và bảo toàn sổ phí; kết luận phát hành/ACK cuối cùng cùng các giao dịch **không được tự tạo**.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** A đạt vì có token hợp lệ của bài. B không đạt vì sau bỏ khoảng trắng không có giá trị; chủ dữ liệu hành chính bổ sung từ nguồn có thẩm quyền và lưu bằng chứng. C chưa đủ căn cứ miễn: điều kiện loại gói đã thỏa nhưng thiếu `NA-C` và người xác nhận; đầu mối có quyền xác minh và bổ sung bằng chứng không áp dụng. Không tự điền C hoặc gán `0`. Gói bị giữ, chưa được chuyển như một gói đã đạt sang phê duyệt; kết luận mới chỉ có sau kiểm tra lại ảnh chụp đã sửa. Lý do: có trường chưa đạt và một trường chưa chứng minh được miễn, không phải hai trường đều “không có dữ liệu” theo cùng nghĩa.

**Bài 2.** Lần đầu bị chặn vì M1 sai phiên bản/dấu vân tay dù đủ hai tệp. (1) Đầu mối có quyền thay đúng M1, giữ dấu vết lỗi c1. (2) Chốt `BT2/c2`; giữ `MAN-BT2/v3` vì yêu cầu manifest không đổi. (3) Tạo lần kiểm tra mới trên c2 cho trường, quan hệ, nguồn, từng mục tệp và quyền; không sửa lần kiểm tra c1 thành đạt. (4) Người có thẩm quyền phê duyệt c2. (5) Đối chiếu ảnh chụp/quyết định/quyền tại cổng, rồi mới phát hành đúng c2; gửi và ACK là bước sau. Given M1 thực là v2/FP-R2, When chỉ đổi tên hiển thị thành v3 và kiểm tra, Then vẫn chặn, giữ lỗi sai phiên bản. Danh tính tệp không đổi theo tên gọi.

**Bài 3.** Khi quyền hết hiệu lực: kiểm tra/duyệt c5 là bằng chứng lịch sử nhưng cổng quyền không đạt; chưa phát hành/chưa gửi, không dùng ngoại lệ kỹ thuật để cấp quyền. Lưu thời điểm kiểm quyền, phạm vi bị hết hiệu lực và đầu mối xử lý, không ghi đè lịch sử. Sau cấp lại hợp lệ: chốt c6 và có kiểm tra/duyệt mới theo quy tắc đề, phát hành v4/gửi 01, cả hai loại ACK đang chờ. Sau tất cả thông điệp: v4 đã phát hành/đã gửi, ACK kỹ thuật đã nhận, ACK nghiệp vụ v4 vẫn chờ. ACK nghiệp vụ v3 chỉ liên kết với v3 sau đối chiếu hợp lệ cho bản đó, không đóng v4; ACK kỹ thuật v4 lặp được ghi nhận xử lý lặp theo khóa, không tạo phát hành/gửi mới. Không kết luận người nhận đã đọc từ ACK kỹ thuật vì ý nghĩa hợp đồng khác nhau.

**Bài 4.** Bảng đúng:

| Bên | Nghĩa vụ | Đã thu | Còn thu |
|---|---:|---:|---:|
| NB mô phỏng | 200.000 | 200.000 | 0 |
| BH mô phỏng | 400.000 | 0 | 400.000 |
| Tổng | 600.000 | 200.000 | 400.000 |

Đối chiếu nghĩa vụ: 200.000+400.000=600.000; đối chiếu sổ: 200.000 đã thu+400.000 còn thu=600.000. Given c1 đã duyệt nhưng tệp đổi, When yêu cầu phát hành, Then giữ gói và không áp kết luận c1 cho tệp mới. Given c2 đã kiểm tra/duyệt hợp lệ và quyền còn hiệu lực, When qua cổng phát hành, Then phát hành đúng c2, gửi đúng đích và theo dõi ACK riêng. Given không có sự kiện tài chính được phép, When sửa tệp/phát hành lại hoặc nhận ACK, Then giữ nguyên nghĩa vụ/đã thu/còn thu, không tạo giao dịch thu, hoàn, miễn, xóa nợ hoặc tính phí lần hai. Cuối cùng bản mới đã phát hành/đã gửi/đã nhận ACK kỹ thuật theo hợp đồng một loại của bài, nhưng điều đó không chứng minh BH đã trả 400.000 đồng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kết quả “Đạt” phải trỏ tới cả ảnh chụp đầu vào lẫn phiên bản bộ quy tắc?
2. Khác nhau thế nào giữa “thiếu dữ liệu” và “người kiểm tra không có quyền đọc dữ liệu”?
3. Dấu vân tay trùng khớp có chứng minh đúng chủ thể và đúng quyền nhận không? Vì sao?
4. Khi nào nên giữ nguyên phiên bản manifest nhưng đổi phiên bản ứng viên?
5. Vì sao quyết định phê duyệt trên ảnh chụp cũ không đủ để phát hành tệp đã thay?
6. Vì sao ACK kỹ thuật không tự xác nhận người nhận đã đọc, đã chấp nhận nghiệp vụ hoặc đã thanh toán?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Ảnh chụp xác định **đã kiểm cái gì**, bộ quy tắc xác định **theo tiêu chí nào**. Thiếu một trong hai thì không tái hiện được kết luận, đặc biệt khi dữ liệu hoặc quy tắc đã đổi.
2. Thiếu là một kết luận về dữ liệu sau khi có khả năng kiểm tra hợp lệ; thiếu quyền là giới hạn tác nghiệp. Cần chuyển đúng người/dịch vụ có quyền thay vì kết luận dữ liệu không tồn tại hoặc mượn tài khoản.
3. Không. Nó chỉ hỗ trợ đối chiếu tính toàn vẹn với tệp đã đăng ký; quan hệ chủ thể, nguồn và quyền là các kiểm tra độc lập. Tệp sai chủ thể vẫn có thể nguyên vẹn.
4. Khi yêu cầu tập tệp không đổi nhưng dữ liệu/tệp ứng viên được sửa cho đúng manifest hiện hành, như c2→c3 trong ca mẫu. Đổi manifest chỉ để hợp thức hóa tệp sai sẽ làm lệch quy tắc đã phê duyệt.
5. Người duyệt đã quyết định trên đối tượng cụ thể, không phải mọi phiên bản tương lai. Phải giữ gói và xử lý ảnh chụp mới theo quy tắc kiểm tra/duyệt lại đã thống nhất, tránh phát hành nội dung chưa được duyệt.
6. ACK chỉ có ý nghĩa do hợp đồng xác định và phải khớp đúng phiên bản/lần gửi/đích/loại. Tiếp nhận kỹ thuật, chấp nhận nghiệp vụ, hành vi đọc và thanh toán là những sự kiện khác nhau, cần bằng chứng riêng.

</details>

## Checklist nghiệm thu

- [ ] Chốt bộ quy tắc, phạm vi áp dụng và phiên bản có hiệu lực cho đúng loại gói.
- [ ] Mọi trường hành chính bắt buộc được kiểm tra cả vắng/rỗng/khoảng trắng; không áp dụng có điều kiện và bằng chứng hợp lệ.
- [ ] Hồ sơ, lượt, yêu cầu và bản ghi kết quả tham chiếu đúng chủ thể/ngữ cảnh; không tự gộp hoặc sửa chủ thể để vượt cổng.
- [ ] Nguồn có thẩm quyền được xác minh bằng tham chiếu, không chỉ bằng tên hoặc việc mở được tệp.
- [ ] Manifest có phiên bản; từng mục tệp khớp mã, phiên bản, vai trò, dấu vân tay và quy tắc kích thước; tệp thừa được cách ly.
- [ ] Người/dịch vụ kiểm tra truy xuất được đúng phạm vi được cấp; không coi thiếu quyền là thiếu dữ liệu.
- [ ] Lần kiểm tra ghi đúng ảnh chụp, quy tắc, phát hiện, chủ xử lý và bằng chứng; giữ lịch sử lần lỗi.
- [ ] Phê duyệt có thẩm quyền gắn đúng ảnh chụp; kiểm tra lại thay đổi đầu vào và hiệu lực quyền tại cổng phát hành.
- [ ] Tách trạng thái kiểm tra, phê duyệt, phát hành, gửi và từng loại ACK; ACK cũ/lặp/sai khóa không đóng nhầm bản mới.
- [ ] Nghiệm thu cả đường bị chặn đủ-hai-tệp-sai-phiên-bản, trường rỗng, nguồn chưa xác minh và quyền hết hiệu lực.
- [ ] Sổ phí đối chiếu nghĩa vụ/đã thu/còn thu độc lập; không tự sinh thu, hoàn hoặc tính phí lại từ lỗi tệp hay ACK.
- [ ] Log/thông báo chỉ có tham chiếu tối thiểu trong quyền; dữ liệu học tập hoàn toàn giả lập, không có đánh giá/diễn giải chuyên môn y tế.

## Kết luận

Cổng kiểm tra đầy đủ trước phát hành phải trả lời được: **đúng gói, đủ trường hành chính, đúng quan hệ và nguồn, đúng phiên bản tệp theo manifest, đúng quyền, và có bằng chứng cho từng quyết định**.

Kết quả đạt chỉ có giá trị trên tập đầu vào và bộ quy tắc đã xác định. Nó không thay cho thẩm quyền phê duyệt, không chứng minh đã gửi/đã đọc, không xác nhận nghĩa vụ bảo hiểm và không cho phép suy luận bất kỳ nội dung lâm sàng nào.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu, dùng bản công bố cố định FHIR R4 (v4.0.1) để người học tra đúng phiên bản. Chỉ vận dụng mô hình quản lý dữ liệu/tài liệu và bằng chứng vận hành; các mã `PKG`, `MAN`, `CHK`, `REL` cùng quy tắc trong bài là mô phỏng nội bộ, **không phải yêu cầu FHIR hoặc chính sách pháp lý**.

1. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): Tra metadata tài liệu, chủ thể, trạng thái, nội dung đính kèm và quan hệ tài liệu; phân biệt bản tham chiếu với chính tài liệu mà nó mô tả.
2. [HL7 FHIR R4 — FHIR Documents](https://hl7.org/fhir/R4/documents.html): Tra danh tính và tính bất biến của một document đã tập hợp; hỗ trợ thảo luận vì sao không ghi đè nội dung đã phát hành và vì sao một nhóm tệp nội bộ không tự trở thành FHIR document.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra nguồn gốc, tác nhân và hoạt động tạo/sửa một resource hoặc phiên bản; hỗ trợ xác định bằng chứng nguồn và liên kết đúng phiên bản.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra sự kiện phục vụ kiểm toán an toàn, tác nhân, đối tượng và kết quả; phân biệt nhật ký truy cập/quyết định quyền với bằng chứng nguồn gốc của dữ liệu.
