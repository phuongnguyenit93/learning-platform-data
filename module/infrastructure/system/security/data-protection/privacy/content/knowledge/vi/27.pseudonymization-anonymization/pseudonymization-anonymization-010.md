# Xác minh dữ liệu đã thực sự giảm rủi ro

Trong chương **Pseudonymization và anonymization**, việc thay tên bằng mã, xóa cột email hoặc làm tròn tuổi mới chỉ là **thực hiện biện pháp bảo vệ**. Để biết biện pháp đó có hiệu quả hay không, tổ chức phải kiểm chứng: một người còn có thể bị nhận ra, liên kết với dữ liệu khác, hoặc bị suy đoán thông tin nhạy cảm ở mức nào? Ai có thể thực hiện điều đó, trong điều kiện truy cập nào, và hậu quả có thể xảy ra là gì?

Đây là bước thiết yếu của **Privacy by Design** trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích sử dụng, chỉ thu thập và giữ những gì cần thiết, giới hạn người nhận, kiểm tra trước khi chia sẻ, duy trì khả năng xóa theo quy định áp dụng và thông báo minh bạch với chủ thể dữ liệu.

## 1. Kết quả cần đạt và tiêu chí «giảm rủi ro»

Sau bài học, người học có thể:

- Phân biệt **đã áp dụng kỹ thuật** với **đã chứng minh được mức giảm rủi ro**.
- Lập mô hình đối thủ, xác định dữ liệu bổ trợ có thể dùng để tái nhận dạng và chọn phép thử phù hợp.
- Tính, giải thích và chỉ ra giới hạn của các chỉ số như tỷ lệ bản ghi duy nhất, kích thước nhóm tương đương, độ chính xác liên kết và mức suy luận thuộc tính nhạy cảm.
- Lập hồ sơ bằng chứng, ra quyết định chia sẻ hoặc phát hành và thiết lập thời điểm đánh giá lại.

Một đánh giá có giá trị phải trả lời đồng thời bốn câu hỏi:

1. **Trước biến đổi:** Dữ liệu gốc khiến chủ thể chịu những nguy cơ nào?
2. **Sau biến đổi:** Nguy cơ nào còn tồn tại, khi xét đối thủ và môi trường sử dụng thực tế?
3. **So sánh:** Bằng chứng nào cho thấy nguy cơ đã giảm với cùng giả định, cùng cách đo?
4. **Chấp nhận:** Rủi ro còn lại có phù hợp với mục đích, phạm vi truy cập và mức độ tác động có thể xảy ra không?

Không có một tỷ lệ giảm hoặc một ngưỡng kỹ thuật duy nhất đủ để khẳng định mọi bộ dữ liệu đều đã «ẩn danh an toàn».

### 1.1. Phân biệt hai đích bảo vệ

| Tiêu chí | Pseudonymization (giả danh hóa) | Anonymization (ẩn danh hóa) |
|---|---|---|
| Cách xử lý | Thay định danh trực tiếp bằng mã/định danh thay thế; thông tin bổ sung để gắn lại danh tính được quản lý tách biệt. | Biến đổi dữ liệu và bối cảnh xử lý để việc nhận dạng cá nhân không còn hợp lý khả thi theo tiêu chí, pháp luật và hoàn cảnh áp dụng. |
| Có thể khôi phục danh tính? | Có thể, nếu sở hữu bảng ánh xạ, khóa hoặc dữ liệu bổ trợ đủ mạnh. | Không nên có đường nhận dạng khả thi theo mô hình rủi ro đã đánh giá; vẫn phải cân nhắc thay đổi của môi trường và dữ liệu bổ trợ. |
| Rủi ro trọng tâm | Lộ khóa/ánh xạ, suy đoán mã, liên kết chéo hệ thống, lạm dụng quyền truy cập. | Nhận dạng bằng tổ hợp thuộc tính, nối nguồn bên ngoài, suy luận thông tin nhạy cảm, tấn công trên dữ liệu tổng hợp. |
| Kết luận có thể đưa ra | «Đã giả danh hóa và áp dụng các kiểm soát bổ sung; rủi ro còn lại là…». | «Theo phạm vi và mô hình đối thủ được kiểm thử, rủi ro nhận dạng còn lại được đánh giá là…». |

**Lưu ý pháp lý:** Dữ liệu giả danh vẫn có thể là dữ liệu cá nhân. Việc gọi một tập dữ liệu là «ẩn danh» không tự động làm mất các trách nhiệm bảo vệ dữ liệu. Phải đánh giá khả năng nhận dạng bằng các phương tiện hợp lý có thể được sử dụng trong bối cảnh thực tế và theo quy định áp dụng.

