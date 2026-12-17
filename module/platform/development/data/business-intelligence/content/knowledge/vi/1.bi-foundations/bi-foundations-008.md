# Đánh giá mức trưởng thành và xác định lộ trình triển khai BI

## 1. Vì sao phải đánh giá trước khi triển khai?

Business Intelligence (BI) là năng lực biến dữ liệu thành thông tin đáng tin cậy để hỗ trợ quyết định kinh doanh. Một hệ thống BI không chỉ là tập hợp biểu đồ trên Excel, Power BI, Tableau hay Looker. Nó còn bao gồm **câu hỏi kinh doanh, định nghĩa chỉ số, dữ liệu nguồn, mô hình dữ liệu, quy trình kiểm soát, người chịu trách nhiệm và cách tổ chức sử dụng báo cáo**.

Doanh nghiệp có thể đã sở hữu nhiều dashboard nhưng vẫn phải tranh luận về cùng một chỉ số doanh thu; ngược lại, một nhóm nhỏ dùng Excel với quy trình đối soát rõ ràng có thể ra quyết định tốt. Vì vậy, đánh giá mức trưởng thành BI là xác định **năng lực hiện tại có đáp ứng được các quyết định cần đưa ra hay chưa**, thay vì xếp hạng mức độ hiện đại của công cụ.

Sau bài học, người học có thể:

- Nhận diện các chiều năng lực cần khảo sát và thu thập bằng chứng để chấm điểm mức trưởng thành BI.
- Phân biệt vấn đề ở dữ liệu, định nghĩa KPI, công nghệ, quản trị và thói quen sử dụng báo cáo.
- Chuyển kết quả đánh giá thành khoảng cách năng lực, danh mục ưu tiên và lộ trình triển khai có điều kiện nghiệm thu.
- Chọn cách khởi đầu phù hợp, từ bảng tính được kiểm soát đến mô hình dữ liệu và dashboard vận hành tự động.

## 2. Hiểu đúng về mức trưởng thành BI

**Mức trưởng thành BI** mô tả mức độ ổn định, có thể lặp lại, có thể mở rộng và có tác động đến quyết định của hoạt động phân tích, báo cáo. Cần phân biệt ba khía cạnh:

| Khía cạnh | Câu hỏi cần trả lời | Bằng chứng tiêu biểu |
|---|---|---|
| Năng lực tạo báo cáo | Có tạo được báo cáo đúng, đủ, đúng hạn không? | Tệp nguồn, lịch cập nhật, phép đối soát, lịch sử lỗi |
| Năng lực quản trị | Có ai chịu trách nhiệm cho dữ liệu và chỉ số không? | Từ điển KPI, quyền truy cập, nhật ký thay đổi, quy trình xử lý sai lệch |
| Năng lực sử dụng | Báo cáo có dẫn đến hành động được ghi nhận không? | Biên bản họp, quyết định, người dùng thực tế, kết quả sau hành động |

Một dashboard được mở nhiều lần chưa chứng minh quyết định tốt hơn; số lượt xem chỉ là tín hiệu sử dụng. Tương tự, chuyển toàn bộ dữ liệu lên một nền tảng mới không tự động giải quyết định nghĩa KPI mâu thuẫn.

### Năm mức trưởng thành để quan sát

Sử dụng thang **0–4** sau đây cho từng chiều năng lực. Đây là *khung đánh giá thực hành đề xuất trong bài*, không phải tiêu chuẩn chứng nhận bắt buộc cho mọi doanh nghiệp.

| Điểm | Mức | Dấu hiệu quan sát được |
|---:|---|---|
| 0 | Chưa hình thành | Không có cách làm ổn định; phụ thuộc vào từng cá nhân; chưa xác định chủ sở hữu. |
| 1 | Manh mún | Báo cáo chủ yếu thủ công; số liệu hoặc cách tính dễ khác nhau giữa các bộ phận. |
| 2 | Có quy trình ban đầu | Có báo cáo định kỳ, người phụ trách và một số quy tắc; kiểm soát còn cục bộ. |
| 3 | Được chuẩn hóa và quản lý | KPI có định nghĩa thống nhất; dữ liệu được kiểm tra; lịch cập nhật, quyền truy cập và xử lý sự cố được vận hành nhất quán. |
| 4 | Được đo lường và cải tiến | Theo dõi chất lượng và giá trị sử dụng bằng chỉ số; cải tiến dựa trên phản hồi, phân tích nguyên nhân và nhu cầu kinh doanh mới. |

Thang điểm này phản ánh **mức hiện tại dựa trên bằng chứng**, không phải mong muốn của người phỏng vấn. Một chiều có thể đạt 3 khi chiều khác vẫn ở 1; vì thế cần giữ cả *hồ sơ từng chiều*, không chỉ một con số tổng.

## 3. Khung đánh giá sáu chiều năng lực

