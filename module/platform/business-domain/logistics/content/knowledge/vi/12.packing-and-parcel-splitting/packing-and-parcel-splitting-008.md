# Niêm phong và lưu dấu vết mở kiện hoặc đóng lại

> **Trọng tâm bài học:** Đặc tả chuỗi quan sát, phê duyệt, kiểm tra được phép, đóng lại và bàn giao để dựng lại được lịch sử từng kiện qua từng phiên bản đóng gói. **Nguyên tắc cốt lõi:** Mã niêm phong mới không xóa dấu vết cũ và không tự chứng minh đủ hàng, chuyển trách nhiệm giữ, giao thành công hoặc thu đủ COD; mỗi kết luận phải dựa trên sự kiện và bằng chứng đúng phạm vi.

## Mục tiêu học tập

- Phân biệt mã kiện, phiên bản đóng gói, mã niêm phong, vận đơn và lần giao trong một hồ sơ xử lý.
- Thiết kế điều kiện cho phép kiểm tra, nghiệm thu đầu ra và bỏ từng lý do giữ mà không vượt thẩm quyền.
- Lập chuỗi sự kiện và quan hệ phiên bản cũ–mới để truy được người thực hiện, người giữ và bằng chứng.
- Xác định tác động đúng khi quét trùng, gửi muộn, sai thứ tự hoặc đính chính mã nhập sai.
- Tính riêng nghĩa vụ COD phần nhận, tiền thực thu và tiền đã nộp khi có giao một phần sau đóng lại.

Một kiện hàng đến điểm trung chuyển với góc bao bì bị rách. Mã kiện vẫn đọc được, số niêm phong trên chứng từ vẫn trùng, nhưng nhân viên chưa thể xác nhận tình trạng niêm phong bằng quan sát bên ngoài. Có nên cho kiện đi tiếp? Ai được quyết định mở để kiểm tra? Sau khi thay bao bì, mã kiện có đổi không? Nếu thiết bị mất mạng rồi gửi nhật ký muộn, hệ thống phải hiển thị điều gì?

Đó không chỉ là việc ghi thêm một số tem. Bài toán nghiệp vụ là giữ được mối liên hệ giữa **kiện vật lý, những lần đóng gói, người đang giữ hàng và bằng chứng của từng thay đổi**. Khi có tranh chấp, người xử lý phải biết điều gì đã được quan sát, điều gì đã được kiểm tra, điều gì còn chưa rõ và ai chịu trách nhiệm xử lý bước tiếp theo.

Bài học này tập trung vào hàng hóa thông thường, việc kiểm tra được cho phép và lưu hồ sơ trong kho, trung chuyển, giao nhận, hoàn hàng. Không trình bày cách vô hiệu hóa niêm phong hoặc mở kiện ngoài thẩm quyền. Những tên trạng thái, mã lý do, thời hạn và quy tắc phê duyệt dưới đây là **thiết kế minh họa của doanh nghiệp giả định**, không phải quy định pháp luật hay quy trình áp dụng cho mọi đơn vị vận chuyển.

## 1. Niêm phong giải quyết điều gì và không chứng minh điều gì?

Trong phạm vi bài này, niêm phong là biện pháp gắn với một lần đóng kiện để hỗ trợ nhận biết tình trạng kiện khi quan sát và đối chiếu qua các lần bàn giao. Doanh nghiệp có thể dùng vật tư có số định danh hoặc cơ chế kiểm soát tương đương. BA không cần thiết kế vật tư; BA cần làm rõ cách cấp phát, ghi nhận, đối chiếu, xử lý bất thường và xác nhận trách nhiệm.

Ba câu hỏi có giá trị vận hành khác nhau:

1. **Kiện được ghi nhận đóng như thế nào?** Ai đóng, lúc nào, bao bì phiên bản nào, mã niêm phong nào, nội dung được xác nhận ở mức nào?
2. **Ở điểm bàn giao, người nhận quan sát thấy gì?** Đối chiếu được mã không, có dấu hiệu bất thường không, có ảnh và ghi chú theo phạm vi được phép không?
3. **Nếu đã mở hoặc đóng lại, lịch sử có liên tục không?** Có yêu cầu hợp lệ, người thực hiện, kết quả kiểm tra, liên kết niêm phong cũ với mới và người chấp nhận đầu ra không?

Không được rút gọn ba câu hỏi thành một ô “tem OK”. Một niêm phong có vẻ nguyên vẹn không tự chứng minh đủ hàng, đúng hàng hay đúng người nhận. Một ảnh kiện sau đóng không chứng minh toàn bộ quá trình trước đó. Ngược lại, bao bì bất thường không tự chứng minh đã mất hàng hoặc ai là người gây ra.

| Dữ kiện quan sát được | Có thể ghi nhận | Không được tự suy ra |
|---|---|---|
| Mã niêm phong hiện tại khớp hồ sơ | Đối chiếu mã thành công tại điểm quan sát | Đủ toàn bộ hàng bên trong |
| Không đọc được số trên vật tư | Không xác minh được mã; cần xử lý theo ngoại lệ | Mã chắc chắn sai hoặc có hành vi cố ý |
| Có ảnh trước và sau đóng lại | Có hai bằng chứng ở các mốc được ghi nhận | Không có thay đổi nào giữa hai mốc |
| Cân nặng tăng sau thay bao bì | Chênh lệch khối lượng đã đo | Đã thêm hàng hoặc đủ hàng |
| Người nhận ký nhận hai trong ba kiện | Có kết quả nhận cho hai kiện được chỉ rõ | Cả đơn đã giao đủ hoặc đã thu đủ COD |

Điểm quan trọng là **ghi đúng mức độ chắc chắn**. “Không quan sát được”, “chưa kiểm đếm” và “đã kiểm đếm đủ theo danh sách X” là ba kết quả khác nhau. Ghi một giá trị trung tính, có lý do, tốt hơn buộc nhân viên chọn “nguyên vẹn” để qua màn hình.

## 2. Tách các đối tượng để không làm mất lịch sử

### 2.1. Đơn hàng, kiện, vận đơn và lần giao

- **Đơn hàng** thể hiện nhu cầu thương mại: mặt hàng, số lượng, giá trị, điều kiện chấp nhận giao một phần.
- **Kiện hàng** là đối tượng vật lý được quản lý trong luồng kho và giao nhận. Một đơn có thể có nhiều kiện; một kiện có thể đi qua nhiều lần đóng lại theo chính sách định danh đã thống nhất.
- **Vận đơn** là hồ sơ vận chuyển liên kết các kiện, bên gửi, bên nhận và dịch vụ. Không lấy mã vận đơn thay cho mã kiện khi cần ghi nhận bất thường riêng từng kiện.
- **Lần giao** là một lần thực hiện giao cho người nhận. Mở kiểm tra ở kho không tạo ra lần giao mới; đóng lại sau lần giao thất bại cũng không xóa lần giao trước.

Khi cho phép giao một phần, dữ liệu của một lần giao phải chỉ rõ những kiện hoặc dòng hàng được chấp nhận, bị từ chối, còn giữ và tiền thực thu. Trạng thái niêm phong là một chiều thông tin hỗ trợ quyết định, không thay thế kết quả giao nhận.

### 2.2. Một kiện có nhiều phiên bản đóng gói

Để đọc lịch sử rõ ràng, mô hình minh họa dùng:

| Đối tượng | Ví dụ | Ý nghĩa |
|---|---|---|
| Kiện | `K-402-B` | Định danh đơn vị được theo dõi trong tình huống |
| Phiên bản đóng gói | `PK-402-B-V1`, `PK-402-B-V2` | Mỗi đầu ra đóng gói được xác nhận; không sửa đè phiên bản cũ |
| Vị trí niêm phong | `MAIN` | Vị trí nghiệp vụ do doanh nghiệp quy ước để tránh mơ hồ khi có nhiều vật tư |
| Mã niêm phong | `NF-12002`, `NF-12112` | Định danh vật tư gắn với một phiên bản và vị trí |
| Hồ sơ xử lý | `HS-071` | Yêu cầu, phê duyệt, mở được phép, kiểm tra, đóng lại và nghiệm thu |
| Sự kiện | `EV-071-06` | Một hành động hoặc quan sát, có tác nhân và mốc thời gian |
| Bằng chứng | `BC-071-03` | Ảnh, biên bản hoặc tài liệu được tham chiếu trong hồ sơ |

Trong mô hình này, thay vật tư niêm phong sau một lần mở được phép tạo phiên bản đóng gói mới và liên kết về phiên bản cũ. Không sửa `NF-12002` thành `NF-12112` trên toàn bộ lịch sử như thể mã cũ chưa từng tồn tại.

Có thể giữ mã kiện khi chỉ thay bao bì, không thay nội dung và chính sách định danh nội bộ cho phép. Nếu tách một kiện thành hai, gộp nhiều kiện hoặc thay cấu trúc đơn vị logistics, phải thực hiện quy tắc định danh và quan hệ nguồn–đích riêng; không mặc định giữ mã cũ cho mọi đầu ra. Nếu áp dụng SSCC, cần đối chiếu quy tắc GS1 cho đơn vị logistics với đối tác, không xem ví dụ mã nội bộ trong bài là SSCC. GS1 mô tả SSCC là khóa nhận diện đơn vị logistics, giúp liên kết đơn vị vật lý với thông tin liên quan. [GS1: Logistics unit và cách nhận diện](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-).

### 2.3. Đổi nhãn không đồng nghĩa mở kiện

Ba hành động cần phân biệt trong yêu cầu và báo cáo:

- In lại nhãn vận chuyển vì bản in khó đọc: không tự phát sinh sự kiện mở hoặc phiên bản nội dung mới.
- Sửa lỗi nhập mã niêm phong: là đính chính dữ liệu có căn cứ; không biến thành lần thay niêm phong vật lý.
- Mở có phép, kiểm tra rồi đóng lại: là chuỗi sự kiện vật lý mới; kể cả khi không đổi hàng vẫn phải lưu đầu vào, đầu ra và lý do.

Nếu một thao tác thực tế vừa in lại nhãn vừa đóng lại, có thể liên kết trong cùng hồ sơ xử lý, nhưng không gộp đến mức mất sự khác nhau giữa hai hành động.

## 3. Xác định ranh giới trách nhiệm và điều kiện được phép

### 3.1. Ai quyết định, ai thực hiện, ai nhận đầu ra?

BA cần lập bảng thẩm quyền theo từng lý do nghiệp vụ, thay vì cấp một quyền “sửa kiện” chung cho mọi nhân viên.

| Vai trò minh họa | Trách nhiệm chính | Không tự được làm chỉ vì có vai trò này |
|---|---|---|
| Nhân viên tiếp nhận | Quan sát, đối chiếu, ghi nhận sai khác; đưa vào khu chờ theo quy trình | Kết luận trách nhiệm bồi thường hoặc tự mở mọi kiện |
| Người đang giữ kiện | Bảo quản, xác nhận vị trí và bàn giao vật lý | Chuyển trách nhiệm cho người khác chỉ bằng việc gửi yêu cầu |
| Người phê duyệt | Kiểm tra căn cứ, phạm vi và điều kiện mở/đóng lại | Thay cho chứng cứ thực hiện hoặc xác nhận đã đếm hàng |
| Người kiểm tra/đóng gói | Thực hiện trong phạm vi được duyệt, ghi đầu vào và đầu ra | Mở thêm kiện khác, tự thay nội dung hoặc sửa tiền COD |
| Người kiểm chứng đầu ra | Đối chiếu kết quả, niêm phong mới, chênh lệch và điều kiện bàn giao | Xóa bất thường cũ vì đầu ra đã đạt |
| Điều phối giao nhận | Quyết định tuyến xử lý tiếp theo theo trạng thái đủ điều kiện | Bỏ qua giữ hàng đang hiệu lực để kịp chuyến |
| Đối soát COD | Đối chiếu nghĩa vụ, thực thu, nộp tiền và điều chỉnh được duyệt | Tự xem đóng lại kiện là thu tiền hoặc hoàn tiền |

Một doanh nghiệp nhỏ có thể gộp vai trò. Khi đó cần xác định ngoại lệ kiểm soát, ví dụ người giám sát xem lại hồ sơ trước xuất kho. Không mô tả hai tài khoản của cùng một người là hai người xác nhận độc lập.

### 3.2. Yêu cầu được duyệt phải có phạm vi

Một phê duyệt có ích cần gắn với:

- Đúng kiện và phiên bản hiện tại; đúng hồ sơ bất thường hoặc yêu cầu phục vụ.
- Mục đích cụ thể: kiểm đếm theo yêu cầu hợp lệ, xử lý bao bì hỏng, đóng lại sau kiểm tra được cho phép.
- Địa điểm, người hoặc nhóm được thực hiện; các điều kiện cần có trước khi bắt đầu.
- Mức kiểm tra: chỉ bao bì, đếm đơn vị hàng theo danh sách, hay nội dung khác được cho phép rõ ràng.
- Điều kiện đầu ra, người chấp nhận kết quả, trường hợp phải dừng và xin quyết định bổ sung.
- Hiệu lực, cơ chế thu hồi và xử lý nếu phiên bản kiện đã thay đổi trước khi thực hiện.

Ví dụ, phê duyệt “thay bao bì ngoài và kiểm đếm 10 quyển vở của kiện B” không bao hàm quyền thay hàng, chia kiện, mở kiện C hoặc điều chỉnh khoản phải thu. Nếu phát hiện chênh lệch, nhân viên ghi nhận và dừng ở điểm quyết định phù hợp, không tự sửa danh sách kỳ vọng để làm cho số đếm khớp.

### 3.3. Yêu cầu khẩn không xóa nghĩa vụ lưu vết

Nếu doanh nghiệp có luồng xử lý khẩn, BA phải mô tả rõ ai được kích hoạt, phạm vi, dữ liệu bắt buộc tại chỗ và bước rà soát sau đó. Không cho phép tùy chọn “khẩn” trở thành cách bỏ qua mọi phê duyệt. Với hàng nghi có rủi ro an toàn hoặc nằm ngoài năng lực xử lý, chuyển sang quy trình an toàn chuyên biệt; bài này không coi mở kiểm tra là lựa chọn mặc định.

## 4. Luồng mở được phép và đóng lại có kiểm soát

Luồng sau là mô hình nghiệp vụ tham khảo. “Tạm giữ” là giữ khỏi luồng xử lý tiếp theo theo quy trình của doanh nghiệp, không đồng nghĩa kết luận vi phạm.

```mermaid
flowchart TD
    A[Tiếp nhận kiện và đối chiếu hồ sơ] --> B{Quan sát có bất thường hoặc có yêu cầu kiểm tra?}
    B -- Không --> C[Ghi quan sát và bàn giao theo luồng thường]
    B -- Có --> D[Lập hồ sơ và xác định người giữ kiện]
    D --> E[Áp dụng giữ xử lý nếu quy tắc yêu cầu]
    E --> F[Đề nghị phạm vi kiểm tra hoặc đóng lại]
    F --> G{Phê duyệt hợp lệ và đúng phiên bản?}
    G -- Không --> H[Chờ quyết định hoặc từ chối yêu cầu]
    G -- Có --> I[Đối chiếu đầu vào và ghi bằng chứng trước mở]
    I --> J[Thực hiện kiểm tra trong phạm vi được phép]
    J --> K{Có chênh lệch ngoài phạm vi?}
    K -- Có --> L[Ghi nhận và xin quyết định bổ sung]
    L --> F
    K -- Không --> M[Đóng lại và gắn niêm phong mới]
    M --> N[Đối chiếu đầu ra và liên kết phiên bản]
    N --> O{Đủ điều kiện chấp nhận và bỏ giữ?}
    O -- Không --> P[Giữ nguyên trách nhiệm và xử lý tồn tại]
    O -- Có --> Q[Bàn giao đầu ra có xác nhận]
    Q --> R[Theo dõi giao nhận và đối soát riêng]
```

### Bước 1: Tiếp nhận và ghi quan sát trước khi thay đổi

Nhân viên quét mã kiện, đối chiếu mã niêm phong kỳ vọng, ghi mã quan sát được và tình trạng bên ngoài. Nếu không đọc được thì ghi nguyên nhân; không nhập lại mã kỳ vọng vào ô “mã quan sát” để tránh tạo bằng chứng giả về việc đã đối chiếu.

Bằng chứng trước xử lý nên thể hiện đúng kiện và đúng phạm vi bất thường, kèm liên kết hồ sơ. Việc chụp, lưu, truy cập ảnh phải tuân theo chính sách riêng tư của doanh nghiệp; không thu thập tùy tiện thông tin cá nhân hoặc tài liệu bên trong không liên quan. Cân nặng chỉ là một phép đo tại mốc cụ thể, với đơn vị, thiết bị hoặc nguồn đo phù hợp.

### Bước 2: Xác nhận quyền giữ hàng và quyền mở

Người thực hiện phải kiểm tra kiện vẫn ở vị trí được phép, vẫn đúng phiên bản và chưa được bàn giao khỏi quyền kiểm soát. Nếu hồ sơ đang chỉ định bên kho giữ nhưng bản quét gần nhất cho thấy đã giao cho tài xế, đó là xung đột cần xác minh trước khi tiếp tục.

Một nút phê duyệt trên hệ thống không chứng minh kiện đã có mặt. Ngược lại, kiện có mặt tại bàn kiểm tra không chứng minh đã có quyền mở. Hai điều kiện phải được kiểm tra riêng.

### Bước 3: Ghi việc mở và kết quả kiểm tra đúng mức

Hồ sơ ghi người thực hiện, thời điểm, nơi thực hiện, niêm phong đầu vào, căn cứ và những người xác nhận theo chính sách. Kết quả kiểm đếm phải đối chiếu với phiên bản danh sách kỳ vọng cụ thể, không chỉ ghi “đủ” mà không biết đủ so với tài liệu nào.

Nếu chỉ được kiểm tra bao bì ngoài, kết quả nội dung vẫn là “chưa kiểm tra”. Nếu kiểm đếm 10 quyển vở thì không được suy ra chất lượng từng trang hoặc đặc tính khác chưa kiểm tra. Mọi thay đổi số lượng, cấu trúc kiện hoặc xử lý hàng chênh lệch phải có quyết định phù hợp, không được hợp thức hóa bằng việc đóng lại.

### Bước 4: Xác nhận đầu ra và niêm phong mới

Ghi phiên bản đóng gói mới, mã niêm phong mới theo vị trí quy ước, thành phần hàng được xác nhận, số đo sau đóng, người thực hiện và bằng chứng. Vật tư cũ được ghi nhận kết thúc sử dụng trong hồ sơ; việc lưu giữ vật chứng vật lý, nếu cần, theo quy trình của doanh nghiệp. Không xóa mã cũ và không cho mã đã kết thúc sử dụng quay lại danh sách vật tư sẵn dùng một cách im lặng.

Với nhiều vị trí niêm phong, phải đối chiếu đủ danh sách vị trí bắt buộc của kiểu đóng gói. Một ảnh có mã `MAIN` không thay cho xác nhận mọi vị trí khác đều đạt.