## 2. Xây dựng mô hình rủi ro trước khi đo

Rủi ro không phải thuộc tính bất biến của một file CSV. Cùng một file có thể có nguy cơ khác nhau khi dùng trong hệ thống nội bộ được phân quyền, chia sẻ với nhà cung cấp hay đăng công khai.

### 2.1. Phải mô tả rõ bốn yếu tố

| Yếu tố | Câu hỏi kiểm chứng | Ví dụ |
|---|---|---|
| **Chủ thể và tác hại** | Ai có thể bị ảnh hưởng? Có thể bị lộ danh tính, bệnh trạng, hành vi, vị trí, quan hệ hay tư cách thành viên nhóm nào? | Khách hàng bị lộ giao dịch; nhân viên bị suy ra tình trạng sức khỏe. |
| **Đối thủ** | Người nhận dữ liệu, người có quyền nội bộ, bên ngoài hay người có thể kết hợp nhiều vai trò? | Đối tác có danh sách khách hàng; nhân viên có quyền đọc log. |
| **Năng lực và dữ liệu bổ trợ** | Đối thủ có thể tra cứu dữ liệu công khai, mua dữ liệu, quan sát nhiều bản phát hành, thu thập thông tin nền hoặc sở hữu khóa ánh xạ không? | Danh bạ, mạng xã hội, hồ sơ công khai, lịch sử đơn hàng. |
| **Bối cảnh tiếp xúc** | Dữ liệu được truy cập đến cấp dòng, qua API, bảng điều khiển tổng hợp, môi trường cách ly hay file tải về? Dữ liệu tồn tại bao lâu? | Dữ liệu công khai có thể được sao chép không giới hạn; dữ liệu nội bộ có nhật ký và thời hạn lưu. |

Nên có ít nhất hai kịch bản: **khả năng sử dụng dữ liệu dự kiến** và **khả năng sử dụng sai hợp lý có thể xảy ra**. Với chia sẻ công khai, không được giả định mọi người nhận đều tuân thủ quy chế nội bộ.

### 2.2. Nhận diện đúng bề mặt có thể lộ

- **Định danh trực tiếp:** họ tên, số điện thoại, email, tài khoản, số giấy tờ, địa chỉ chính xác.
- **Định danh gián tiếp/quasi-identifiers:** tuổi, giới tính, khu vực, nghề nghiệp, mốc thời gian, chuỗi hành trình, đặc trưng thiết bị. Từng trường có thể phổ biến nhưng **tổ hợp** của chúng có thể hiếm.
- **Thuộc tính nhạy cảm:** bệnh trạng, thu nhập, kỷ luật lao động, lịch sử giao dịch, hành vi cá nhân.
- **Dữ liệu phụ trợ bị bỏ quên:** tên file, cột ẩn, ID trong URL, metadata ảnh, timestamp mili giây, log truy cập, bản sao dự phòng, số liệu làm mới theo kỳ.
- **Đường nối dữ liệu:** mã giả danh ổn định, khóa/bảng ánh xạ, ID thiết bị, dấu vân tay thiết bị, hash của định danh có không gian đoán nhỏ.

**Nguyên tắc:** danh mục trường sau biến đổi chỉ là điểm bắt đầu. Phải xem cả những gì người nhận có thể *biết thêm* từ nguồn khác.

## 3. Những kiểu thất bại cần kiểm thử