Để bắt đầu, doanh nghiệp có thể chấm sáu chiều dưới đây. Trọng số là ví dụ có thể điều chỉnh theo ngành và mục tiêu; tổng phải bằng 100%.

| Chiều năng lực | Trọng số minh họa | Câu hỏi khảo sát | Bằng chứng cần kiểm tra |
|---|---:|---|---|
| **1. Gắn với quyết định kinh doanh** | 20% | Những quyết định nào sẽ tốt hơn nếu có BI? Có người tài trợ, mục tiêu và mức ưu tiên rõ không? | Danh mục quyết định, KPI kết quả, lịch họp điều hành, người chịu trách nhiệm |
| **2. Dữ liệu và chất lượng dữ liệu** | 25% | Dữ liệu có đầy đủ, đúng, kịp thời và truy vết được không? | Danh mục nguồn, kết quả đối soát, số bản ghi trùng/thiếu, độ trễ cập nhật |
| **3. Định nghĩa chỉ số và mô hình dữ liệu** | 15% | Các phòng ban có tính cùng một KPI theo cùng quy tắc không? Quan hệ dữ liệu có gây đếm lặp không? | Từ điển KPI, quy tắc thời gian, sơ đồ bảng fact/dimension, phép thử tổng hợp |
| **4. Công nghệ và vận hành báo cáo** | 15% | Quy trình nạp dữ liệu, làm mới, phát hành và xử lý lỗi có ổn định không? | Sơ đồ luồng dữ liệu, nhật ký làm mới, cảnh báo, kế hoạch dự phòng |
| **5. Quản trị và an toàn truy cập** | 10% | Ai được xem dữ liệu nào? Thay đổi KPI, nguồn và quyền được kiểm soát ra sao? | Ma trận quyền, phân loại dữ liệu, chủ sở hữu, lịch sử phê duyệt thay đổi |
| **6. Con người và mức độ ứng dụng** | 15% | Người sử dụng có hiểu dữ liệu, tin số liệu và hành động theo báo cáo không? | Phỏng vấn người dùng, thống kê sử dụng, quy trình ra quyết định, phản hồi |

Mỗi chiều nên được đánh giá theo **mẫu báo cáo, nguồn dữ liệu và quy trình thực tế**. Chẳng hạn, câu nói “chúng tôi cập nhật hằng ngày” cần được đối chiếu với thời gian cập nhật cuối cùng và số lần trễ hạn; câu nói “doanh thu đã thống nhất” cần được kiểm tra bằng công thức của kinh doanh và tài chính.

### Quy trình khảo sát có thể thực hiện

1. **Chốt phạm vi:** chọn đơn vị kinh doanh, loại quyết định, kỳ dữ liệu và nhóm báo cáo; ghi rõ trường hợp ngoài phạm vi.
2. **Phỏng vấn theo vai trò:** lãnh đạo sử dụng kết quả, quản lý nghiệp vụ, tài chính, chủ dữ liệu, nhóm làm báo cáo và IT. Yêu cầu mỗi nhóm nêu một quyết định gần đây và báo cáo dùng cho quyết định đó.
3. **Lập bản đồ hiện trạng:** ghi nhận dữ liệu đến từ đâu, ai chuyển đổi, ai đối soát, báo cáo được phân phối như thế nào và lỗi được báo cho ai.
4. **Kiểm tra mẫu:** chọn ít nhất một KPI quan trọng, một chu kỳ báo cáo đã đóng và một tình huống có sai lệch để kiểm tra bằng chứng đầu cuối.
5. **Chấm từng chiều:** ghi điểm 0–4 kèm đường dẫn bằng chứng, người xác nhận và mức tin cậy. Nếu thiếu bằng chứng, ghi “chưa xác minh”, không tự nâng điểm.
6. **Đối chiếu kết quả:** họp thống nhất những khác biệt giữa các bộ phận, ghi lại ý kiến chưa thống nhất và chủ sở hữu việc làm rõ.

Một phiếu đánh giá tối thiểu có các cột: `chiều năng lực`, `điểm`, `bằng chứng`, `vấn đề`, `ảnh hưởng đến quyết định`, `chủ sở hữu`, `mức tin cậy`, `ngày đánh giá`. Tách điểm thực chứng khỏi cảm nhận giúp lần đánh giá sau so sánh được tiến bộ.

### Cách tổng hợp điểm

Với điểm của chiều thứ `i` là `sᵢ` (0–4) và trọng số `wᵢ` tính theo phần trăm, điểm tổng trên thang 100 là:

\[
\text{Điểm BI} = \sum_{i=1}^{6} \frac{s_i}{4} \times w_i
\]

Nếu cột B2:B7 chứa điểm 0–4 và cột C2:C7 chứa trọng số dạng số `20, 25, 15, 15, 10, 15`, công thức Excel là:

```excel
=SUMPRODUCT(B2:B7/4,C2:C7)
```