### Bước 5: Nghiệm thu, bỏ giữ và bàn giao

Đầu ra đã đóng lại chưa chắc đã đủ điều kiện đi tiếp. Có thể còn thiếu bằng chứng, chờ chấp thuận thay bao bì, chờ giải quyết chênh lệch hàng hoặc còn một lệnh giữ khác. Người có quyền bỏ giữ phải căn cứ từng lý do giữ đang hiệu lực.

Bàn giao cần ghi rõ bên giao, bên nhận, phiên bản kiện, mã niêm phong hiện tại, quan sát của bên nhận và thời điểm chấp nhận. Nếu bên nhận chỉ chấp nhận một phần danh sách, phần chưa nhận vẫn phải có người giữ chịu trách nhiệm. Hệ thống không được tự chuyển toàn bộ bảng kê sang “đã nhận” chỉ vì một kiện đã quét thành công.

## 5. Mô hình dữ liệu nghiệp vụ đủ để dựng lại câu chuyện

### 5.1. Hồ sơ đóng lại và sự kiện không phải một trường ghi chú

| Nhóm dữ liệu | Tối thiểu cần làm rõ | Câu hỏi vận hành được trả lời |
|---|---|---|
| Liên kết đối tượng | Đơn, vận đơn, kiện, phiên bản đầu vào/đầu ra, hồ sơ xử lý | Đã xử lý đúng đối tượng nào? |
| Căn cứ và thẩm quyền | Lý do, yêu cầu gốc, phạm vi duyệt, người duyệt, hiệu lực | Vì sao và theo quyền nào? |
| Quan sát đầu vào | Mã kỳ vọng, mã thực quan sát, mức kiểm tra, ảnh/biên bản | Trước thay đổi đã biết điều gì? |
| Thực hiện | Loại sự kiện, người làm, vai trò tại thời điểm đó, nơi làm | Ai đã làm gì ở đâu? |
| Nội dung và số đo | Danh sách tham chiếu, số đếm, đơn vị, chênh lệch, khối lượng | Đã kiểm gì và kết quả ra sao? |
| Đầu ra | Phiên bản mới, mã niêm phong mới, quan hệ cũ–mới | Hiện cần đối chiếu theo bộ nào? |
| Bàn giao | Bên giao/nhận, phần được nhận, phần còn giữ, thời điểm | Trách nhiệm đang ở đâu? |
| Kiểm soát dữ liệu | Mã sự kiện, thời gian thực tế/tiếp nhận, nguồn, tham chiếu đính chính | Có trùng, gửi muộn hoặc sửa sai không? |
| Ngoại lệ | Lệnh giữ, trạng thái chứng cứ, người xử lý tiếp, hạn theo chính sách | Điều gì đang chặn kiện đi tiếp? |

Ảnh không thay thế dữ liệu có cấu trúc; dữ liệu có cấu trúc cũng không làm ảnh tự đáng tin. Một mã bằng chứng phải trỏ tới đúng nội dung có quyền truy cập phù hợp, biết nguồn tạo và tình trạng sẵn có. Ghi được mã tệp nhưng tệp tải lên thất bại cần được hiển thị là thiếu bằng chứng, không coi là hoàn tất.

### 5.2. Một sự kiện minh họa

Khối dưới là mẫu trao đổi yêu cầu giữa BA và đội triển khai, **không phải lược đồ chuẩn EPCIS hoặc API bắt buộc**. Các mã đều là giả định.

```json
{
  "eventId": "EV-071-06",
  "eventType": "PACKAGING_OUTPUT_ACCEPTED",
  "parcelId": "K-402-B",
  "handlingCaseId": "HS-071",
  "inputPackagingVersion": "PK-402-B-V1",
  "outputPackagingVersion": "PK-402-B-V2",
  "previousSealIds": ["NF-12002"],
  "currentSealIds": ["NF-12112"],
  "contentReference": "CONTENT-402-B-R1",
  "inspectionScope": "COUNT_AUTHORIZED_ITEMS",
  "inspectionResult": "10_NOTEBOOKS_MATCH_REFERENCE",
  "performedBy": "NV-017",
  "acceptedBy": "GS-004",
  "eventTime": "2026-06-18T10:10:00+07:00",
  "receivedAt": "2026-06-18T10:12:00+07:00",
  "locationId": "HUB-BENCH-02",
  "evidenceIds": ["BC-071-03", "BC-071-04"],
  "holdRelease": "SEPARATE_AUTHORIZATION_REQUIRED"
}
```

Từ mẫu này, BA cần xác nhận thêm: ai là người thực hiện đóng gói, ai là người nghiệm thu, hai vai trò có bắt buộc khác nhau không; bản ghi nhận đầu ra có phải chờ xác nhận riêng không; điều kiện bỏ giữ nào còn tồn tại. Không nên suy từ tên sự kiện rằng mọi loại giữ đã tự động hết hiệu lực.

### 5.3. Tách thời gian xảy ra và thời gian hệ thống nhận