| Kiểu rủi ro | Phép thử tiêu biểu | Bằng chứng cần xem |
|---|---|---|
| **Singling out — khoanh vùng một người** | Tìm các hàng hoặc tổ hợp quasi-identifiers xuất hiện đúng một lần; kiểm tra các nhóm rất nhỏ. | Số/tỷ lệ bản ghi duy nhất, kích thước nhóm nhỏ nhất, phân bố theo nhóm. |
| **Linkability — liên kết hồ sơ** | Thử nối bộ dữ liệu đã biến đổi với một nguồn bổ trợ được phép dùng trong môi trường thử nghiệm. | Số liên kết đề xuất, tỷ lệ liên kết đúng, lỗi liên kết nhầm; cách đo và nguồn bổ trợ. |
| **Inference — suy luận thuộc tính** | Ước lượng thuộc tính nhạy cảm từ quasi-identifiers rồi so với đoán theo phân bố chung. | Mức tăng độ chính xác suy luận, nhóm dễ bị suy đoán, thiệt hại có thể gây ra. |
| **Membership inference — suy ra có mặt trong tập** | Kiểm tra xem truy vấn, bản thống kê hay đầu ra mô hình có tiết lộ việc một người thuộc tập dữ liệu không. | Chênh lệch khả năng phân biệt thành viên/không thành viên trong thử nghiệm; điều kiện truy cập. |
| **Khôi phục định danh giả** | Đánh giá quyền với bảng ánh xạ và khóa; kiểm tra ID dễ đoán, mã giống nhau giữa các lần xuất. | Danh sách người có quyền, nhật ký truy cập, phạm vi xoay khóa, khả năng nối bản phát hành. |
| **Lộ qua truy vấn tổng hợp** | Thử kết hợp nhiều bộ lọc hoặc trừ hai thống kê khác nhau để cô lập một người. | Tập truy vấn gây lộ, ngưỡng ô nhỏ, giới hạn truy vấn và kiểm soát ngân sách riêng tư. |

Phép thử tái nhận dạng nên tiến hành trong môi trường được phê duyệt với dữ liệu tổng hợp hoặc bộ dữ liệu kiểm thử được phép, có kiểm soát truy cập và ghi nhận kết quả. Kết quả kiểm thử cần đo cả **liên kết đúng** và **liên kết sai**: tỷ lệ gán nhầm cao có thể gây hại cho người bị nhầm lẫn, dù không tái nhận dạng chính xác chủ thể.

## 4. Quy trình kiểm chứng từ dữ liệu gốc đến quyết định phát hành

```mermaid
flowchart TD
    A["Xác định mục đích, người nhận, bối cảnh"] --> B["Kiểm kê định danh và nguồn nối"]
    B --> C["Đo rủi ro trước biến đổi"]
    C --> D["Áp dụng giả danh / tổng quát hóa / ẩn danh hóa"]
    D --> E["Đo lại và thử tấn công có kiểm soát"]
    E --> F{"Rủi ro còn lại có chấp nhận được?"}
    F -- "Chưa" --> G["Điều chỉnh dữ liệu hoặc giới hạn truy cập"]
    G --> E
    F -- "Có" --> H["Đối chiếu mục đích, tính hữu dụng và yêu cầu pháp lý"]
    H --> I["Phê duyệt có bằng chứng và điều kiện sử dụng"]
    I --> J["Theo dõi, đánh giá lại khi bối cảnh thay đổi"]
```

### Bước 1 — Chốt phạm vi và đường cơ sở

Ghi phiên bản dữ liệu, ngày trích xuất, quy mô, mục đích, đối tượng nhận và chính sách lưu giữ. Chọn một bộ **quasi-identifiers thực tế** dựa trên những gì đối thủ có thể biết, thay vì chỉ chọn các cột tiện đo.

Đo các nguy cơ trước khi xử lý: số bản ghi có thể xác định riêng, số tổ hợp hiếm, khả năng nối với nguồn ngoài, mức dễ đoán thuộc tính nhạy cảm và khả năng có đường khôi phục danh tính. Lưu kết quả làm đường cơ sở để so sánh.

### Bước 2 — Kiểm chứng sau biến đổi

Chạy lại **cùng mô hình đối thủ, cùng tập phép thử và cách tính** trên phiên bản đã biến đổi. Báo cáo ít nhất kết quả tổng thể và theo các phân nhóm dễ tổn thương, ví dụ nhóm ít người, vùng địa lý nhỏ hoặc hành vi hiếm. Một giá trị trung bình «đẹp» có thể che khuất nhóm có nguy cơ rất cao.

Đối với dữ liệu giả danh, bổ sung kiểm tra độc lập về quản lý bảng ánh xạ, khóa, phân quyền và khả năng liên kết giữa những tập xuất khác nhau. Đối với dữ liệu dự kiến ẩn danh, phải kiểm tra cả những khả năng nối không cần bảng ánh xạ.

### Bước 3 — Mô phỏng cách rủi ro xuất hiện trong thực tế

Thử các tình huống có dữ liệu bổ trợ đã biết, thay đổi thứ tự hoặc phạm vi dữ liệu, ghép nhiều kỳ phát hành và truy vấn tập con. Hỏi: «Nếu người nhận biết tuổi, địa bàn và một ngày giao dịch, còn bao nhiêu người phù hợp?»; «Nếu thêm một bảng khác, kết quả thay đổi ra sao?».