Giữ cách nhập trọng số nhất quán: nếu nhập dưới dạng ô phần trăm (`20%`...), công thức trả về tỷ lệ và cần định dạng ô kết quả là `%`.

Một cách đọc tổng điểm *mang tính gợi ý* là: `0–<25`: manh mún/chưa hình thành; `25–<50`: bắt đầu có quy trình; `50–<70`: đang chuẩn hóa; `70–<85`: được quản lý; `85–100`: cải tiến có đo lường. **Không dùng ngưỡng này như chứng nhận.** Điểm tổng cao vẫn không bù được lỗi nghiêm trọng về sai doanh thu, phân quyền hoặc bảo mật. Nếu một KPI trọng yếu chưa thể đối soát hoặc quyền dữ liệu nhạy cảm chưa được kiểm soát, cần xử lý trước khi mở rộng báo cáo, dù điểm tổng là bao nhiêu.

## 4. Ví dụ xuyên suốt: doanh nghiệp bán lẻ 20 cửa hàng

Giả sử Công ty An Phú có **20 cửa hàng**, bán tại quầy và trực tuyến. Dữ liệu đơn hàng nằm trong POS, hoàn tiền ở một tệp xuất từ hệ thống bán hàng, khách hàng ở CRM, chi phí ở ERP; một số quản lý cửa hàng vẫn tổng hợp báo cáo bằng Excel. Ban điều hành muốn xem doanh thu thuần theo ngày, cửa hàng và kênh để quyết định luân chuyển hàng và điều chỉnh chương trình khuyến mại.

Khảo sát cho thấy báo cáo tổng hợp mất **hai ngày làm việc sau khi kỳ kết thúc**; đội kinh doanh và tài chính đôi khi lệch nhau vì xử lý giảm giá và hoàn tiền khác nhau. Đây là *dữ kiện giả định của ví dụ*, không phải số liệu ngành.

### Điểm hiện trạng được minh họa

| Chiều | Trọng số | Điểm 0–4 | Đóng góp vào 100 |
|---|---:|---:|---:|
| Gắn với quyết định kinh doanh | 20 | 2 | 10,00 |
| Dữ liệu và chất lượng dữ liệu | 25 | 1 | 6,25 |
| Định nghĩa chỉ số và mô hình dữ liệu | 15 | 1 | 3,75 |
| Công nghệ và vận hành báo cáo | 15 | 2 | 7,50 |
| Quản trị và an toàn truy cập | 10 | 1 | 2,50 |
| Con người và mức độ ứng dụng | 15 | 1 | 3,75 |
| **Tổng** | **100** | | **33,75/100** |

Điểm **33,75** chỉ nói rằng mức vận hành BI còn ở giai đoạn đầu theo khung này. Hai khoảng trống đáng xử lý nhất là **chất lượng dữ liệu** và **định nghĩa KPI**, vì chúng trực tiếp làm giảm độ tin cậy của báo cáo doanh thu. Việc mua thêm giấy phép dashboard không giải quyết ngay hai nguyên nhân đó.

### Biến một tranh luận thành định nghĩa KPI có thể kiểm tra

Đội dự án thống nhất một bản mô tả KPI để cả kinh doanh và tài chính phê duyệt:

| Thành phần | Định nghĩa cho ví dụ |
|---|---|
| Tên chỉ số | Doanh thu thuần bán hàng, chưa bao gồm VAT |
| Mục đích | So sánh hiệu quả bán hàng theo cửa hàng và kênh |
| Công thức | Doanh thu trước giảm giá và hoàn tiền − giảm giá − giá trị hoàn tiền |
| Phạm vi | Đơn hàng đã hoàn tất; loại đơn hủy; quy đổi về VND; loại VAT trước khi tính |
| Thời điểm | Ghi nhận giao dịch bán theo ngày hoàn tất, điều chỉnh hoàn tiền vào ngày ghi nhận hoàn tiền; ghi rõ quy tắc này khi xem số theo kỳ |
| Chiều phân tích | Ngày, cửa hàng, kênh, nhóm sản phẩm |
| Chủ sở hữu nghiệp vụ | Trưởng bộ phận tài chính; bộ phận kinh doanh cùng xác nhận cách sử dụng |
| Tần suất | Làm mới trước 08:00 mỗi ngày theo giờ Việt Nam cho dữ liệu đến hết ngày hôm trước |

Giả sử trong một kỳ, tất cả giá trị đều **chưa VAT**, doanh thu trước giảm giá và hoàn tiền là **6,2 tỷ VND**, giảm giá **0,4 tỷ VND**, hoàn tiền **0,3 tỷ VND**. Doanh thu thuần theo định nghĩa đã chọn là `6,2 − 0,4 − 0,3 = 5,5 tỷ VND`. Nếu dữ liệu báo cáo cho ra **5,489 tỷ VND**, sai lệch tuyệt đối là **11 triệu VND**, tương đương `11 / 5.500 = 0,2%` so với số đã đối soát.