Sự kiện phát sinh lúc 10:10 có thể được tiếp nhận lúc 10:12 hoặc muộn hơn khi mất kết nối. Dùng thời gian tiếp nhận làm thời gian thao tác sẽ làm sai câu chuyện bàn giao. GS1 EPCIS phân biệt thông tin sự kiện về đối tượng, thời gian, địa điểm, bối cảnh nghiệp vụ; trường `recordTime` của kho EPCIS mang ý nghĩa thời điểm sự kiện được kho ghi nhận. Đây là tham khảo hữu ích khi phân tích nhật ký, không có nghĩa hệ thống minh họa đã triển khai EPCIS. [GS1 EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/), [GS1 EPCIS: ObjectEvent và recordTime](https://ref.gs1.org/epcis/ObjectEvent).

Tên `receivedAt` trong mẫu là tên nội bộ, không tự đồng nhất với mọi định nghĩa thời gian của đối tác. Cần thống nhất múi giờ, nguồn thời gian, cách biểu thị độ tin cậy khi thiết bị lệch giờ và cách xử lý khi trình tự có mâu thuẫn. Không chỉ sắp xếp chuỗi thời gian rồi mặc định quan hệ nguyên nhân đã đúng.

## 6. Quy tắc trạng thái: không dùng một chữ “đã niêm phong” cho mọi thứ

Một kiện có ít nhất bốn chiều độc lập cần nhìn được trên màn hình nghiệp vụ:

1. **Tình trạng quan sát niêm phong**: khớp và quan sát được, bất thường, không xác minh được, chưa quan sát.
2. **Tình trạng xử lý đóng gói**: đang chờ phép, được phép, đang xử lý, chờ nghiệm thu, đã nghiệm thu, cần quyết định bổ sung.
3. **Tình trạng giữ và quyền đi tiếp**: có lý do giữ hiệu lực nào không, ai được bỏ giữ.
4. **Trạng thái luân chuyển và giao nhận**: đang ở kho, đang vận chuyển, đang giao, giao một phần, hoàn; gắn với trách nhiệm giữ thực tế.

COD là chiều đối soát tài chính riêng. Một kiện “đã đóng lại” không có nghĩa “đã giao”, và “đã giao” không có nghĩa “đã nộp tiền COD về đơn vị”.

| Sự kiện | Điều kiện minh họa | Kết quả được phép | Không được tự động gây ra |
|---|---|---|---|
| Phát hiện mã không khớp | Xác định được kiện, có mã quan sát và nguồn | Lập ngoại lệ; áp giữ nếu quy tắc yêu cầu | Kết luận mất hàng hoặc sửa mã kỳ vọng |
| Phê duyệt kiểm tra | Đúng phiên bản, phạm vi và người duyệt | Cho phép bước thực hiện trong phạm vi | Ghi là đã mở hoặc đã kiểm đủ |
| Ghi kết quả kiểm tra | Đã thực hiện theo phạm vi; có căn cứ | Lưu kết quả và các chênh lệch | Xóa quan sát bất thường ban đầu |
| Xác nhận đóng lại | Có đầu ra, mã mới và liên kết cũ–mới | Tạo phiên bản đóng gói chờ/đã nghiệm thu theo chính sách | Bỏ mọi lệnh giữ, đổi COD, giao thành công |
| Chấp nhận bàn giao | Bên nhận và phạm vi nhận được xác nhận | Đổi người giữ cho đúng phần đã nhận | Chuyển cả phần bị từ chối |
| Ghi nhận giao một phần | Có kết quả theo kiện/dòng và điều kiện dịch vụ | Cập nhật phần giao, phần còn giữ, số tiền phù hợp | Đóng toàn bộ đơn hoặc đánh dấu thu đủ |
| Đính chính mã nhập sai | Có căn cứ, thẩm quyền và liên kết bản gốc | Thêm đính chính, giữ bản gốc kiểm toán | Tạo một lần mở vật lý không xảy ra |

### Các bất biến nên ghi rõ trong yêu cầu

- Mỗi kiện đang lưu chuyển phải xác định được một trách nhiệm giữ có hiệu lực hoặc một ngoại lệ trách nhiệm đang được xử lý; không để kiện “không thuộc ai” sau khi bên nhận từ chối.
- Phiên bản đầu ra đã nghiệm thu phải truy được về đầu vào và hồ sơ cho phép; không có phiên bản mới rời rạc không biết từ đâu đến.
- Trong mô hình minh họa, một mã niêm phong đang sử dụng không đồng thời được gán cho hai kiện khác nhau. Nếu dữ liệu vi phạm, tạo xung đột để xác minh, không âm thầm chọn kiện cập nhật sau.
- Mở lại một kiện sau khi đã nghiệm thu đầu ra cần một bước nghiệp vụ mới tương ứng; không mở khóa bản cũ để viết lại toàn bộ lịch sử.
- Tổng lượng hàng đầu vào phải được giải thích bởi lượng đầu ra và các lượng chênh lệch/xử lý có căn cứ, theo cùng đơn vị đo; không dùng chênh khối lượng bao bì để bù số lượng mặt hàng.
- Chỉ bỏ một lệnh giữ khi có quyết định đủ quyền cho lý do đó; bỏ giữ do bao bì không tự bỏ giữ do địa chỉ hoặc đối soát khác.

## 7. Xử lý quét trùng, gửi muộn, sai thứ tự và đính chính

### 7.1. Quét trùng không tạo một lần mở nữa

Cần phân biệt ba trường hợp:

| Tình huống | Cách hiểu nghiệp vụ | Cách xử lý minh họa |
|---|---|---|
| Cùng `eventId`, cùng nội dung được gửi lại | Gửi lại một sự kiện đã có | Ghi nhận đã nhận; không tăng số lần mở, không tạo phiên bản mới |
| Cùng `eventId`, nội dung khác | Xung đột dữ liệu, không phải bản cập nhật hiển nhiên | Giữ căn cứ hai lần gửi, chờ xác minh; không ghi đè |
| Hai mã sự kiện khác nhau, cùng quét mã kiện gần nhau | Có thể hai quan sát thật hoặc thao tác lặp | Kiểm tra loại thao tác và ngữ cảnh; không chỉ dựa khoảng thời gian để xóa |

Hai lần quan sát cùng một niêm phong ở hai điểm bàn giao là hai dữ kiện có ích. Ngược lại, mạng gửi lại một lần xác nhận đóng gói không được sinh thêm phiên bản V3. Tiêu chí “không tác động lặp” phải gắn với thao tác nghiệp vụ, không chỉ là chống trùng ảnh hoặc chống trùng mã kiện.

### 7.2. Gửi muộn không được kéo trạng thái hiện tại về quá khứ

Giả sử kho thực hiện mở có phép lúc 09:40, đóng lại lúc 10:00, nghiệm thu lúc 10:10 và bàn giao lúc 10:20. Vì một thiết bị ngoại tuyến, sự kiện mở đến hệ thống sau sự kiện bàn giao.

Hệ thống cần giữ thời gian thực tế và thời gian tiếp nhận, bổ sung sự kiện vào lịch sử với nhãn gửi muộn. Không được đổi trạng thái hiện tại từ “đã bàn giao phiên bản V2” thành “đang mở V1” chỉ vì bản ghi mở được nhận sau cùng. Đồng thời phải kiểm tra liên kết hồ sơ và phiên bản: nếu dữ kiện muộn mâu thuẫn với điều đã xác nhận, tạo ngoại lệ cần rà soát, không tự giả định tất cả đều hợp lệ.

Trường hợp chỉ có sự kiện nghiệm thu mà thiếu sự kiện cho phép hoặc thực hiện, đầu ra có thể đang **chờ xác minh chuỗi hồ sơ** theo chính sách. BA phải xác định rõ có được bàn giao khi thiếu chuỗi này hay không. Không thiết kế kiểu vừa khóa mọi thao tác ngoại tuyến vừa tuyên bố vận hành ngoại tuyến không bị gián đoạn.

### 7.3. Quyền xử lý khi ngoại tuyến cần được định nghĩa trước

Chính sách minh họa: thiết bị ngoại tuyến được ghi quan sát và giữ kiện; chỉ được thực hiện mở nếu có phê duyệt đã được xác nhận còn hiệu lực trong phạm vi cho phép và cơ chế vận hành ngoại tuyến được doanh nghiệp chấp thuận. Không thể xác minh quyền thì chờ quyết định, không tự cấp quyền trên thiết bị.

Khi kết nối trở lại, hệ thống đối chiếu phiên bản, thẩm quyền, mã vật tư và trạng thái giữ. Cần thông báo rõ ba kết quả: tiếp nhận hợp lệ, tiếp nhận nhưng đang chờ xác minh, hoặc từ chối áp dụng vì xung đột. “Đã tải lên” không đồng nghĩa “đã được chấp nhận để đi tiếp”.

### 7.4. Sửa sai bằng bản đính chính có liên kết

Nếu nhân viên nhập `NF-12121` nhưng ảnh và biên bản đúng là `NF-12112`, người có quyền lập đính chính nêu trường sai, giá trị đúng, căn cứ và lý do. Bản gốc vẫn tồn tại để truy vết. Các báo cáo phải phân biệt dữ liệu gốc và giá trị đang được áp dụng sau đính chính.

Nếu không có đủ căn cứ xác định mã thực tế, không “sửa cho khớp” bằng trí nhớ. Tạo ngoại lệ cần kiểm tra theo thẩm quyền. Đính chính dữ liệu không thể dùng thay cho chứng cứ về một hành động vật lý chưa được ghi nhận.

## 8. Sản phẩm mẫu: thay bao bì nhưng không thay hàng

### 8.1. Dữ kiện ban đầu

Ngày D, kho A xử lý đơn `DH-402`, vận đơn `VD-402`. Người nhận được phép chấp nhận theo nguyên kiện; tiền hàng được phân bổ như dưới. Giả định phí vận chuyển đã thanh toán riêng, không có giảm giá, không thu thêm phí tại cửa, và tiền COD chỉ là tiền của phần hàng được nhận. Những điều kiện này là chính sách của tình huống, không suy rộng sang dịch vụ khác.

| Kiện | Nội dung đã đóng tại kho A | Giá trị và COD phân bổ | Phiên bản ban đầu | Niêm phong ban đầu |
|---|---|---:|---|---|
| `K-402-A` | 6 quyển sách × 100.000 đồng | 600.000 đồng | `PK-402-A-V1` | `NF-12001` |
| `K-402-B` | 10 quyển vở × 40.000 đồng | 400.000 đồng | `PK-402-B-V1` | `NF-12002` |
| `K-402-C` | 10 bộ bút × 20.000 đồng | 200.000 đồng | `PK-402-C-V1` | `NF-12003` |
| **Tổng** | **26 đơn vị hàng** | **1.200.000 đồng** | | |

Ba mã kiện là mã nội bộ của tình huống. Không coi các mã này là mã chuẩn quốc tế. Danh sách kỳ vọng của kiện B là `CONTENT-402-B-R1`, xác nhận 10 quyển vở. Tại kho A, khối lượng cả bao bì của B được ghi 3,10 kg.

### 8.2. Xử lý tại trung chuyển

| Mốc ngày D, giờ địa phương UTC+07 | Sự kiện thực tế | Hồ sơ và tác động |
|---|---|---|
| 09:00 | Nhận ba kiện tại trung chuyển H | Ghi người nhận trách nhiệm giữ cho từng kiện |
| 09:05 | Quan sát B có góc bao bì rách; đọc được `NF-12002` nhưng chưa xác nhận được toàn bộ tình trạng niêm phong | Lập `HS-071`, lưu quan sát và bằng chứng; giữ B khỏi xuất chuyến |
| 09:20 | Giám sát duyệt thay bao bì ngoài và đếm 10 quyển vở của B | Phê duyệt đúng V1; không cho thay hàng, không chia kiện |
| 09:40 | Nhân viên được phân công thực hiện kiểm tra trong phạm vi đã duyệt | Ghi thao tác, người, vị trí, đầu vào và chứng cứ |
| 09:50 | Đếm được 10 quyển vở, khớp `CONTENT-402-B-R1`; không phát hiện chênh lệch trong phạm vi kiểm tra | Không sửa danh sách kỳ vọng, không kết luận những đặc tính chưa kiểm |
| 10:00 | Đóng lại B; dùng `NF-12112`; cân cả bao bì 3,18 kg | Tạo `PK-402-B-V2`, liên kết V1 và `HS-071` |
| 10:10 | Người kiểm chứng chấp nhận đầu ra với đủ bằng chứng bắt buộc | Ghi nghiệm thu; giám sát xử lý bỏ lệnh giữ bao bì theo quyền riêng |
| 10:20 | Bàn giao A-V1, B-V2, C-V1 cho nhân viên giao nhận | Bên nhận đối chiếu phiên bản và mã hiện hành từng kiện |

Khối lượng tăng `3,18 − 3,10 = 0,08 kg`, được giải thích trong hồ sơ là khác biệt bao bì đã thay theo dữ kiện tình huống. Việc đủ 10 quyển vở đến từ kiểm đếm có căn cứ, không đến từ dấu bằng khối lượng. Trong thực tế, mức chênh đo, độ chính xác phép cân và căn cứ giải thích phải được định nghĩa theo quy trình của doanh nghiệp.

Sau 10:20, truy vấn hiện hành của B cho biết V2, `NF-12112`, người giao nhận đang giữ. Truy vấn lịch sử vẫn thấy V1, `NF-12002`, quan sát 09:05 và chuỗi xử lý. “Đã nghiệm thu V2” không xóa dấu vết bất thường ở V1.

### 8.3. Giao một phần và COD

Trong lần giao `LG-402-01`, người nhận chấp nhận A và B, từ chối C vì thay đổi nhu cầu. Đây là lý do kinh doanh được ghi nhận của tình huống; không quy thành lỗi niêm phong. Người giao nhận ghi quan sát niêm phong hiện hành cho từng kiện, bằng chứng nhận A/B và bằng chứng từ chối C theo quy trình.

- A: đã giao trong lần `LG-402-01`, COD thực thu 600.000 đồng.
- B: đã giao trong cùng lần, tham chiếu **V2 và `NF-12112`**, COD thực thu 400.000 đồng.
- C: chưa giao, vẫn do người giao nhận giữ để thực hiện luồng hoàn; COD thực thu 0 đồng.
- Kết quả lần giao: giao một phần; không được ghi cả ba kiện đã giao.

COD phải thu của phần được nhận là `600.000 + 400.000 = 1.000.000 đồng`. Thực thu 1.000.000 đồng, nên chênh giữa phải thu phần nhận và thực thu bằng 0. Phần 200.000 đồng của C chưa phát sinh thu trong lần này; không ghi là người giao nhận thiếu nộp 200.000 đồng chỉ vì tổng COD ban đầu là 1.200.000 đồng.

Khi nộp tiền, bảng kê liên kết `LG-402-01`, A, B và khoản thu 1.000.000 đồng. Xác nhận kho/quỹ nhận tiền là sự kiện riêng, không sinh ra từ ảnh giao hàng hoặc từ việc đóng lại B. C được bàn giao hoàn có quan sát `NF-12003`; nếu sau đó phát sinh mở kiểm tra được phép, phải lập chuỗi xử lý riêng cho C, không tái sử dụng `HS-071` của B như một giấy phép chung.

### 8.4. Dữ liệu đến muộn và quét lặp trong chính tình huống

Giả sử riêng thiết bị ghi sự kiện mở B lúc 09:40 bị mất kết nối và chỉ gửi sự kiện lúc 10:25. Đơn vị có quy trình ngoại tuyến được chấp thuận, căn cứ phê duyệt đã được xác minh và biên bản tại chỗ. Khi nhận dữ liệu, hệ thống liên kết đúng `HS-071`, V1, người thực hiện và thời gian thực tế. Nó không đổi B từ đã bàn giao V2 về đang mở V1.

Nếu sự kiện nghiệm thu `EV-071-06` được gửi lại hai lần với cùng mã và cùng nội dung, chỉ có một tác động nghiệm thu. Phiên bản B vẫn là V2, không thành V3, không phát sinh thêm một lần mở, không tạo khoản thu mới. Nếu bản gửi lại cùng mã nhưng có niêm phong khác, hệ thống báo xung đột để xác minh thay vì chọn bản nhận sau.

Ba phép kiểm cuối ca phải cùng đúng: lịch sử vật lý của B liên tục; trách nhiệm giữ của C còn rõ; tiền đã thu và tiền đã nộp được đối soát riêng theo thực tế. Đúng một phép kiểm không thay thế hai phép còn lại.

### 8.5. Bộ quy tắc đầu ra bàn giao cho đội triển khai

Bộ quy tắc sau áp dụng trọn vẹn cho `DH-402`, nối dữ kiện đầu vào ở mục 8.1 với kết quả cuối ở mục 8.3–8.4. Mỗi dòng là một quyết định có thể kiểm thử, không phải quyền mở kiện ngoài quy trình đã duyệt.

| Mã | Điều kiện đầu vào | Quyết định và đầu ra bắt buộc |
|---|---|---|
| HS-R01 | B-V1 có quan sát 09:05; chưa có phép 09:20 | Lưu `HS-071`, quan sát và người giữ B; chặn thực hiện kiểm tra bên trong khi chưa đủ phép, không tự đổi `NF-12002` |
| HS-R02 | Phê duyệt đúng B-V1 và phạm vi đếm 10 quyển vở đã có; kiện vẫn trong quyền kiểm soát được xác nhận | Cho phép ghi sự kiện thực hiện thuộc `HS-071`; mọi nội dung ngoài phạm vi phải xin quyết định bổ sung |
| HS-R03 | Kiểm đếm khớp `CONTENT-402-B-R1`, đóng lại hợp lệ với `NF-12112`, bằng chứng đủ | Ghi B-V2 liên kết B-V1, giữ kết quả 10 quyển vở và hai số đo; nghiệm thu V2 không sửa quan sát cũ |
| HS-R04 | V2 đã được chấp nhận và lệnh giữ bao bì được người đủ quyền bỏ; không còn lệnh giữ chặn khác | Cho bàn giao đúng B-V2; chỉ đổi người giữ khi bên nhận xác nhận, không chỉ khi in bảng kê |
| HS-R05 | Mở V1 lúc 09:40 được gửi tới 10:25, chuỗi phê duyệt và thực hiện hợp lệ | Bổ sung lịch sử với cả hai thời điểm; hiện hành vẫn B-V2 đã bàn giao, không tạo V3 |
| HS-R06 | Gửi lại `EV-071-06` cùng nội dung / khác mã niêm phong | Cùng nội dung: một tác động duy nhất. Khác mã: lưu xung đột chờ xác minh, không ghi đè hoặc xem là đính chính tự động |
| HS-R07 | `LG-402-01` nhận A/B, từ chối C; thu 1.000.000 đồng theo điều kiện tình huống | A/B đã giao, B tham chiếu V2; C còn người giao nhận giữ và chờ hoàn; lần giao một phần, phải thu phần nhận = thực thu = 1.000.000 đồng |
| HS-R08 | Đã có kết quả giao và khoản thực thu nhưng chưa có xác nhận nhận tiền của kho/quỹ | Không tự đánh dấu đã nộp; bảng kê phải liên kết đúng A/B, `LG-402-01` và khoản thu để chờ chứng từ nộp riêng |

**Ảnh chụp dữ liệu nghiệp vụ cuối ca của tình huống:** B giữ được cả V1/`NF-12002` và V2/`NF-12112` trong lịch sử, hiện hành đã giao ở V2; C chưa giao và còn trách nhiệm giữ xác định. Nghĩa vụ thu của A/B là 1.000.000 đồng, đã thu đủ; trạng thái nộp tiền chỉ được cập nhật theo chứng từ riêng khi phát sinh. Không có dữ kiện nộp trong đề thì không kết luận đã nộp hoặc thiếu nộp.

### 8.6. Vì sao chọn thiết kế này?

1. **Phiên bản hóa đầu ra thay vì sửa mã tại chỗ:** V1 và V2 trả lời hai mốc vật lý khác nhau. Liên kết qua `HS-071` giúp người nhận hàng và người xử lý tranh chấp biết mã nào đúng tại từng lần bàn giao, không mất quan sát ban đầu.
2. **Tách nghiệm thu, bỏ giữ và nhận trách nhiệm:** Người nghiệm thu xác nhận chất lượng hồ sơ/đầu ra trong phạm vi; người bỏ giữ quyết định quyền đi tiếp; bên nhận xác nhận tiếp quản vật lý. Ba việc không nhất thiết xảy ra cùng lúc hoặc do cùng người, nên một nút “hoàn tất” không được gộp chúng một cách ngầm định.
3. **Dựng lịch sử theo quan hệ nghiệp vụ, không theo lần nhận dữ liệu cuối:** Sự kiện mở V1 đến muộn vẫn có ích cho kiểm toán nhưng không được hủy bàn giao V2 đã hợp lệ. Mã sự kiện và liên kết phiên bản ngăn gửi lại tạo một lần mở giả.
4. **Đối soát tiền theo phần được chấp nhận và từng dòng tiền:** C chưa được nhận nên 200.000 đồng của C không phải thiếu nộp trong lần giao này. Tách phải thu, thực thu và nộp tiền cho phép kho xử lý niêm phong mà không vô tình thay đổi nghĩa vụ tài chính.

**Nhánh biên cần thử riêng:** Nếu ảnh sau đóng còn chờ tải lên và chính sách yêu cầu đủ ảnh trước nghiệm thu, B ở trạng thái chờ nghiệm thu, lệnh giữ chưa được bỏ và người giữ trước đó vẫn chịu trách nhiệm cho đến bàn giao hợp lệ. Không áp luôn kết quả thành công của bảng trên; cần hoàn tất chứng cứ rồi đánh giá lại điều kiện HS-R03/HS-R04. Nhánh này độc lập với kết quả chuẩn đã mô tả, không sửa ngược dữ kiện ca chuẩn.

## 9. Những nhánh ngoại lệ cần đặc tả riêng

Các dòng dưới là **ca độc lập**, không cộng dồn vào tình huống `DH-402`.

| Ngoại lệ | Phản ứng nghiệp vụ cần có | Cách tránh kết luận sai |
|---|---|---|
| Mã niêm phong quan sát khác mã kỳ vọng | Ghi cả hai, bằng chứng, người quan sát; áp luồng xác minh và giữ theo quy tắc | Không tự sửa kỳ vọng thành mã mới |
| Niêm phong không đọc được nhưng kiện còn mã | Ghi không xác minh được, mức quan sát, điều phối xử lý | Không đánh dấu nguyên vẹn chỉ để đủ trường |
| Phê duyệt còn trỏ V1 nhưng kiện hiện là V2 | Chặn áp dụng phê duyệt cũ, yêu cầu xem lại phạm vi | Không để giấy phép cũ mở mọi phiên bản tương lai |
| Đếm thiếu so với danh sách kỳ vọng | Ghi số kỳ vọng, thực đếm, đơn vị và phạm vi; giữ chờ quyết định | Không giảm số kỳ vọng để hệ thống báo đủ |
| Ảnh sau đóng chưa tải lên | Hiển thị chứng cứ chưa hoàn tất; quyền đi tiếp theo quy tắc cụ thể | Không coi mã tệp đã tạo là tệp đã sẵn sàng |
| Có hai xác nhận bàn giao cho hai bên khác nhau | Mở xung đột trách nhiệm, kiểm tra chứng cứ thực tế | Không suy người nhận bản ghi sau cùng đang giữ |
| Vật tư đã ghi gán cho kiện khác | Giữ xung đột định danh, xác minh nguồn cấp và dữ liệu | Không đổi mã một bên chỉ để qua kiểm tra |
| Người nhận chấp nhận hàng nhưng ghi chú niêm phong bất thường | Lưu đồng thời kết quả nhận, ghi chú và hồ sơ liên quan | Không xóa ghi chú vì POD đã ký |
| Tiền thực thu 900.000, phần nhận phải thu 1.000.000 | Ghi thiếu thu 100.000 theo dữ kiện, lập ngoại lệ COD; phân biệt nộp tiền | Không sửa kết quả niêm phong để giải thích tiền |
| Hàng hoàn đã về kho, chưa được phép mở | Ghi nhận hoàn và tình trạng quan sát; chờ đúng quyền xử lý | Không coi trạng thái hoàn là quyền mở không giới hạn |

Một ngoại lệ tốt luôn có chủ xử lý tiếp, phạm vi ảnh hưởng và điều kiện đóng. Chỉ gắn nhãn đỏ “lỗi niêm phong” mà không xác định kiện có được xuất tiếp hay ai đang giữ thì chưa giải quyết được vấn đề vận hành.

## 10. Tiêu chí nghiệm thu theo hành vi nhìn thấy được

Các tiêu chí dưới là ví dụ để đưa vào kiểm thử nghiệp vụ. Mỗi ca phải kiểm tra cả bản ghi lịch sử và tác động hiện hành, không chỉ thông báo thành công trên màn hình.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| NF-AC01 | Kiện V1 có yêu cầu hợp lệ nhưng chưa được duyệt; người thao tác chọn bắt đầu mở | Không ghi mở hợp lệ; nêu thiếu thẩm quyền, giữ yêu cầu và quan sát đã ghi |
| NF-AC02 | Phê duyệt đúng V1, đúng phạm vi; hoàn tất kiểm tra và đóng lại với mã mới | Có V2 liên kết V1, hồ sơ và bằng chứng; mã cũ vẫn truy được trong lịch sử |
| NF-AC03 | Người dùng chọn kết quả chỉ quan sát bao bì | Không tự sinh kết luận đã kiểm đếm nội dung; báo cáo hiện đúng mức kiểm tra |
| NF-AC04 | Gửi lại cùng mã sự kiện và cùng nội dung nghiệm thu | Không tăng số lần mở, số phiên bản, số kiện hoặc số tiền; trả kết quả nhận lặp phù hợp |
| NF-AC05 | Gửi cùng mã sự kiện nhưng đổi mã niêm phong | Có xung đột chờ xác minh; không ghi đè dữ liệu đã chấp nhận |
| NF-AC06 | Sự kiện mở V1 đến sau bàn giao V2, có chuỗi căn cứ hợp lệ | Lưu giờ thực tế và giờ tiếp nhận; hiện lịch sử muộn, không hồi quy trạng thái hiện tại |
| NF-AC07 | Sự kiện gửi muộn mâu thuẫn người giữ hoặc phiên bản | Hiển thị ngoại lệ chuỗi trách nhiệm; không áp dụng máy móc theo thời gian mới nhất |
| NF-AC08 | Có hai lý do giữ, chỉ lý do bao bì được giải quyết | Kiện vẫn chưa được phép đi tiếp nếu lý do còn lại đang chặn; truy được người quyết định |
| NF-AC09 | Bên nhận chỉ chấp nhận 2/3 kiện của bảng kê | Chuyển trách nhiệm đúng hai kiện; kiện còn lại và người giữ vẫn rõ, không đóng toàn bảng kê |
| NF-AC10 | Giao A/B nhận đủ, C từ chối trong chính sách tình huống | Kết quả giao một phần, thực thu 1.000.000; C không bị đánh dấu đã giao hoặc đã thu |
| NF-AC11 | Người có quyền đính chính mã nhập sai dựa trên bằng chứng | Giữ bản gốc, lý do, tác nhân và liên kết đính chính; không tạo lần mở vật lý mới |
| NF-AC12 | Chưa có tệp bằng chứng bắt buộc dù đã có mã tham chiếu | Trạng thái chứng cứ thể hiện thiếu; không qua nghiệm thu nếu chính sách yêu cầu đủ trước nghiệm thu |
| NF-AC13 | Mã mới đang có hiệu lực trên một kiện khác | Phát hiện xung đột và ngăn xác nhận đầu ra theo quy tắc, không tự thay mã hay gán kép |
| NF-AC14 | In lại nhãn vận chuyển mà không mở kiện | Lưu hành động in lại phù hợp; không đổi phiên bản đóng gói hoặc số lần mở |

Đối với ca ngoại tuyến, bổ sung kiểm tra trước và sau đồng bộ. Nhân viên phải nhìn thấy khác biệt giữa “đã lưu trên thiết bị”, “đã gửi”, “đã tiếp nhận” và “đã chấp nhận nghiệp vụ”. Thiết bị báo xanh nhưng kiện bị chặn ở cửa xuất mà không có lý do rõ ràng sẽ gây thao tác lách quy trình.

## 11. Câu hỏi BA nên chốt với kho, giao nhận và đối soát

### 11.1. Quyền và chứng cứ

- Loại bất thường nào chỉ cần ghi quan sát, loại nào bắt buộc giữ? Ai có quyền áp dụng và bỏ từng lý do giữ?
- Bên nào được cho phép mở, căn cứ từ chủ hàng hoặc hợp đồng được thể hiện ra sao? Phê duyệt có áp dụng khi đổi phiên bản không?
- Thế nào là “đã kiểm tra”: quan sát ngoài, đếm theo danh sách hay mức khác? Ai xác nhận kết quả và khi nào cần người kiểm chứng độc lập?
- Bằng chứng nào cần trước khi mở, sau đóng, lúc bàn giao? Ai được xem nội dung nhạy cảm, ai được tải xuống, lưu bao lâu theo chính sách được phê duyệt?

### 11.2. Định danh và thay đổi kiện

- Khi nào chỉ tạo phiên bản đóng gói, khi nào tạo mã kiện mới? Có đối tác nào yêu cầu quy tắc SSCC cần đối chiếu không?
- Nếu tách hoặc gộp, có lưu đầy đủ quan hệ nguồn–đích, nội dung và trách nhiệm cho từng đầu ra không?
- Mã niêm phong được cấp phát và đối chiếu theo phạm vi nào? Quy tắc kiểm tra mã trùng và tình trạng vật tư là gì?
- Sửa mã nhập sai khác với thay niêm phong thật được phân biệt trên màn hình, phân quyền và báo cáo ra sao?

### 11.3. Luân chuyển và tiền

- Kiện chờ kiểm tra có ảnh hưởng cả vận đơn hay chỉ kiện đó? Có được giao phần còn lại không và ai đồng ý?
- Bên nhận bàn giao có được nhận một phần bảng kê không? Phần còn lại nằm ở đâu và ai giữ?
- Cho phép giao một phần ở mức kiện hay dòng hàng? COD phân bổ theo căn cứ nào; phí và giảm giá xử lý riêng thế nào?
- Nếu POD đã có nhưng COD lệch, các trạng thái giao hàng, thu tiền, nộp tiền và hồ sơ tranh chấp có được giữ tách biệt không?

Câu trả lời cần được biến thành bảng quyết định, trường bắt buộc có điều kiện và tiêu chí nghiệm thu. Không để “theo thực tế” trở thành quy tắc duy nhất, vì khi có tranh chấp mỗi bên có thể mô tả thực tế khác nhau.

## 12. Theo dõi chất lượng mà không tạo động cơ che giấu

Các chỉ số chỉ có ý nghĩa khi mẫu số và phạm vi giống nhau. Không so kho xử lý nhiều hàng dễ móp với kho hàng nguyên thùng rồi kết luận ngay về năng suất hoặc lỗi của nhân viên.

| Chỉ số gợi ý | Cách định nghĩa minh họa | Cần xem cùng |
|---|---|---|
| Tỷ lệ kiện có hồ sơ đóng lại | Số kiện có ít nhất một lần đóng lại được ghi nhận / số kiện qua phạm vi theo dõi | Loại hàng, tuyến, lý do, số lần đóng lại trên từng kiện |
| Tỷ lệ chuỗi hồ sơ đầy đủ | Hồ sơ có đủ đầu vào, quyền, thực hiện, đầu ra và bàn giao theo chính sách / hồ sơ đến hạn hoàn tất | Hồ sơ còn trong thời gian xử lý, chứng cứ chờ đồng bộ |
| Thời gian chờ xử lý | Từ áp giữ đến quyết định đủ điều kiện đi tiếp hoặc chuyển luồng | Thời gian chờ phép, kiểm tra, thiếu chứng cứ, chờ đối tác |
| Tỷ lệ xung đột niêm phong | Số ca xung đột mã đã xác minh theo tiêu chí / số lần đối chiếu thuộc phạm vi | Mã nhập sai, vật tư khó đọc, đồng bộ muộn, xung đột thực |
| Ngoại lệ trách nhiệm chưa giải quyết | Số kiện chưa xác định được trách nhiệm giữ sau ngưỡng của quy trình | Tuổi ngoại lệ, vị trí cuối đã xác minh, người xử lý tiếp |

Không đặt mục tiêu “không có bất thường niêm phong” rồi buộc nhân viên ghi mọi kiện bình thường. Chỉ số có ích phải khuyến khích phát hiện và xử lý đúng, không khuyến khích bỏ ghi nhận. Tỷ lệ đóng lại giảm có thể do bao bì tốt hơn, nhưng cũng có thể do không lập hồ sơ; cần đọc cùng tỷ lệ chứng cứ đầy đủ và kết quả kiểm tra độc lập.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Hệ quả / nguyên nhân cần nhận diện | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Nhập mã kỳ vọng vào trường mã quan sát khi chưa đọc được vật tư | Tạo vẻ ngoài của một lần đối chiếu thành công dù chưa có dữ kiện; người nhận sau không biết mức chắc chắn | Tách mã kỳ vọng và mã quan sát, cho chọn “không đọc được/chưa quan sát đủ” cùng lý do và phạm vi; quyết định giữ theo chính sách |
| 2 | Thay mã niêm phong trên bản gốc sau đóng lại | Mọi lần bàn giao cũ dường như đã dùng mã mới, mất quan hệ trước–sau | Giữ V1 và mã cũ; tạo V2, mã mới, liên kết hồ sơ cho phép, người thực hiện và nghiệm thu |
| 3 | Dùng phê duyệt của V1 để xử lý V2 hoặc kiện khác | Quyền được cấp cho một đầu vào bị mở rộng vượt phạm vi khi kiện đã thay đổi | Đối chiếu kiện, phiên bản, hiệu lực và người thực hiện trước bước được phép; khi khác đầu vào phải xin xem lại quyết định |
| 4 | Cứ nghiệm thu đóng lại là bỏ mọi lệnh giữ và chuyển người giữ | Có thể xuất kiện còn vướng địa chỉ; bên nhận chưa tiếp quản nhưng bên giao đã hết trách nhiệm trên màn hình | Bỏ riêng từng lý do giữ bằng đúng thẩm quyền; chỉ chuyển trách nhiệm theo xác nhận bàn giao đúng phạm vi |
| 5 | Lấy bản nhận cuối cùng làm trạng thái mới nhất hoặc tạo V3 khi nhận lặp | Mở V1 gửi muộn kéo kiện đã bàn giao về “đang mở”; chỉ số đóng lại và người giữ bị sai | Dùng mã sự kiện chống tác động lặp, hai mốc thời gian và quan hệ phiên bản; cùng mã khác nội dung phải vào luồng xung đột |
| 6 | Coi ký nhận hoặc niêm phong mới là bằng chứng thu/nộp đủ COD | Giao một phần bị đóng thành giao đủ; thiếu thu lẫn với chưa nộp, sai trách nhiệm tài chính | Ghi kết quả theo kiện/lần giao, tiền phải thu phần nhận, tiền thực thu và chứng từ nộp riêng; không đổi tiền từ sự kiện đóng lại |

## Bài thực hành

Các bài tập dưới là các ca độc lập. Không dùng số lượng, tiền hoặc sự kiện của bài này để cộng vào bài khác. Hãy nêu cả quyết định vận hành và dữ liệu cần giữ, không chỉ tên trạng thái.

### Bài 1. Một mã đúng, một kết luận sai

Kiện `BT-A` có hồ sơ hiện hành ghi niêm phong `N-501`. Nhân viên đọc được đúng số này, nhưng một mặt kiện bị che khuất nên chưa quan sát hết tình trạng. Màn hình chỉ có hai lựa chọn “nguyên vẹn” và “bị mở”; nhân viên chọn “nguyên vẹn”. Không có quyền kiểm tra bên trong tại điểm này.

1. Dữ kiện nào đã được xác minh và dữ kiện nào chưa được xác minh?
2. Đề xuất thay đổi lựa chọn và trường ghi chú để không buộc nhân viên đưa ra kết luận vượt quá quan sát.
3. Việc tiếp tục vận chuyển cần căn cứ quy tắc nào? Có nên tự mở để giải quyết việc thiếu góc quan sát không?

### Bài 2. Đóng lại ngoại tuyến

Kiện `BT-B` hiện ở V2, niêm phong `N-602`, đã được bàn giao cho đội tuyến. Kho nhận muộn sự kiện mở V1 lúc 08:40, trong khi sự kiện đóng V2 lúc 09:00 và bàn giao lúc 09:15 đã được nhận trước. Có hồ sơ phê duyệt đúng V1 và quy trình ngoại tuyến được chấp thuận. Sau đó hệ thống nhận lại cùng mã sự kiện đóng V2 nhưng mã niêm phong bị đổi thành `N-699`.

1. Trạng thái hiện tại và lịch sử nên được thể hiện như thế nào sau sự kiện mở gửi muộn?
2. Bản gửi lại đổi mã có được xem là đính chính không? Cần xử lý gì trước khi áp dụng?
3. Những chỉ số nào sẽ sai nếu mỗi lần nhận dữ liệu đều tạo một phiên bản đóng gói mới?

### Bài 3. Giao một phần, thu tiền chưa đủ

Đơn `BT-C` có ba kiện: X là 300.000 đồng, Y là 500.000 đồng, Z là 200.000 đồng. Chính sách cho nhận theo nguyên kiện; không có phí, giảm giá hay khoản trả trước trong bài. X và Y được nhận, Z bị từ chối và còn do nhân viên giao giữ. Y đã được đóng lại hợp lệ ở kho với niêm phong mới. Nhân viên thực thu 750.000 đồng, sau đó nộp về quỹ 700.000 đồng.

1. Phải thu của phần được nhận là bao nhiêu? Chênh thiếu thu và chênh chưa nộp theo các dữ kiện đã cho là bao nhiêu?
2. Niêm phong mới của Y có làm thay đổi phải thu hay tạo lần giao mới không?
3. Bằng chứng nào cần liên kết cho X/Y, Z, khoản thu và khoản nộp để không nhập nhằng trách nhiệm?

### Bài 4. Thiết kế cổng nghiệm thu và bàn giao

Kiện `BT-D`, V1, mã niêm phong `N-701` đang do kho H giữ. Hồ sơ `HS-D` có phép thay bao bì ngoài và kiểm đếm 4 hộp, đúng V1, người thực hiện và địa điểm. Không được thay nội dung hoặc chia kiện. Kết quả kiểm đếm đủ 4 hộp; sau đóng lại đã ghi đầu ra V2 với `N-702` nhưng chưa nghiệm thu, mã này chưa gán cho kiện nào khác. Có hai lý do giữ độc lập: `H-BAOBI` và `H-DIACHI`. Chính sách giả định yêu cầu ảnh trước/sau phải sẵn có trước nghiệm thu; người duyệt bao bì chỉ được bỏ `H-BAOBI`, điều phối có quyền xử lý `H-DIACHI`. Ảnh sau đóng chưa tải lên. Một yêu cầu bàn giao toàn kiện cho đội tuyến đã được tạo nhưng bên nhận chưa xác nhận.

1. Lập bảng quyết định cho ba mốc liên tiếp: ảnh còn thiếu; ảnh đã đủ và người có quyền đã nghiệm thu/bỏ `H-BAOBI`; sau đó điều phối bỏ `H-DIACHI` nhưng bên nhận chưa chấp nhận. Nêu quyền đi tiếp, người giữ, phiên bản và tình trạng nghiệm thu ở mỗi mốc.
2. Viết 3 tiêu chí Given–When–Then lần lượt cho chặn nghiệm thu khi thiếu ảnh, không bỏ giữ địa chỉ bằng quyền bao bì và chuyển người giữ chỉ sau xác nhận nhận kiện.
3. Liệt kê ít nhất 6 trường/tham chiếu bắt buộc để người khác dựng lại đầu vào V1, đầu ra V2, phạm vi được phép và lần bàn giao. Nêu một điều kiện phải dừng nếu phát hiện thực đếm chỉ có 3 hộp thay vì 4.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

1. Đã xác minh mã quan sát đọc được là `N-501` và khớp mã hiện hành. Chưa xác minh đầy đủ tình trạng các mặt hoặc nội dung bên trong; “khớp mã” không đủ căn cứ cho kết luận “nguyên vẹn”.
2. Tách kết quả đối chiếu mã khỏi mức quan sát tình trạng. Thêm “chưa quan sát đủ/không xác minh được”, trường phạm vi bị che và lý do; không ép chọn “bị mở” khi cũng chưa có căn cứ đó. Cách này giữ đúng độ chắc chắn của bằng chứng.
3. Căn cứ chính sách tiếp nhận, mức rủi ro, thẩm quyền giữ/điều phối và điều kiện quan sát bổ sung được phép. Chưa có quy tắc cụ thể thì chuyển người có quyền quyết định, không tự mở để hoàn thành ô dữ liệu. “Không thấy” không đồng nghĩa “không có”.

### Đáp án Bài 2

1. Hiện hành vẫn V2/`N-602`, đội tuyến giữ theo bàn giao đã được xác nhận. Bổ sung lịch sử mở V1 lúc 08:40 và giờ nhận thực tế của bản gửi muộn, liên kết hồ sơ duyệt; kiểm tra chuỗi căn cứ thay vì hồi quy về “đang mở”.
2. Cùng mã sự kiện nhưng đổi `N-602` thành `N-699` là xung đột nội dung, không phải đính chính được phép. Giữ căn cứ các lần gửi, chỉ định người xác minh; chỉ áp giá trị mới qua đính chính có quyền và bằng chứng nếu thực sự là nhập sai.
3. Số phiên bản, số lần đóng lại, tỷ lệ xử lý và thời gian chờ có thể bị tính sai; mã hiện hành cũng có thể bị thay trái căn cứ. Gửi lại không phải hành động vật lý mới nên không được sinh thêm kiện, phiên bản hoặc tiền.

### Đáp án Bài 3

1. Phải thu phần nhận là `300.000 + 500.000 = 800.000 đồng`; thiếu thu `800.000 − 750.000 = 50.000 đồng`. Chưa nộp trong số đã thu là `750.000 − 700.000 = 50.000 đồng`. Hai chênh có căn cứ và bước xử lý riêng, không gộp thành một nhãn không giải thích. Z có 200.000 đồng chưa thu vì chưa giao, không phải thiếu nộp.
2. Không. Đóng lại hợp lệ của Y xác định phiên bản/mã niêm phong hiện hành để đối chiếu, không thay chính sách giá hoặc tạo một lần giao mới. Lần giao và nghĩa vụ tiền thay đổi bởi sự kiện giao nhận, điều kiện thương mại và quyết định tài chính hợp lệ, không bởi mã vật tư.
3. Cần POD chỉ rõ X/Y và phiên bản hiện hành của Y; bằng chứng từ chối Z và người đang giữ; khoản thực thu 750.000 đồng gắn lần giao; bảng kê và chứng từ quỹ nhận 700.000 đồng; hồ sơ xử lý thiếu thu 50.000 và chưa nộp 50.000 riêng. Như vậy biết tiền nào chưa thu từ người nhận và tiền nào đã thu nhưng chưa có xác nhận nộp.

### Đáp án Bài 4

1. Có thể dùng bảng quyết định sau. Cả ba mốc đều chưa có bàn giao được bên nhận xác nhận nên kho H vẫn chịu trách nhiệm giữ.

   | Mốc | Phiên bản và nghiệm thu | Lý do chặn / quyền đi tiếp |
   |---|---|---|
   | Ảnh sau đóng thiếu | V2 là đầu ra đã ghi nhận nhưng chờ nghiệm thu; V1 vẫn là phiên bản nghiệm thu trước đó, phải giữ liên kết | Chứng cứ chưa đủ, cả hai lý do giữ còn hiệu lực; không cho đi tiếp |
   | Ảnh đủ, V2 nghiệm thu, bỏ giữ bao bì đúng quyền | V2/`N-702` là đầu ra hiện hành đã chấp nhận; không xóa V1 | `H-DIACHI` còn hiệu lực; vẫn không xuất tuyến |
   | Điều phối bỏ giữ địa chỉ đúng quyền, chưa ai nhận bàn giao | V2 đã chấp nhận; lưu hai quyết định bỏ giữ riêng | Không còn lý do giữ chặn đã nêu, có thể tiến hành bàn giao theo quy trình; chưa được ghi “đã bàn giao” hoặc đổi người giữ |

2. Ba tiêu chí minh họa:
   - **Given** V2 thiếu ảnh sau bắt buộc, **When** nhân viên yêu cầu nghiệm thu, **Then** chặn nghiệm thu, hiện rõ bằng chứng còn thiếu và vẫn giữ hồ sơ đầu ra chờ xử lý.
   - **Given** người duyệt chỉ có quyền bao bì và còn `H-DIACHI`, **When** người đó bỏ `H-BAOBI`, **Then** chỉ lý do bao bì kết thúc; địa chỉ vẫn chặn xuất tuyến, không suy quyền cho người đó.
   - **Given** V2 đã nghiệm thu và mọi lý do giữ chặn đã được bỏ, **When** bên nhận xác nhận đúng kiện/phiên bản/mã hiện hành, **Then** ghi thời điểm và phạm vi nhận, chuyển trách nhiệm cho bên nhận; trước xác nhận kho H vẫn giữ.
3. Tối thiểu cần mã kiện, V1/`N-701`, V2/`N-702`, `HS-D` và quyết định phạm vi, người thực hiện, kết quả đếm cùng danh sách kỳ vọng, ảnh trước/sau và tình trạng sẵn có, quyết định nghiệm thu, từng lệnh giữ/bỏ giữ, người giao/nhận cùng thời điểm xác nhận. Nếu chỉ đếm 3/4 hộp, ghi chênh 1 hộp và dừng nghiệm thu theo luồng chuẩn để xin quyết định bổ sung; không sửa danh sách kỳ vọng thành 3 hoặc đóng hồ sơ như đủ hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã niêm phong khớp vẫn chưa chứng minh đủ hàng bên trong?
2. In lại nhãn vận chuyển khác với đóng lại sau kiểm tra được phép ở điểm nào trong lịch sử?
3. Phê duyệt kiểm tra và xác nhận thực hiện trả lời hai câu hỏi nghiệp vụ nào khác nhau?
4. Khi cùng `eventId` được gửi hai lần với nội dung giống hệt, có nên xóa mọi dấu vết lần gửi sau không?
5. Khi đã ký POD nhưng tiền thực thu chưa khớp, có phải hủy trạng thái giao hàng để chờ tiền khớp không?
6. Một lệnh giữ bao bì đã được bỏ nhưng lệnh giữ khác vẫn chặn: kiện có đủ điều kiện đi tiếp không và ai còn chịu trách nhiệm giữ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khớp mã chỉ xác nhận kết quả đối chiếu định danh tại mốc quan sát. Đủ hàng đòi hỏi kiểm đếm trong phạm vi được phép và đối chiếu danh sách kỳ vọng cụ thể; niêm phong không thay thế việc đó.
2. In lại nhãn không tự làm thay đổi bao bì hoặc nội dung nên không sinh lần mở/phiên bản đóng gói. Đóng lại là chuỗi vật lý mới, cần lưu căn cứ, đầu vào, kết quả, đầu ra và quan hệ phiên bản.
3. Phê duyệt trả lời “được làm gì, với kiện/phiên bản nào và theo quyền nào”; xác nhận thực hiện trả lời “đã làm gì, ai làm, khi nào và có kết quả gì”. Có phép chưa chứng minh đã thực hiện.
4. Không tạo thêm tác động nghiệp vụ, nhưng có thể giữ nhật ký tiếp nhận/gửi lại theo chính sách để giải thích kết nối và xử lý. Phân biệt dấu vết truyền nhận với sự kiện vật lý tránh vừa mất khả năng truy vết vừa đếm thừa thao tác.
5. Không tự hủy sự kiện giao có bằng chứng hợp lệ chỉ để làm tiền khớp. Giữ kết quả giao đúng phần nhận và mở ngoại lệ tiền riêng; chỉ đính chính kết quả giao nếu có căn cứ chứng minh kết quả đó sai.
6. Chưa đủ điều kiện nếu lệnh còn lại đang chặn. Người giữ được xác nhận gần nhất vẫn chịu trách nhiệm cho đến bàn giao hợp lệ hoặc quyết định xử lý trách nhiệm có căn cứ; tạo yêu cầu nhận hàng không tự chuyển trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu được đơn, vận đơn, mã kiện và lần giao mà không dùng một mã thay mọi đối tượng.
- [ ] Ghi riêng mã kỳ vọng, mã thực quan sát và mức độ quan sát, kể cả khi không đọc được hoặc chưa kiểm tra nội dung.
- [ ] Kiểm tra phê duyệt đúng kiện, phiên bản, người thực hiện, phạm vi và hiệu lực trước thao tác được phép.
- [ ] Truy được phiên bản đầu ra về đầu vào, mã niêm phong cũ–mới, người thực hiện và hồ sơ cho phép mà không sửa đè lịch sử.
- [ ] Chỉ nghiệm thu khi bằng chứng bắt buộc đã sẵn có, không dựa vào mã tệp chưa tải thành công.
- [ ] Nêu rõ từng lý do giữ và quyền bỏ; thử ca bỏ một lý do nhưng lý do khác vẫn còn chặn.
- [ ] Chỉ chuyển trách nhiệm giữ cho phần thực tế được bên nhận xác nhận, kể cả khi bảng kê bị từ chối một phần.
- [ ] Kiểm thử gửi lặp cùng nội dung không tăng số lần mở/phiên bản; cùng mã khác nội dung vào luồng xung đột.
- [ ] Kiểm thử sự kiện mở V1 đến sau bàn giao V2 không hồi quy hiện hành, vẫn lưu hai mốc thời gian và ngoại lệ nếu mâu thuẫn.
- [ ] Tách kết quả giao theo kiện/POD, phải thu phần nhận, thực thu và đã nộp COD; không sinh tiền từ việc đóng lại.
- [ ] Kiểm thử đính chính mã có quyền, có căn cứ, giữ bản gốc và không tạo một lần mở vật lý giả.
- [ ] Xác định người xử lý tiếp và điều kiện đóng cho ca thiếu hàng, thiếu chứng cứ hoặc xung đột người giữ, không cho kết thúc chỉ bằng nhãn “đã xử lý”.

## Ghi nhớ

Một thiết kế tốt không chỉ trả lời “kiện đang dùng niêm phong nào”. Nó còn trả lời được **phiên bản đó hình thành từ đâu, ai được phép thay đổi, đã quan sát/kiểm tra đến mức nào, ai đang giữ và điều kiện nào cho phép đi tiếp**. Giữ được chuỗi câu trả lời này giúp kho, trung chuyển, giao nhận và đối soát làm việc trên cùng một lịch sử, ngay cả khi có đóng lại, giao một phần, quét trùng, gửi muộn hoặc lệch tiền.

## Tài liệu tham khảo

Các nguồn GS1 dưới đây dùng cho định danh và mô hình lưu dấu vết. Chúng không tự cấp quyền mở kiện, không quy định mức COD của tình huống và không thay thế quy trình kiểm tra được chủ hàng/doanh nghiệp cho phép.

- [GS1 Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): tham khảo phân biệt nhận diện đơn vị logistics và dữ liệu trên nhãn; cần đối chiếu quy tắc áp dụng cụ thể với đối tác.
- [GS1: What is a logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): cơ sở về đơn vị logistics và SSCC, không phải quy định cho các mã nội bộ minh họa.
- [GS1 EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/): tham khảo cách tổ chức thông tin sự kiện theo đối tượng, thời gian, địa điểm và bối cảnh nghiệp vụ.
- [GS1 EPCIS ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham khảo ý nghĩa trường sự kiện, trong đó có `recordTime`; không dùng làm căn cứ nói rằng mẫu JSON trong bài tuân thủ EPCIS.