Trong thử nghiệm liên kết, ghi rõ:

- **Precision (độ chính xác liên kết):** số liên kết đúng chia cho tổng số liên kết được dự đoán.
- **Recall (độ bao phủ liên kết):** số liên kết đúng chia cho số cặp đúng có thể nhận biết trong bộ kiểm thử có nhãn.
- **Mức nền:** kết quả nếu không có tập đã biến đổi hoặc nếu chỉ đoán theo phân bố chung.
- **Giới hạn thử nghiệm:** bộ dữ liệu bổ trợ nào chưa tiếp cận được, giả định nào có thể thay đổi.

Không diễn giải «không tìm thấy liên kết trong phép thử này» thành «không thể tái nhận dạng trong mọi hoàn cảnh».

### Bước 4 — Đánh giá hậu quả và tính hữu dụng

Rủi ro liên quan cả **khả năng xảy ra** lẫn **mức độ tác hại**. Một bản ghi đơn lẻ tiết lộ bệnh trạng có thể nghiêm trọng hơn nhiều bản ghi chỉ tiết lộ nhóm tuổi. Đồng thời, biến đổi quá mạnh có thể làm báo cáo sai lệch, đặc biệt với nhóm thiểu số.

Định lượng mức mất giá trị cho đúng mục đích đã khai báo: độ lệch các chỉ số thống kê, mất mẫu đại diện, tỷ lệ hàng bị loại, chất lượng mô hình, sai lệch theo nhóm. Dữ liệu được bảo vệ tốt nhưng không còn phục vụ mục đích hợp pháp thì cần thiết kế lại, thay vì phát hành bằng mọi giá.

### Bước 5 — Ra quyết định dựa trên bằng chứng

Kết luận nên thuộc một trong ba loại:

| Quyết định | Điều kiện |
|---|---|
| **Chấp nhận trong phạm vi xác định** | Các phép thử phù hợp đã thực hiện, rủi ro còn lại nằm trong tiêu chí được phê duyệt, tính hữu dụng đủ và các kiểm soát vận hành đã sẵn sàng. |
| **Chấp nhận có điều kiện** | Chỉ dùng khi có thêm giới hạn đối tượng nhận, truy cập qua truy vấn, giám sát, giới hạn thời gian, hạn chế nối dữ liệu hoặc thỏa thuận xử lý. |
| **Chưa chấp nhận** | Có đường tái nhận dạng hợp lý, nguy cơ suy luận nghiêm trọng, thiếu bằng chứng, hoặc chưa có cơ chế kiểm soát cần thiết. Phải điều chỉnh và kiểm thử lại. |

Ngưỡng chấp nhận phải do tổ chức định nghĩa theo mức độ nhạy cảm, mục đích, người nhận và yêu cầu pháp lý; không được tự suy ra một ngưỡng chung chỉ từ k-anonymity hay một phép thử đơn lẻ.

## 5. Các chỉ số hữu ích và giới hạn của chúng

| Chỉ số | Cách đọc | Không thể tự kết luận |
|---|---|---|
| **Tỷ lệ bản ghi duy nhất** | Số dòng có tổ hợp quasi-identifiers chỉ xuất hiện một lần chia tổng số dòng. | Tỷ lệ thấp không loại trừ liên kết từ nguồn ngoài hoặc thông tin phụ trợ khác. |
| **k-anonymity** | Với tập quasi-identifiers đã chọn, mỗi tổ hợp được chia sẻ bởi ít nhất **k** bản ghi; k của toàn tập là kích thước nhóm nhỏ nhất. | Không tự chống suy luận thuộc tính nhạy cảm, nối dữ liệu ngoài hoặc phát hành nhiều lần. |
| **l-diversity** | Xem mức đa dạng của thuộc tính nhạy cảm trong mỗi nhóm tương đương, theo định nghĩa l-diversity được chọn. | Chỉ đếm số giá trị khác nhau không xử lý hết phân bố lệch hoặc các giá trị có ý nghĩa tương tự. |
| **t-closeness** | So sánh phân bố thuộc tính nhạy cảm trong từng nhóm với phân bố toàn tập bằng một thước đo khoảng cách đã chọn. | Không phải bảo đảm tuyệt đối nếu mô hình đối thủ, mẫu hoặc biến nền không đầy đủ. |
| **Precision/recall của thử liên kết** | Đo mức độ đối thủ nhận dạng đúng trên mẫu kiểm thử có nhãn. | Phụ thuộc dữ liệu bổ trợ, lựa chọn tập mẫu và chiến lược tấn công. |
| **Mức tăng khả năng suy luận** | So sánh khả năng đoán thuộc tính nhạy cảm trước/sau khi biết đầu ra đã chia sẻ. | Tỷ lệ trung bình có thể che giấu một nhóm có nguy cơ cao. |
| **Chỉ số riêng tư vi sai** | Với cơ chế thỏa differential privacy, tham số epsilon, delta, độ nhạy, giới hạn đóng góp và ngân sách tích lũy mô tả bảo đảm của *cơ chế*. | Ghi epsilon mà không chứng minh cơ chế, đơn vị bảo vệ và thành phần ngân sách thì chưa đủ; cũng không bảo vệ việc rò dữ liệu ngoài cơ chế. |