Với ngưỡng kiểm soát minh họa **≤ 0,1%**, báo cáo **chưa đạt** để phát hành chính thức; nhóm dữ liệu cần kiểm tra hoàn tiền thiếu, dòng bán bị nhân đôi khi nối bảng hoặc chênh lệch thời điểm ghi nhận. Phải đối soát trong **cùng kỳ và cùng định nghĩa**, không lấy số liệu bán theo ngày hoàn tất so trực tiếp với số hoàn tiền theo ngày yêu cầu rồi kết luận sai.

Điều quan trọng không nằm ở ngưỡng `0,1%` cụ thể: doanh nghiệp phải thống nhất ngưỡng theo mức trọng yếu, quy trình kế toán và hậu quả của sai lệch; theo dõi sai số cả về **giá trị tuyệt đối** và **tỷ lệ** để tránh bỏ qua sai lệch lớn khi mẫu số nhỏ.

## 5. Từ điểm hiện trạng đến danh sách khoảng trống năng lực

Sau đánh giá, mỗi phát hiện cần được chuyển thành một hành động có thể giao việc. Cấu trúc hữu ích là:

> **Hiện trạng có bằng chứng → Rủi ro với quyết định → Năng lực đích → Công việc cần làm → Tiêu chí nghiệm thu.**

Ví dụ với An Phú:

| Hiện trạng | Hệ quả | Năng lực đích | Hành động và nghiệm thu |
|---|---|---|---|
| Tài chính và kinh doanh tính doanh thu khác nhau | Họp mất thời gian giải thích chênh lệch | Một KPI được phê duyệt | Viết từ điển KPI; hai bộ phận ký xác nhận; dùng chung một công thức |
| File hoàn tiền tải thủ công, đôi khi thiếu ngày | Báo cáo sai hoặc trễ | Dữ liệu đủ và có cảnh báo | Lập quy trình nạp có nhật ký; theo dõi ngày thiếu và đối soát mỗi kỳ |
| Bảng bán hàng nối với bảng dòng hàng làm nhân số đơn | Tỷ lệ, tổng doanh thu bị sai | Mô hình có hạt dữ liệu rõ ràng | Xác định một dòng của bảng fact là gì; kiểm tra tổng trước và sau khi nối |
| Dashboard gửi cho mọi quản lý dưới dạng file chung | Không kiểm soát phạm vi xem | Quyền theo vai trò/phạm vi cửa hàng | Dùng nhóm quyền, kiểm tra bằng tài khoản mẫu từng vai trò |
| Báo cáo được mở nhưng không ai ghi nhận hành động | Khó chứng minh giá trị BI | Báo cáo gắn với chu kỳ quyết định | Ghi biên bản quyết định, chủ việc, thời hạn và chỉ số kết quả |

Một lỗi phổ biến là biến ngay mọi phát hiện thành yêu cầu mua hệ thống mới. Hãy phân loại **nguyên nhân** trước: thiếu định nghĩa, thiếu dữ liệu, lỗi xử lý, thiếu quyền sở hữu, thiếu kỹ năng hay giới hạn nền tảng. Mỗi nhóm có cách giải quyết và chi phí khác nhau.

## 6. Chọn sáng kiến ưu tiên và sắp xếp phụ thuộc

Danh mục BI thường dài hơn nguồn lực. Cách chọn ưu tiên thực dụng gồm hai bước:

1. **Kiểm tra điều kiện bắt buộc:** công việc có phục vụ quyết định quan trọng không, có dữ liệu và chủ sở hữu không, có rủi ro pháp lý/bảo mật nào cần xử lý trước không?
2. **So sánh giá trị với công sức:** ước lượng tác động, tính cấp thiết, mức sẵn sàng của dữ liệu, chi phí triển khai và phụ thuộc vào công việc khác. Cho điểm chỉ để hỗ trợ thảo luận; vẫn phải ghi rõ lý do ưu tiên.

Với An Phú, một thứ tự hợp lý là:

| Thứ tự | Sáng kiến | Vì sao ở vị trí này |
|---:|---|---|
| 1 | Thống nhất định nghĩa doanh thu thuần và nguồn đối soát | Các báo cáo phía sau phụ thuộc vào ý nghĩa KPI và con số chuẩn |
| 2 | Chuẩn hóa dữ liệu POS, hoàn tiền, cửa hàng; kiểm tra chất lượng | Giảm sai lệch và tạo dữ liệu đầu vào đáng tin cậy |
| 3 | Xây mô hình dữ liệu và dashboard điều hành phiên bản đầu | Tạo sản phẩm giúp ra quyết định trên bộ dữ liệu đã kiểm tra |
| 4 | Tự động hóa làm mới, phân quyền và ghi nhật ký vận hành | Giúp sản phẩm duy trì ổn định khi mở rộng |
| 5 | Mở rộng KPI lợi nhuận, tồn kho, dự báo | Chỉ triển khai khi các dữ liệu và định nghĩa bổ sung đã sẵn sàng |