Một phép đo có thể **định lượng** và vẫn có khoảng mù. Chẳng hạn, đánh giá bộ dữ liệu chỉ với tuổi và quận sẽ không thấy nguy cơ khi người nhận còn có giờ check-in hoặc lịch sử di chuyển.

## 6. Ví dụ xuyên suốt: «k = 4» vẫn có thể lộ thông tin

Xét tám bản ghi hoàn toàn **giả lập**, dùng để minh họa. Bên nhận dữ liệu biết tuổi gần đúng và địa bàn cư trú của một số người. Nhãn tình trạng sức khỏe là thông tin cần bảo vệ.

| Bản ghi | Tuổi | Quận (giả lập) | Tình trạng |
|---|---:|---|---|
| P01 | 22 | A | Cảm cúm |
| P02 | 24 | A | Cảm cúm |
| P03 | 26 | B | Cảm cúm |
| P04 | 27 | B | Tiểu đường |
| P05 | 35 | C | Cảm cúm |
| P06 | 38 | C | Tiểu đường |
| P07 | 39 | D | Tiểu đường |
| P08 | 41 | D | Tiểu đường |

Nếu quasi-identifiers là **tuổi chính xác + quận**, cả tám tổ hợp đều xuất hiện đúng một lần: tỷ lệ bản ghi duy nhất bằng **8/8 = 100%**. Xóa cột P01–P08 chưa giải quyết nguy cơ khoanh vùng.

Giả sử bên cung cấp tổng quát hóa thành hai nhóm, nhưng **vẫn công bố dữ liệu ở cấp bản ghi**:

| Nhóm tuổi | Vùng gộp | Số bản ghi | Cảm cúm | Tiểu đường |
|---|---|---:|---:|---:|
| 20–29 | Bắc (A, B) | 4 | 3 | 1 |
| 30–49 | Nam (C, D) | 4 | 1 | 3 |

Khi chỉ xét hai quasi-identifiers mới là nhóm tuổi và vùng gộp, mỗi bản ghi thuộc một nhóm có **4 người**, nên tập minh họa đạt **k = 4** theo tập thuộc tính đã chọn. Tuy nhiên:

- Nếu đối thủ biết người mục tiêu ở nhóm 20–29/Bắc, trong nhóm đó **75%** bản ghi mang nhãn «Cảm cúm».
- Nếu biết người ở nhóm 30–49/Nam, có **75%** bản ghi mang nhãn «Tiểu đường».
- Trong toàn bộ dữ liệu, mỗi nhãn có 4/8 bản ghi, tức **50%**. Như vậy kiến thức về nhóm làm xác suất của nhãn chiếm ưu thế tăng từ **50% lên 75%** trong ví dụ này.

Đây là **rủi ro suy luận thuộc tính**, dù không có dòng nào là duy nhất theo hai quasi-identifiers đã tổng quát hóa. Khi có thêm nguồn liên kết, giả định về k cũng có thể không còn phản ánh đúng bối cảnh.

**Phân biệt đầu ra:** bảng tổng hợp hai dòng ở trên tự nó không phải bảng cấp bản ghi; ví dụ dùng các con số để cho thấy phân bố trong nhóm. Nếu chỉ phát hành bảng tổng hợp, vẫn cần kiểm tra kích thước ô nhỏ, kết hợp nhiều bảng, chênh lệch giữa các lần cập nhật và những thuộc tính bổ sung được công bố.

### 6.1. Mã minh họa kiểm tra nhóm tương đương

Đoạn Python dưới đây chạy trên chính tám bản ghi **giả lập** đã tổng quát hóa; không kết nối hay xử lý dữ liệu cá nhân thực.