Sơ đồ phụ thuộc thể hiện vì sao không thể coi mọi hạng mục như các công việc độc lập:

```mermaid
flowchart TD
    A[Quyết định kinh doanh cần hỗ trợ] --> B[Định nghĩa KPI và chủ sở hữu]
    B --> C[Kiểm kê và kiểm tra dữ liệu nguồn]
    C --> D[Mô hình dữ liệu được đối soát]
    D --> E[Dashboard và quy trình ra quyết định]
    E --> F[Theo dõi giá trị và mở rộng]
    G[Phân quyền và quản trị thay đổi] --> C
    G --> D
    G --> E
```

Định nghĩa KPI và kiểm kê nguồn có thể bắt đầu song song bằng các nhóm nhỏ, nhưng **không nên công bố KPI chính thức trước khi thống nhất quy tắc tính và kiểm chứng số liệu**. Các công việc về phân quyền cần tham gia ngay từ thiết kế nếu dữ liệu chứa thông tin nhạy cảm.

## 7. Lộ trình BI theo giai đoạn và tiêu chí ra quyết định

Lộ trình nên đi từ **trường hợp sử dụng đem lại giá trị**, kèm năng lực nền tối thiểu, rồi mở rộng có kiểm soát. Dưới đây là lộ trình **minh họa 12 tháng** cho An Phú; thời hạn thực tế phụ thuộc quy mô dữ liệu, hạ tầng và đội ngũ. Các ngưỡng nghiệm thu là mục tiêu giả định cần được thống nhất lại trong dự án.

| Giai đoạn | Công việc chính | Sản phẩm bàn giao | Điều kiện qua cổng (gate) |
|---|---|---|---|
| **0. Khảo sát (tuần 1–2)** | Phỏng vấn người dùng, xem luồng báo cáo, lập bản đồ nguồn, chấm sáu chiều | Biên bản đánh giá, danh mục nguồn, 1–2 trường hợp sử dụng ưu tiên, đường cơ sở | Sponsor chốt quyết định ưu tiên; KPI và chủ nguồn được phân công |
| **1. Xây nền (tuần 3–6)** | Định nghĩa KPI, chuẩn hóa mã cửa hàng và dữ liệu hoàn tiền, thiết lập đối soát | Từ điển KPI phiên bản 1, bảng dữ liệu chuẩn, bộ kiểm tra chất lượng | Chủ nghiệp vụ ký duyệt KPI; sai lệch doanh thu không vượt ngưỡng đã duyệt trên dữ liệu thử nghiệm |
| **2. Thử nghiệm (tuần 7–12)** | Tạo mô hình dữ liệu, dashboard cho 5 cửa hàng; huấn luyện quản lý; ghi phản hồi | Dashboard bản đầu, hướng dẫn sử dụng, nhật ký sự cố và quyết định | Làm mới đúng hạn theo SLO đã chốt; quản lý thí điểm dùng báo cáo trong họp; lỗi nghiêm trọng đã xử lý |
| **3. Mở rộng (tháng 4–6)** | Mở lên 20 cửa hàng, phân quyền, giám sát làm mới, hỗ trợ người dùng | Báo cáo vận hành toàn hệ thống, danh mục quyền và quy trình hỗ trợ | Số liệu đối soát đạt yêu cầu; quyền được thử theo vai trò; có người trực xử lý lỗi |
| **4. Cải tiến (tháng 7–12)** | Đánh giá lợi ích thực tế; mở rộng tồn kho, lợi nhuận hoặc phân tích sâu nếu đủ dữ liệu | Báo cáo giá trị đạt được, backlog mới, đánh giá lại mức trưởng thành | Kết quả sử dụng và chất lượng duy trì ổn định; mỗi tính năng mới có chủ sử dụng và KPI kết quả |

Trong một nhóm ít nguồn lực, có thể bắt đầu bằng **Excel/Power Query và tệp dữ liệu chuẩn hóa** để kiểm chứng định nghĩa và quy trình. Khi cần chia sẻ rộng, phân quyền theo vai trò, cập nhật thường xuyên hoặc quản trị mô hình thống nhất, có thể dùng **Power BI, Tableau hoặc Looker** cùng hạ tầng dữ liệu tương thích. Công cụ nào phù hợp phụ thuộc hệ sinh thái sẵn có, kỹ năng, chi phí sở hữu và nhu cầu triển khai; không cần áp đặt một công cụ cho mọi tình huống.

### Một kiến trúc tối thiểu để làm rõ trách nhiệm

```mermaid
flowchart LR
    S[POS / CRM / ERP / Excel] --> I[Thu nhận dữ liệu và kiểm tra đầu vào]
    I --> M[Bảng fact / dimension có định nghĩa]
    M --> K[Lớp KPI dùng chung]
    K --> R[Báo cáo và dashboard]
    R --> U[Họp điều hành và hành động]
    U --> V[Phản hồi / yêu cầu cải tiến]
    V --> K
```