```python
from collections import Counter, defaultdict

rows = [
    ("20-29", "Bac", "Cam cum"),
    ("20-29", "Bac", "Cam cum"),
    ("20-29", "Bac", "Cam cum"),
    ("20-29", "Bac", "Tieu duong"),
    ("30-49", "Nam", "Cam cum"),
    ("30-49", "Nam", "Tieu duong"),
    ("30-49", "Nam", "Tieu duong"),
    ("30-49", "Nam", "Tieu duong"),
]

groups = defaultdict(list)
for age_band, region, sensitive_value in rows:
    groups[(age_band, region)].append(sensitive_value)

for group, values in sorted(groups.items()):
    frequencies = Counter(values)
    print(
        group,
        "k =", len(values),
        "distinct sensitive values =", len(frequencies),
        "largest sensitive share =", max(frequencies.values()) / len(values),
    )

print("minimum k =", min(len(values) for values in groups.values()))
```

Kết quả mong đợi: mỗi nhóm có **k = 4**, có **2 nhãn nhạy cảm khác nhau**, và tỷ lệ nhãn chiếm ưu thế là **0,75**; k nhỏ nhất của tập là **4**. Số nhãn khác nhau chỉ là kiểm tra đơn giản về độ đa dạng, **không đủ để tuyên bố đáp ứng mọi định nghĩa l-diversity** hoặc khẳng định đã ẩn danh.

Để đánh giá thật, thay đổi giả định về dữ liệu phụ trợ, lấy mẫu theo các nhóm hiếm, kiểm tra liên kết chéo kỳ và ghi nhận cả thông tin mà phép đo không bao quát.

## 7. Xác minh riêng đối với giả danh hóa

Giả danh hóa giảm việc lộ định danh trực tiếp, nhưng chưa hẳn loại bỏ khả năng nhận dạng. Một bảng dữ liệu mang `customer_token` có thể vẫn bộc lộ hành trình, tần suất mua hàng hoặc hồ sơ bệnh lý của cùng một người.

Cần kiểm tra tối thiểu:

1. **Tách thông tin bổ sung:** bảng ánh xạ hoặc bí mật tạo token có thực sự tách khỏi tập phân tích, được giới hạn quyền và giám sát truy cập hay không?
2. **Cơ chế tạo mã:** mã có dễ đoán, có thể liệt kê hoặc bị dò từ không gian đầu vào nhỏ hay không? Hash trực tiếp email hoặc số điện thoại thường không đủ chống dò đoán.
3. **Khả năng nối giữa các nguồn:** token có giữ nguyên qua nhiều khách hàng, nhiều đợt xuất, nhiều tổ chức hay không? Mã ổn định hỗ trợ phân tích dọc thời gian nhưng làm tăng khả năng liên kết.
4. **Quyền tái nhận dạng:** ai có thể khôi phục danh tính, trong mục đích nào, theo phê duyệt nào, có log và rà soát bất thường hay không?
5. **Rò rỉ qua vận hành:** log, hệ thống giám sát, bản sao dự phòng, đường truyền và báo cáo có vô tình lưu token kèm danh tính hay không?
6. **Thời hạn và xóa dữ liệu:** chính sách hủy bảng ánh xạ, sao lưu, vòng đời token và yêu cầu thực hiện quyền của chủ thể được xử lý thế nào?

Một thiết kế có thể dùng **HMAC có khóa bí mật được quản lý riêng** để tạo token ổn định cho mục đích hợp lệ; nhưng token vẫn có thể nối các bản ghi, và người có khóa vẫn có thể tính lại mã. Đây là một biện pháp giả danh hóa cần kiểm soát bổ sung, không phải bằng chứng dữ liệu đã ẩn danh. Việc băm không khóa, mã hóa thuận nghịch hoặc xóa tên đều không tự động tạo ra tính ẩn danh.

## 8. Kiểm thử dữ liệu tổng hợp, thống kê và đầu ra mô hình

Dữ liệu không có từng dòng cá nhân vẫn có thể làm lộ thông tin.

**Ví dụ truy vấn chênh lệch:** một báo cáo cho tổng số bệnh nhân trong một phường; báo cáo tiếp theo lọc «không bao gồm người thuộc nhóm nghề X». Nếu chỉ một người thuộc nhóm nghề X, phép trừ hai kết quả có thể tiết lộ giá trị về người đó. Việc kiểm tra một truy vấn riêng lẻ là chưa đủ: phải kiểm tra **tổ hợp truy vấn** và lịch sử các lần công bố.