- **Dữ liệu nguồn:** xác định chủ nguồn, thời điểm lấy dữ liệu, đơn vị tiền tệ, trạng thái giao dịch và lịch sử điều chỉnh.
- **Thu nhận và kiểm soát:** theo dõi bản ghi thiếu, trùng, sai kiểu, chưa ánh xạ; lưu nhật ký từng lần cập nhật và cách chạy lại nếu lỗi.
- **Mô hình dữ liệu:** định nghĩa *grain* (mỗi dòng đại diện một đơn, một dòng sản phẩm hay một giao dịch hoàn tiền), khóa và quan hệ. Ví dụ bảng giao dịch theo **dòng hàng** kết nối với chiều ngày, cửa hàng và sản phẩm; cần tránh cộng tổng cấp đơn nhiều lần khi nối nhiều dòng hàng.
- **Lớp chỉ số:** tính KPI theo một định nghĩa được phê duyệt, không lặp công thức khác nhau ở mỗi biểu đồ.
- **Lớp sử dụng:** thiết kế dashboard theo câu hỏi ra quyết định; kèm chủ báo cáo, ngày cập nhật, bộ lọc và cảnh báo về phạm vi dữ liệu.

Đối với BI phục vụ quản trị, phải quyết định cách xử lý **dữ liệu đến muộn, giao dịch sửa lại, thay đổi mã cửa hàng, quyền truy cập và lịch sử KPI**. Nếu không giải quyết từ đầu ở mức tối thiểu, số liệu kỳ trước có thể thay đổi mà không ai biết lý do.

## 8. Thiết kế kiểm soát chất lượng và vận hành báo cáo

Để dashboard đáng tin, cần đo ít nhất bốn loại chất lượng:

| Thuộc tính | Ví dụ phép đo | Cách sử dụng |
|---|---|---|
| **Đầy đủ (completeness)** | Số cửa hàng có dữ liệu / 20; tỷ lệ bản ghi thiếu mã cửa hàng | Cảnh báo nguồn chưa gửi dữ liệu, không ngầm coi cửa hàng thiếu là doanh thu bằng 0 |
| **Chính xác/nhất quán (accuracy/consistency)** | Chênh lệch tổng doanh thu sau xử lý với nguồn đã đối soát | Chặn phát hành hoặc ghi chú ngoại lệ khi vượt ngưỡng |
| **Kịp thời (timeliness)** | Thời gian hoàn tất làm mới; tỷ lệ lần làm mới trước 08:00 | Đặt cam kết dịch vụ (SLO) phù hợp lịch ra quyết định |
| **Duy nhất và hợp lệ (uniqueness/validity)** | Số mã giao dịch trùng; giá trị tiền âm bất thường; khóa ngoại không khớp | Khoanh vùng nguyên nhân và tránh cộng lặp/sai chiều |

Đừng dùng mỗi tỷ lệ tổng hợp để che lỗi quan trọng. Một báo cáo có tỷ lệ bản ghi hợp lệ 99,9% vẫn có thể sai lớn nếu 0,1% còn lại là giao dịch giá trị cao. Nên có cả kiểm tra **theo giá trị tiền, nhóm cửa hàng, ngày, trạng thái giao dịch** và danh sách ngoại lệ cần xử lý.

Đề xuất quy trình phát hành cho KPI trọng yếu:

1. Nạp dữ liệu, ghi `batch_id`, thời gian, phạm vi và số bản ghi.
2. Kiểm tra thiếu/trùng, giá trị bất hợp lệ và ánh xạ mã.
3. Đối soát tổng theo ngày/cửa hàng/kênh với nguồn được phê duyệt.
4. Nếu vượt ngưỡng, gắn trạng thái **chưa đạt**, thông báo chủ dữ liệu và không công bố như số liệu đã chốt.
5. Khi được xác minh, ghi nhận phiên bản dữ liệu, phiên bản công thức KPI, thời điểm cập nhật và người xác nhận.
6. Theo dõi sự cố, nguyên nhân gốc và biện pháp tránh lặp lại.

Điều chỉnh dữ liệu phải có dấu vết; sửa tay một con số trực tiếp trên dashboard hoặc file tổng hợp mà không ghi nhận nguồn sửa sẽ khiến việc đối soát lần sau khó hơn.

## 9. Vai trò, quản trị thay đổi và năng lực con người

Một chương trình BI nhỏ vẫn cần phân định trách nhiệm, ngay cả khi một người kiêm nhiều vai trò:

| Vai trò | Trách nhiệm chính | Quyết định/phê duyệt tiêu biểu |
|---|---|---|
| **Sponsor nghiệp vụ** | Xác định giá trị và thứ tự ưu tiên | Chọn bài toán, cấp nguồn lực, quyết định mở rộng |
| **Product owner/đại diện người dùng** | Chuyển quyết định thành yêu cầu, thử nghiệm báo cáo | Duyệt luồng sử dụng và tiêu chí chấp nhận |
| **Chủ KPI (business owner)** | Định nghĩa cách tính, phạm vi và ngoại lệ | Phê duyệt thay đổi KPI và giải thích ý nghĩa |
| **Data owner/steward** | Quản lý nguồn, chất lượng và quy tắc dữ liệu | Xác nhận số liệu đối soát, xử lý dữ liệu thiếu/sai |
| **Data engineer/BI developer** | Xây luồng nạp, mô hình, báo cáo và giám sát | Triển khai kỹ thuật, kiểm tra tác động khi sửa |
| **IT/bảo mật** | Quản lý danh tính, quyền truy cập, sao lưu và vận hành | Chấp thuận phân quyền và kiểm soát kỹ thuật |

Thiết lập nhịp làm việc cụ thể: hàng tuần xem lỗi dữ liệu và phản hồi người dùng; hàng tháng xem KPI sử dụng và hiệu quả kinh doanh; hàng quý rà soát danh mục ưu tiên và đánh giá lại những chiều trưởng thành thay đổi. Đối với mỗi yêu cầu đổi công thức, cần biết **ai yêu cầu, lý do, ngày hiệu lực, chỉ số/báo cáo bị ảnh hưởng, người duyệt và cách so sánh với dữ liệu lịch sử**.

Đào tạo không chỉ là chỉ cách nhấn bộ lọc. Người dùng cần biết khi nào dữ liệu được chốt, KPI có bao gồm hoàn tiền/VAT hay không, cách đọc ngoại lệ, và nên làm gì khi thấy một con số bất thường. Dashboard nên xuất hiện trong **cuộc họp và quy trình quyết định thực tế**; nếu vẫn ra quyết định bằng một file khác, hãy tìm lý do trước khi xây thêm biểu đồ.

## 10. Đo hiệu quả triển khai thay vì chỉ đếm dashboard

Định nghĩa đường cơ sở trước dự án, rồi đo lại bằng cùng cách. Các chỉ số đánh giá nên cân bằng **chất lượng, vận hành, sử dụng và kết quả kinh doanh**:

| Nhóm | Đường cơ sở giả định của An Phú | Mục tiêu thí điểm minh họa | Lưu ý khi kết luận |
|---|---|---|---|
| Thời gian có báo cáo sau kỳ | 2 ngày làm việc | Trước 08:00 ngày hôm sau | Chỉ tính sau khi dữ liệu nguồn đủ và qua kiểm tra |
| Sai lệch doanh thu khi đối soát | Chưa đo nhất quán | ≤ 0,1% trên kỳ và phạm vi đã thống nhất | Theo dõi cả giá trị VND và ngoại lệ trọng yếu |
| Đúng hạn làm mới | Chưa ghi nhận | ≥ 95% số lần làm mới đã lên lịch | Mẫu số là tổng số lần đã lên lịch trong kỳ đánh giá |
| Người quản lý dùng báo cáo trong họp | Chưa đo | ≥ 4/5 quản lý cửa hàng thí điểm mỗi tuần | Xác minh qua họp hoặc hành động, không chỉ số lần mở |
| Quyết định có ghi nhận dữ liệu làm căn cứ | Chưa ghi nhận | Có biên bản và người thực hiện cho các quyết định thí điểm | Đo kết quả sau hành động, tránh gán toàn bộ biến động doanh thu cho BI |

Nếu muốn tính lợi ích tiền tệ, có thể ước lượng **giờ tổng hợp báo cáo tiết kiệm được × chi phí giờ lao động**, cộng các lợi ích đã xác minh khác, rồi so với **chi phí xây dựng + vận hành + giấy phép + đào tạo**. Không tự động ghi nhận tăng doanh thu là lợi ích do BI tạo ra: cần kiểm tra các nguyên nhân đồng thời như giá bán, mùa vụ, chiến dịch và thị trường.

**Điểm dừng quan trọng:** nếu sau thí điểm, KPI vẫn chưa tin cậy hoặc quản lý không dùng báo cáo trong quyết định, hãy sửa phạm vi, mô hình hoặc quy trình sử dụng trước khi triển khai toàn hệ thống. Lộ trình là giả thuyết quản trị được cập nhật bằng bằng chứng, không phải lịch phát hành cứng bằng mọi giá.

## 11. Bài thực hành: tự xây bản đánh giá và lộ trình 90 ngày

**Tình huống:** Một doanh nghiệp phân phối có báo cáo doanh thu Excel hằng tuần, hai phòng ban tính tỷ lệ hoàn hàng theo hai cách, dữ liệu kho cập nhật sau ba ngày và nhân viên kinh doanh muốn có dashboard theo khu vực. Nhóm dự án có một chuyên viên phân tích, một người phụ trách dữ liệu nguồn bán thời gian và một trưởng phòng kinh doanh làm sponsor.