Biện pháp có thể lựa chọn tùy trường hợp gồm ngưỡng tối thiểu cho ô thống kê, làm tròn/suy giảm độ chi tiết, giới hạn phân tổ, kiểm soát truy vấn, trì hoãn cập nhật, hoặc cơ chế **differential privacy** khi phù hợp. Cần kiểm tra mức hữu dụng và nguy cơ lộ từ các bản xuất lặp lại. Việc dùng differential privacy đòi hỏi chỉ rõ đơn vị bảo vệ (bản ghi hay cá nhân), giới hạn đóng góp, tham số, cơ chế nhiễu và ngân sách riêng tư tích lũy; chỉ thêm nhiễu tùy ý chưa phải là bảo đảm đó.

Với mô hình học máy, cân nhắc thêm nguy cơ suy ra thành viên tập huấn luyện và khả năng nhớ lại các mẫu hiếm. Đầu ra mô hình cũng là một **kênh công bố** phải được đánh giá độc lập với file đầu vào.

## 9. Hồ sơ bằng chứng và điều kiện phê duyệt

Một hồ sơ xác minh có thể dùng cấu trúc sau:

| Mục ghi nhận | Nội dung tối thiểu |
|---|---|
| **Mục đích và dữ liệu** | Bài toán xử lý, cơ sở cho phép, phạm vi dữ liệu tối thiểu, phiên bản, người sở hữu, thời hạn lưu. |
| **Phạm vi công bố** | Ai nhận, mức độ chi tiết, nơi lưu, khả năng tải/xuất, quyền truy cập, giới hạn sử dụng. |
| **Mô hình đối thủ** | Năng lực, nguồn bổ trợ giả định, các kiểu tấn công đã xét, các giả định chưa kiểm tra. |
| **Biện pháp biến đổi** | Trường bỏ đi, trường tổng quát hóa, thuật toán tạo mã, khóa/ánh xạ, kiểm soát kỹ thuật và vận hành. |
| **Kết quả trước/sau** | Chỉ số, tập mẫu, cách tính, phân nhóm rủi ro cao, kết quả mô phỏng liên kết/suy luận, sai số và hạn chế. |
| **Rủi ro còn lại** | Nguy cơ, khả năng, mức độ ảnh hưởng, chủ thể có thể bị tác động và biện pháp bù đắp. |
| **Tính hữu dụng** | Mức độ đáp ứng mục đích, độ lệch các kết quả quan trọng và tác động tới nhóm ít dữ liệu. |
| **Quyết định** | Người phê duyệt, ngày, trạng thái, phạm vi được phép chia sẻ và điều kiện phải tuân thủ. |
| **Đánh giá lại** | Mốc thời gian, sự kiện kích hoạt, người phụ trách, đường xử lý khi phát hiện nguy cơ mới. |

Những sự kiện nên kích hoạt đánh giá lại: thêm nguồn dữ liệu, đổi người nhận hoặc mục đích, mở rộng quyền tải, xuất thêm kỳ, phát hiện nguồn bổ trợ mới, mất khóa/ánh xạ, tăng khả năng liên kết do công nghệ hoặc thay đổi quy định áp dụng.

**Tiêu chí dừng phát hành:** xuất hiện đường nhận dạng hợp lý chưa kiểm soát, thiếu quyền chia sẻ, phép thử có nguy cơ gây hại cao, thiếu bằng chứng quan trọng hoặc điều kiện bảo vệ chưa được triển khai. Với dữ liệu còn là dữ liệu cá nhân, tiếp tục áp dụng những nghĩa vụ liên quan đến minh bạch, quyền chủ thể, quản lý chia sẻ, lưu giữ và xóa theo bối cảnh pháp lý của tổ chức.

## 10. Các kết luận sai thường gặp

| Kết luận vội | Vấn đề | Cách sửa |
|---|---|---|
| «Đã xóa tên nên không thể biết là ai.» | Tuổi + khu vực + thời điểm có thể khoanh vùng một người. | Kiểm tra quasi-identifiers và dữ liệu bổ trợ. |
| «Đã hash ID, dữ liệu đã ẩn danh.» | Hash có thể bị dò đoán; ID ổn định vẫn nối được hành vi. | Kiểm tra không gian đầu vào, bảo vệ khóa và khả năng liên kết. |
| «Đạt k = 4 là an toàn.» | Nhóm vẫn có thể tiết lộ thuộc tính nhạy cảm; k phụ thuộc thuộc tính chọn. | Đo suy luận thuộc tính, xem phân bố, thử nguồn bổ trợ. |
| «Không tái nhận dạng được ở lần thử này.» | Tập thử, công cụ và nguồn bổ trợ có thể chưa đủ. | Ghi giới hạn và kiểm thử lại khi dữ liệu/bối cảnh đổi. |
| «Chỉ xuất số liệu tổng hợp nên không có rủi ro.» | Các ô nhỏ và truy vấn chênh lệch có thể lộ thông tin. | Kiểm thử tổ hợp truy vấn và nhiều lần công bố. |
| «Rủi ro trung bình đã giảm nên mọi người đều an toàn.» | Nhóm hiếm có thể chịu rủi ro cao hơn phần còn lại. | Báo cáo riêng các nhóm nhỏ, đánh giá mức độ hậu quả. |
| «Đã biến đổi thì có thể dùng cho mục đích khác.» | Mục đích, quyền sử dụng và nghĩa vụ pháp lý có thể vẫn giới hạn việc xử lý. | Kiểm tra lại mục đích, tối thiểu hóa và điều kiện chia sẻ. |

## 11. Tình huống tự kiểm tra

**Tình huống A.** Một đối tác nhận bảng gồm mã khách hàng ngẫu nhiên, thời gian mua chính xác đến giây và mã cửa hàng. Không có họ tên. Đối tác còn có log thanh toán ghi thời gian và cửa hàng. Có thể gọi bảng là ẩn danh không?

*Gợi ý đáp án:* Chưa có cơ sở. Thời gian và cửa hàng có thể là khóa nối với log thanh toán. Hãy thử liên kết trong môi trường được phép, đo precision/recall, đánh giá nhóm hiếm, rồi cân nhắc gộp thời gian, hạn chế trường hoặc thay cơ chế chia sẻ.

**Tình huống B.** Nhóm phân tích tổng quát hóa tuổi và quận, đo được k = 5. Mỗi nhóm tương đương đều có cùng một trạng thái bệnh. Dữ liệu đã đủ an toàn chưa?

*Gợi ý đáp án:* Chưa. Biết một người thuộc nhóm có thể khiến trạng thái bệnh bị suy ra với độ tin cậy rất cao. Cần kiểm tra thuộc tính nhạy cảm trong từng nhóm, thay đổi mức phân tổ hoặc phát hành kết quả ít chi tiết hơn.

**Tình huống C.** Một bảng thống kê từng được phê duyệt để dùng nội bộ. Nay nhóm muốn công bố cùng bảng lên trang web và cập nhật hằng tuần. Có thể dùng kết quả đánh giá cũ không?

*Gợi ý đáp án:* Không đủ. Đối thủ, phạm vi người nhận và khả năng ghép nhiều phiên bản đã thay đổi. Phải cập nhật mô hình rủi ro, kiểm tra sai khác giữa các kỳ, đánh giá lại điều kiện công bố và lưu bằng chứng phê duyệt mới.

## 12. Ghi nhớ khi áp dụng

**«Dữ liệu đã giảm rủi ro» là một kết luận có điều kiện và có bằng chứng.** Cần nêu rõ giảm so với đường cơ sở nào, cho đối thủ nào, theo phép thử nào, mức độ thiệt hại còn lại ra sao và phạm vi sử dụng nào được chấp thuận. Giả danh hóa, ẩn danh hóa, phân quyền, thời hạn lưu và minh bạch đều là các phần phối hợp của quản trị quyền riêng tư trong suốt vòng đời dữ liệu.

### Tài liệu định hướng đọc thêm

- **NIST SP 800-188 — De-Identifying Government Datasets:** quy trình nhận diện và quản lý rủi ro khi khử định danh.
- **ISO/IEC 20889 — Privacy enhancing data de-identification terminology and classification of techniques:** thuật ngữ và phân loại các kỹ thuật khử định danh.
- **GDPR, Điều 4(5), Điều 25 và Recital 26:** các khái niệm về giả danh hóa, bảo vệ dữ liệu theo thiết kế và xem xét khả năng nhận dạng trong bối cảnh; áp dụng pháp lý tùy phạm vi điều chỉnh.

Các tài liệu này là nguồn tham chiếu về phương pháp. Quyết định triển khai vẫn phải dựa trên rủi ro thực tế, yêu cầu pháp luật áp dụng và các quy trình quản trị dữ liệu của tổ chức.