**Yêu cầu:**

1. Chọn **ba chiều năng lực** cần khảo sát đầu tiên; với mỗi chiều nêu **một bằng chứng** phải xem và **một người** cần phỏng vấn.
2. Viết định nghĩa sơ bộ cho KPI “tỷ lệ hoàn hàng”: chọn tử số, mẫu số, mốc thời gian, đơn vị đo và các trường hợp loại trừ; liệt kê điều cần được nghiệp vụ xác nhận.
3. Đề xuất **ba hạng mục trong 90 ngày**, sắp theo thứ tự phụ thuộc, và đặt ít nhất **một tiêu chí nghiệm thu có thể đo được** cho mỗi hạng mục.
4. Nêu một lý do vì sao không nên phát hành dashboard theo khu vực ngay khi dữ liệu kho còn trễ, *nếu* dashboard dùng dữ liệu tồn kho để khuyến nghị bán hàng.

### Gợi ý tự đối chiếu

- Ba chiều có tính cấp thiết cao là **định nghĩa KPI/mô hình dữ liệu**, **chất lượng dữ liệu** và **gắn với quyết định kinh doanh**. Bằng chứng có thể là công thức hoàn hàng của hai phòng ban, nhật ký cập nhật kho và ví dụ quyết định phân bổ hàng gần nhất; phỏng vấn tương ứng chủ KPI, chủ dữ liệu kho và trưởng phòng kinh doanh.
- KPI “tỷ lệ hoàn hàng” chưa có một công thức mặc định đúng cho mọi trường hợp: có thể tính theo **số đơn hoàn / số đơn đủ điều kiện** hoặc **giá trị hoàn / doanh thu đủ điều kiện**. Phải chọn rõ một cách, xác định kỳ theo ngày bán hay ngày hoàn, xử lý hoàn một phần/hoàn nhiều lần và loại đơn hủy; không trộn số đơn ở tử số với doanh thu ở mẫu số.
- Một lộ trình hợp lý là **ngày 1–30:** thống nhất câu hỏi quyết định, chủ KPI và từ điển chỉ số; **ngày 31–60:** kiểm kê nguồn, kiểm tra độ trễ và đối soát; **ngày 61–90:** dashboard thí điểm cho một khu vực sau khi qua ngưỡng chất lượng. Tiêu chí đo có thể là KPI được hai bộ phận ký duyệt, báo cáo đối soát đủ bốn tuần, và lịch cập nhật đạt tỷ lệ đúng hạn thống nhất.
- Nếu khuyến nghị dựa trên tồn kho ba ngày trước, hệ thống có thể đề xuất bán sản phẩm đã hết hàng hoặc điều chuyển sai địa điểm. Phải hiển thị thời điểm dữ liệu, cải thiện độ trễ hoặc giới hạn dashboard ở thông tin chưa cần dữ liệu tồn kho mới.

## 12. Checklist đầu ra của một đợt đánh giá BI

Trước khi trình lộ trình cho ban điều hành, kiểm tra xem đã có:

- [ ] Danh sách **quyết định kinh doanh ưu tiên**, người ra quyết định và kết quả cần cải thiện.
- [ ] **Bản đồ nguồn dữ liệu**: hệ thống, chủ sở hữu, độ trễ, phạm vi và rủi ro.
- [ ] **Phiếu chấm sáu chiều** với bằng chứng, ngày đánh giá và các điểm còn chưa xác minh.
- [ ] **Từ điển KPI đầu tiên**: công thức, đơn vị, phạm vi, thời gian, chủ sở hữu và ngoại lệ.
- [ ] **Danh sách khoảng trống** liên kết trực tiếp tới rủi ro và năng lực đích.
- [ ] **Danh mục ưu tiên và sơ đồ phụ thuộc**, gồm quy trình kiểm soát dữ liệu và quyền truy cập.
- [ ] **Lộ trình theo giai đoạn**, có người phụ trách, sản phẩm bàn giao, nguồn lực, tiêu chí qua cổng và kế hoạch xử lý lỗi.
- [ ] **Đường cơ sở và cách đo giá trị** sau thí điểm, cùng lịch rà soát để điều chỉnh lộ trình.

Mức trưởng thành BI không phải đích đến cố định. Giá trị của việc đánh giá nằm ở khả năng chỉ ra **quyết định nào đang bị cản trở bởi dữ liệu hoặc cách làm hiện tại**, sau đó chọn bước cải tiến nhỏ nhất nhưng có thể kiểm chứng. Khi định nghĩa được thống nhất, dữ liệu được đối soát và người dùng đưa báo cáo vào công việc hằng ngày, doanh nghiệp mới có nền tảng vững chắc để mở rộng hệ thống BI.
