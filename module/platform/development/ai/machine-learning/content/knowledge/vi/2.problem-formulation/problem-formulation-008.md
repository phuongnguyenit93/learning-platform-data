# Kiểm tra tính khả thi về dữ liệu, thời gian đáp ứng và nguồn lực

Một bài toán có thể được mô tả đúng về mặt thuật toán nhưng vẫn **không khả thi trong điều kiện triển khai**. Mô hình dự báo cần dữ liệu chưa được thu thập; thuật toán tìm đường chạy đúng nhưng không đáp ứng lúc lượng yêu cầu tăng cao; hệ thống suy luận có quy tắc rõ ràng nhưng không có người duy trì khi chính sách thay đổi. Vì vậy, trước khi xây dựng giải pháp AI, cần kiểm tra ba câu hỏi:

1. **Dữ liệu và tri thức đầu vào có sẵn, đủ chất lượng và đúng thời điểm không?**
2. **Giải pháp có trả kết quả kịp thời trong tải thực tế không?**
3. **Nhân lực, hạ tầng, ngân sách và thời gian thực hiện có đủ để xây dựng, vận hành không?**

Trong mô-đun **AI_MACHINE_LEARNING**, việc kiểm tra này là một phần của **mô hình hóa bài toán**: chuyển nhu cầu nghiệp vụ thành bài toán tìm kiếm, suy luận hoặc học máy có thể đo lường. Các bước chuẩn bị dữ liệu, tạo đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và kiểm tra khả năng khái quát hóa chỉ có giá trị khi bài toán đã vượt qua các điều kiện khả thi cơ bản.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập bảng yêu cầu về **dữ liệu**, **độ trễ/tải**, **nguồn lực** cho một bài toán AI.
- Phân biệt dữ liệu **có trong lịch sử** với dữ liệu **sẵn có đúng thời điểm dự đoán**; phát hiện rủi ro rò rỉ dữ liệu và nhãn thiếu tin cậy.
- Chuyển yêu cầu như “phản hồi nhanh” thành ngưỡng kiểm chứng được: **p95**, thông lượng, tỷ lệ lỗi, điều kiện đo.
- Ước lượng sơ bộ dung lượng, khả năng phục vụ, nhân lực gắn nhãn, chi phí triển khai và chi phí duy trì.
- Đề xuất thí nghiệm nhỏ để xác minh giả định và đưa ra một trong ba quyết định: **khả thi**, **khả thi có điều kiện**, **chưa khả thi**.

## 1. Tính khả thi là gì?

Một bài toán **khả thi** khi có cách cung cấp đầu vào cần thiết, tạo kết quả trong thời gian yêu cầu và duy trì giải pháp trong giới hạn nguồn lực đã xác định. Không nên đánh đồng:

| Khái niệm | Câu hỏi cần trả lời |
| --- | --- |
| **Khả thi về mặt bài toán** | Đầu vào, đầu ra, ràng buộc và tiêu chí thành công đã được mô tả đủ rõ chưa? |
| **Khả thi về dữ liệu/tri thức** | Đầu vào có thể thu thập, kiểm chứng và sử dụng đúng thời điểm không? |
| **Khả thi về kỹ thuật** | Thuật toán, dịch vụ và phụ thuộc của chúng có đáp ứng tải, độ trễ và độ tin cậy không? |
| **Khả thi về nguồn lực** | Có đủ người, máy, quyền truy cập, thời gian và kinh phí để xây dựng lẫn bảo trì không? |
| **Giá trị nghiệp vụ** | Khi giải pháp hoạt động, lợi ích có xứng với chi phí và rủi ro không? |

Một hệ thống cho dự đoán chính xác trên tập kiểm tra vẫn có thể **không khả thi** nếu kết quả đến quá muộn để người điều phối hành động. Ngược lại, một giải pháp đơn giản, rẻ và đúng hạn có thể tốt hơn một mô hình phức tạp chỉ cải thiện rất ít chỉ số.

### Đầu ra của bước kiểm tra

Tài liệu khả thi tối thiểu nên nêu:

- **Câu hỏi cần giải, thời điểm ra quyết định, kết quả trả về** và tiêu chí đánh giá.
- **Danh mục đầu vào**: nguồn, chất lượng, chủ sở hữu, quyền truy cập, thời điểm xuất hiện.
- **Ngưỡng hoạt động**: độ trễ, lưu lượng, độ tin cậy, quy mô dữ liệu và thời gian cập nhật.
- **Giới hạn nguồn lực**: hạ tầng, ngân sách, nhân sự, thời gian hoàn thành và chi phí vận hành.
- **Giả định, bằng chứng, rủi ro và thí nghiệm xác minh**.
- **Quyết định**: thực hiện, thực hiện có điều kiện, hoặc thay đổi phạm vi/giải pháp.

## 2. Tình huống xuyên suốt: cảnh báo nguy cơ giao hàng trễ

Giả sử một nhóm xây dựng chức năng **cảnh báo nguy cơ giao trễ ngay khi đơn hàng được chấp nhận**, để điều phối viên cân nhắc xử lý. Nhóm có thể dùng quy tắc thủ công, mô hình học máy hoặc kết hợp với tìm đường. Các thông số dưới đây là **giả định phục vụ bài học, không phải kết quả đo của hệ thống thật**.

| Thành phần | Giả định hoặc yêu cầu |
| --- | --- |
| Thời điểm ra quyết định | Ngay khi hệ thống chấp nhận đơn, trước khi bắt đầu giao |
| Đầu ra | Điểm nguy cơ trễ và/hoặc mức cảnh báo |
| Dữ liệu lịch sử | 24.000 đơn trong 3 tháng; khoảng 10% đơn được ghi nhận trễ |
| Đặc trưng dự kiến | Quãng đường dự kiến, số điểm dừng dự kiến, giờ nhận đơn, dự báo thời tiết, loại dịch vụ |
| Chất lượng dữ liệu sơ bộ | 85% bản ghi đầy đủ các đặc trưng dự kiến |
| Thời gian phản hồi | **p95 không quá 300 ms**, đo từ khi nhận đến khi trả phản hồi |
| Tải cao điểm | **120 yêu cầu/giây** trong khoảng cao điểm đã xác định |
| Giới hạn máy chủ phục vụ | Tối đa **4 replica** dành cho chức năng này |

Các con số là **đầu vào để kiểm tra**, chưa chứng minh phương án khả thi. Ví dụ, “24.000 đơn” không cho biết bao nhiêu đơn có nhãn đúng, có dữ liệu như lúc nhận đơn, hoặc đại diện cho tháng kế tiếp.

### Phát biểu bài toán trước khi ước lượng

**Đầu vào tại thời điểm t₀:** thông tin đơn hàng đã biết, bản chụp đặc trưng tính được từ dữ liệu hiện có tại t₀. **Đầu ra:** xác suất hoặc điểm rủi ro của biến cố giao trễ theo thời hạn đã hứa. **Nhãn lịch sử:** trễ hay không trễ, chỉ có thể xác nhận **sau khi đơn hoàn tất**.

Đề bài phải định nghĩa chính xác “trễ”: giao sau thời điểm hẹn nào, múi giờ nào, cách xử lý đơn hủy/trả lại và đơn thay đổi thời hạn. Nếu mục tiêu không rõ, việc kiểm tra tính khả thi và đo hiệu quả đều không đáng tin.

## 3. Kiểm tra tính khả thi về dữ liệu và tri thức

### 3.1. Ba hướng giải cần ba loại đầu vào khác nhau

| Hướng giải | Dữ liệu/tri thức phải có | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Tìm kiếm** | Tập trạng thái, hành động hợp lệ, đích, đồ thị hoặc quan hệ chuyển, chi phí/ràng buộc | Đường đi có đủ và cập nhật không? Chi phí di chuyển có đúng đơn vị và đúng thời điểm không? |
| **Suy luận** | Sự kiện, quy tắc, ưu tiên giữa quy tắc, cách xử lý dữ kiện thiếu | Ai xác nhận các quy tắc? Luật có mâu thuẫn, lỗi thời hoặc phụ thuộc vào thông tin chưa có không? |
| **Học từ dữ liệu** | Ví dụ quan sát, đặc trưng, nhãn/đầu ra (nếu học có giám sát), thời điểm ghi nhận | Nhãn có đáng tin không? Đặc trưng có tồn tại khi dự đoán không? Dữ liệu có đại diện cho ca triển khai không? |

**Có dữ liệu** không đồng nghĩa với **có dữ liệu dùng được**. Đặc biệt, tập dữ liệu huấn luyện phải phản ánh những gì dịch vụ thực sự biết khi đưa ra quyết định.

### 3.2. Bảng kiểm dữ liệu tối thiểu

Với từng nguồn hoặc trường dữ liệu, hãy ghi rõ:

| Tiêu chí | Nội dung cần kiểm tra | Ví dụ trong bài toán giao hàng |
| --- | --- | --- |
| Sự tồn tại | Có thể truy cập nguồn nào, định dạng gì, số lượng bao nhiêu? | Log đơn hàng của 3 tháng gần nhất |
| Quyền sử dụng | Có quyền truy cập, lưu trữ và dùng cho mục đích này không? | Chỉ sử dụng các trường đã được cho phép, hạn chế định danh cá nhân |
| Đúng thời điểm | Trường có sẵn tại t₀ hay chỉ hình thành sau khi giao? | Quãng đường dự kiến có tại t₀; giờ giao thực tế thì không |
| Độ đầy đủ | Tỷ lệ thiếu từng trường và tỷ lệ bản ghi có đủ trường? | 85% bản ghi đầy đủ mọi đặc trưng dự kiến |
| Chất lượng | Trùng lặp, sai đơn vị, giá trị bất thường, đồng hồ hệ thống sai? | Quãng đường âm hoặc đơn vị m/km lẫn lộn |
| Nhãn | Có định nghĩa ổn định, được ghi nhất quán và đã kiểm tra thủ công? | “Trễ” so với thời hạn hứa tại thời điểm chấp nhận đơn |
| Tính đại diện | Có đủ mùa vụ, khu vực, thời gian, nhóm khách và trường hợp hiếm? | Chỉ có dữ liệu mùa khô nhưng triển khai cả mùa mưa |
| Thay đổi theo thời gian | Nguồn, định nghĩa hoặc phân phối có thể thay đổi? | Thêm chính sách giao nhanh làm thay đổi tỷ lệ trễ |

Trong ví dụ, tỷ lệ 85% cho phép tính **24.000 × 85% = 20.400 bản ghi đầy đủ**, với giả định 85% được đo trên đúng bộ đặc trưng cần dùng. Còn **3.600 bản ghi** có ít nhất một giá trị thiếu. Không nên tự động xóa toàn bộ 3.600 bản ghi: cần xem lý do thiếu, khả năng điền khuyết và việc loại bỏ có làm thiên lệch nhóm khách/khu vực hay không.

Nếu tỷ lệ trễ ghi nhận là 10%, toàn tập có khoảng **2.400 đơn trễ**, nhưng không được suy ra rằng tập 20.400 bản ghi đầy đủ cũng có đúng 10% trễ. Cần **đếm lại phân bố nhãn trên từng tập con**.

### 3.3. Tránh rò rỉ dữ liệu và sai thời điểm

Một lỗi phổ biến là dùng **giờ giao thực tế** hoặc **trạng thái giao cuối cùng** làm đặc trưng để dự đoán trễ **ngay khi nhận đơn**. Trong dữ liệu lưu trữ, các cột này có sẵn sau khi kết thúc đơn, khiến điểm số thử nghiệm cao giả tạo. Lúc triển khai ở t₀, chúng chưa tồn tại.

Để tránh lỗi này:

1. Ghi rõ **thời điểm dự đoán t₀** và thời điểm mỗi đặc trưng có thể biết.
2. Tạo đặc trưng từ **bản chụp dữ liệu tại t₀** hoặc dữ liệu có lịch sử thời điểm thay đổi (point-in-time).
3. Tách dữ liệu theo thời gian khi cần dự đoán đơn tương lai; kiểm tra trùng đơn, trùng chuyến giữa các tập.
4. Chỉ dùng nhãn sau khi đơn có kết quả; tránh để nhãn hoặc thông tin tương đương xuất hiện gián tiếp trong đặc trưng.

Không được coi “dữ liệu đã có trong bảng hiện tại” là bằng chứng “dữ liệu đã có tại t₀”.

### 3.4. Kiểm tra nhanh bằng mã

Ví dụ sau **chỉ là khung kiểm tra** trên tệp giả định orders.csv. Các trường phải được xác thực với cấu trúc dữ liệu thực tế trước khi sử dụng:

~~~python
import pandas as pd

df = pd.read_csv("orders.csv")

features = [
    "distance_km", "planned_stops", "rain_forecast", "service_type"
]
required = ["ordered_at", "late", *features]
missing_columns = set(required) - set(df.columns)
if missing_columns:
    raise ValueError(f"Thiếu cột: {sorted(missing_columns)}")
if df.empty:
    raise ValueError("Tệp dữ liệu không có bản ghi")
df["ordered_at"] = pd.to_datetime(df["ordered_at"], errors="raise")

print("Tổng số đơn:", len(df))
print("Tỷ lệ có nhãn:", df["late"].notna().mean())
print("Tỷ lệ đủ đặc trưng:", df[features].notna().all(axis=1).mean())
print("Phân bố nhãn:", df["late"].value_counts(dropna=False).to_dict())
print("Thiếu theo cột:", df[features].isna().mean().to_dict())

# Tách theo thời điểm nhận đơn để xem xét khả năng dự đoán tương lai.
df = df.sort_values("ordered_at")
cut = int(0.8 * len(df))
train_period, test_period = df.iloc[:cut], df.iloc[cut:]
print("Số đơn train/test:", len(train_period), len(test_period))
~~~

Mã **không kiểm chứng được tính đúng thời điểm** nếu tệp chỉ giữ giá trị cuối cùng của mỗi trường. Muốn xác minh điểm đó, cần thêm nhật ký cập nhật hoặc bảng đặc trưng chụp đúng lúc nhận đơn. Tập kiểm tra 20% cuối cũng phải có nhãn đã hoàn tất; nhãn chưa phát sinh cần được xử lý riêng.

### 3.5. Khi dữ liệu chưa đủ thì sao?

- Nếu thiếu **đồ thị/chi phí đáng tin** cho tìm đường, có thể giới hạn khu vực thử nghiệm, cập nhật nguồn tuyến hoặc dùng lộ trình được duyệt.
- Nếu thiếu **quy tắc được xác nhận**, cần chủ sở hữu nghiệp vụ phê duyệt luật trước khi tự động hóa; không suy đoán chính sách.
- Nếu thiếu **nhãn hoặc đặc trưng đúng thời điểm** cho học máy, ưu tiên đo chất lượng dữ liệu, thiết kế thu thập thêm và triển khai một baseline quy tắc hợp lệ trong khi thử nghiệm.

Không có một ngưỡng cố định như “cần ít nhất 1.000 mẫu” cho mọi bài toán. Số mẫu cần thiết phụ thuộc vào tỷ lệ sự kiện, số đặc trưng, độ phức tạp mô hình, mức biến động và sai số có thể chấp nhận. Một **thí nghiệm đánh giá trên dữ liệu chưa thấy** cung cấp bằng chứng tốt hơn chỉ nhìn số bản ghi.

## 4. Kiểm tra thời gian đáp ứng và tải

### 4.1. Định nghĩa yêu cầu có thể đo

“Phải nhanh” chưa đủ để thiết kế. Một yêu cầu rõ hơn là:

> Trong tải cao điểm 120 yêu cầu/giây, tính từ lúc API nhận yêu cầu đến khi trả kết quả, **95% yêu cầu có độ trễ không quá 300 ms**, với tỷ lệ lỗi không vượt ngưỡng đã thỏa thuận; đo trên phiên bản và hạ tầng dự kiến triển khai.

Các khái niệm cần phân biệt:

- **Độ trễ (latency):** thời gian xử lý một yêu cầu từ điểm bắt đầu đến điểm kết thúc đã định.
- **p95:** phân vị 95 của phân bố độ trễ; không có nghĩa *mọi* yêu cầu đều dưới ngưỡng.
- **Thông lượng (throughput):** số yêu cầu hoàn tất trong một đơn vị thời gian, ví dụ req/s.
- **Tải đồng thời (concurrency):** số yêu cầu đang được xử lý cùng lúc.
- **Tỷ lệ lỗi và timeout:** ảnh hưởng trực tiếp đến chất lượng phục vụ; không thể chỉ đo yêu cầu thành công rồi bỏ qua lỗi.

Cần đo cả độ trễ **cuối-đến-cuối** (end-to-end), bao gồm truy xuất dữ liệu, kiểm tra luật, suy luận mô hình, tuần tự hóa kết quả, giao tiếp mạng và thời gian chờ hàng đợi. Thời gian chạy riêng thuật toán thường chỉ là một phần.

### 4.2. Lập ngân sách độ trễ

Với giới hạn 300 ms, giả sử nhóm dành một ngân sách **thiết kế sơ bộ** như sau:

| Khâu trong một yêu cầu | Ngân sách mục tiêu |
| --- | ---: |
| Nhận yêu cầu, xác thực và kiểm tra đầu vào | 20 ms |
| Đọc và kết hợp đặc trưng | 70 ms |
| Kiểm tra quy tắc nghiệp vụ | 20 ms |
| Mô hình đưa ra dự đoán | 50 ms |
| Tuần tự hóa và truyền kết quả | 80 ms |
| **Phần dự phòng** (biến động/chờ) | **60 ms** |
| **Tổng ngân sách** | **300 ms** |

Đây là **kế hoạch phân bổ**, không phải số đo và cũng không bảo đảm p95 cuối-đến-cuối ≤ 300 ms. **Phân vị p95 của tổng thời gian không bằng tổng các phân vị p95 từng công đoạn**; phải đo phân bố độ trễ của **toàn bộ yêu cầu** dưới tải thực tế. Nếu một phép đọc dữ liệu có thể mất vài giây trong lúc tăng tải, con số 70 ms danh nghĩa không giúp đáp ứng SLA/SLO.

### 4.3. Ước lượng khả năng phục vụ

Giả sử thử tải trên môi trường đại diện cho thấy **một replica phục vụ tối đa 50 req/s mà vẫn đạt mục tiêu p95**, trong cấu hình đã kiểm chứng. Nhóm muốn vận hành ở **không quá 70% mức này** để có dư địa:

\[
q_\text{mục tiêu/replica} = 50 \times 0{,}70 = 35\ \text{req/s}
\]

Với tải đỉnh giả định **120 req/s**, số replica ước lượng:

\[
n = \left\lceil \frac{120}{35} \right\rceil = 4
\]

Kết quả **4 replica** chỉ cho thấy phương án *có thể* đáp ứng giới hạn máy chủ theo giả định. Cần thử lại với cả bốn replica vì database, dịch vụ đặc trưng, bộ nhớ đệm hoặc mạng có thể trở thành nút nghẽn chung. Nếu một replica hỏng, ba replica chỉ có ngân sách **3 × 35 = 105 req/s**, không đủ cho tải 120 req/s theo mức sử dụng mục tiêu; phải tính riêng yêu cầu dự phòng sự cố.

Theo **định luật Little**, ở trạng thái ổn định:

\[
L = \lambda W
\]

Trong đó \(L\) là **số yêu cầu đang ở trong hệ thống trung bình**, \(\lambda\) là thông lượng trung bình (yêu cầu/giây) và \(W\) là **thời gian nằm trong hệ thống trung bình** (giây). Nếu \(\lambda = 120\ \text{req/s}\) và **thời gian trung bình** \(W = 0{,}18\) giây, ta có \(L = 21{,}6\) yêu cầu đồng thời trung bình. **Không được thay p95 vào công thức này**, vì định luật sử dụng giá trị trung bình. Concurrency cũng không đồng nghĩa trực tiếp với số lõi CPU: yêu cầu có thể chờ I/O hoặc dùng tài nguyên khác nhau.

### 4.4. Thử tải phải trả lời điều gì?

Đo theo các mức tải đại diện (bình thường, cao điểm và đột biến), với dữ liệu gần thực tế:

1. **p50/p95/p99 end-to-end**, timeout và tỷ lệ lỗi; giữ điều kiện đo và độ dài phép thử rõ ràng.
2. **Thông lượng đạt được**, hàng đợi có tăng liên tục không và thời gian hồi phục sau đột biến.
3. **CPU, RAM, I/O, truy vấn dữ liệu**, tỷ lệ trúng bộ nhớ đệm và thời gian xử lý theo từng khâu.
4. **Khả năng dự phòng:** một instance hoặc phụ thuộc chậm/hỏng thì hệ thống còn đáp ứng mục tiêu nào?
5. **Tính ổn định theo dữ liệu:** đầu vào dài, tuyến nhiều nút, trường hợp thiếu dữ liệu hoặc quy tắc phức tạp có khiến độ trễ tăng mạnh không?

Đối với **tìm kiếm**, kích thước đồ thị, hệ số phân nhánh và số ràng buộc ảnh hưởng đến thời gian; có thể cần giới hạn phạm vi, tiền xử lý hoặc thuật toán phù hợp. Đối với **suy luận**, số quy tắc, chuỗi suy diễn và cập nhật tri thức quyết định chi phí. Đối với **học máy**, kích thước mô hình và nhất là thời gian lấy/tạo đặc trưng có thể chiếm phần lớn độ trễ.

### 4.5. Chọn luồng đồng bộ hay bất đồng bộ

Nếu kết quả phải xuất hiện **ngay khi nhận đơn để chặn hay điều hướng quyết định**, đường xử lý đồng bộ phải đáp ứng yêu cầu phản hồi. Nếu kết quả chỉ dùng cho báo cáo cuối ngày, có thể tính theo **lô (batch)**, đổi từ mục tiêu mili giây sang thời hạn hoàn tất lô. Một số trường hợp hợp lý với cách kết hợp: API trả xác nhận tiếp nhận nhanh, còn phân tích sâu được xử lý sau và hiển thị khi hoàn tất.

**Không được tự chuyển xử lý sang bất đồng bộ** nếu nghiệp vụ cần kết quả trước khi ra quyết định; làm vậy thay đổi yêu cầu, không phải giải quyết nó.

## 5. Kiểm tra nguồn lực và chi phí vòng đời

### 5.1. Ước lượng hạ tầng

Cần ước lượng tách biệt:

| Giai đoạn | Tài nguyên thường dùng |
| --- | --- |
| Thu thập/chuẩn bị dữ liệu | Lưu trữ, CPU, I/O, ETL, kiểm soát chất lượng |
| Huấn luyện và đánh giá | RAM cho dữ liệu, CPU/GPU nếu cần, thời gian chạy, lưu phiên bản mô hình |
| Phục vụ trực tuyến | Số replica, RAM nạp mô hình, CPU, mạng, bộ nhớ đệm, cơ sở dữ liệu |
| Giám sát và bảo trì | Log, metric, cảnh báo, kiểm tra dữ liệu/mô hình, cập nhật luật và mô hình |

Một phép tính thô: ma trận đặc trưng **24.000 hàng × 40 cột × 4 byte** cho mỗi số thực 32-bit cần:

\[
24.000 \times 40 \times 4 = 3.840.000\ \text{byte}
\approx 3{,}84\ \text{MB}
\]

Đây **chỉ là dung lượng các giá trị số thô**, không phải tổng RAM cần huấn luyện. Bản sao mảng, bảng dữ liệu, mã hóa biến phân loại, chỉ mục, trung gian tính toán, bộ nhớ mô hình, thực thi song song và phần mềm nền có thể làm mức sử dụng tăng nhiều lần. Không chọn máy chỉ từ kích thước tệp nguồn.

Nguồn lực có thể khác xa giữa:

- **Tìm kiếm:** cấu trúc đồ thị, chỉ mục đường đi, tính toán nhiều phương án trong thời gian ngắn.
- **Suy luận:** kho quy tắc, quản lý phiên bản, chuyên gia xác nhận, kiểm thử ca xung đột.
- **Học máy cổ điển:** làm sạch dữ liệu, chọn đặc trưng, thử baseline, đánh giá, phục vụ và theo dõi chất lượng.

### 5.2. Ước lượng công sức con người

Nhân lực thường là nút nghẽn ngay cả khi máy tính đủ. Ví dụ cần **hai người kiểm tra độc lập 500 nhãn**, mỗi người mất trung bình **3 phút/nhãn**:

\[
500 \times 3 \times 2 = 3.000\ \text{phút} = 50\ \text{giờ công}
\]

**50 giờ công** chưa tính đào tạo, xử lý bất đồng và xác nhận trường hợp ngoại lệ. Nếu chỉ một người gắn nhãn một lượt, công sức trực tiếp ước tính là 25 giờ, nhưng mức độ tin cậy nhãn cần được đánh giá bằng cách khác. Đây là công thức để lập dự toán, không phải định mức áp dụng cho mọi dự án.

Bảng phân công nguồn lực nên xác định rõ **vai trò và kết quả bàn giao**:

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Chủ nghiệp vụ | Chốt định nghĩa thành công, chi phí lỗi, quy tắc và điều kiện chấp nhận |
| Người quản lý dữ liệu | Xác nhận quyền truy cập, nguồn, nhãn, lịch sử thay đổi và chất lượng |
| Kỹ sư dữ liệu/ML | Xây dựng pipeline, baseline, thử nghiệm, đánh giá và theo dõi dữ liệu/mô hình |
| Kỹ sư hệ thống | Thử tải, triển khai, bảo vệ dịch vụ phụ thuộc, theo dõi độ trễ và độ tin cậy |
| Người vận hành | Xử lý cảnh báo, rà soát quy trình và cập nhật quy tắc khi thực tế thay đổi |

Ở nhóm nhỏ, một người có thể phụ trách nhiều vai trò, nhưng trách nhiệm vẫn phải được phân công. Cần tính cả **công sức sau khi đưa vào dùng**: phát hiện lỗi dữ liệu, cập nhật luật, huấn luyện lại khi dữ liệu thay đổi và trực xử lý sự cố.

### 5.3. Tính chi phí tổng thay vì chỉ chi phí huấn luyện

Tổng chi phí sở hữu có thể mô hình hóa sơ bộ:

\[
C_\text{vòng đời} =
C_\text{thu thập/nhãn}
+C_\text{xây dựng}
+C_\text{hạ tầng}
+C_\text{giám sát/bảo trì}
+C_\text{vận hành}
\]

Để so sánh phương án, phải dùng **cùng khoảng thời gian** (ví dụ 12 tháng) và các giả định tương ứng. Một mô hình huấn luyện nhanh trên laptop vẫn có thể tốn kém nếu đòi hỏi kho dữ liệu trực tuyến phức tạp và nhân sự bảo trì thường xuyên.

Trong ví dụ, ngân sách chỉ cho phép **tối đa 4 replica**. Phép tính ở mục 4 cho thấy phương án có thể vừa ngưỡng này khi đủ bốn replica và các phụ thuộc chạy bình thường. Nếu yêu cầu có cả khả năng chịu lỗi một replica trong giờ cao điểm, phải **thử giải pháp tối ưu hơn, bổ sung dự phòng hoặc thương lượng lại phạm vi/nguồn lực**.

## 6. Lập ma trận khả thi và ra quyết định

Để tránh quyết định dựa trên cảm tính, mỗi điều kiện cần có **ngưỡng**, **bằng chứng** và **người xác nhận**. Dưới đây là ma trận minh họa cho chức năng cảnh báo giao trễ; các ngưỡng về chất lượng mô hình cần được chủ nghiệp vụ chốt theo chi phí cảnh báo sai và bỏ sót.

| Trục kiểm tra | Điều kiện chấp nhận ví dụ | Bằng chứng cần có | Hiện trạng từ giả định |
| --- | --- | --- | --- |
| Dữ liệu đúng thời điểm | Mọi đặc trưng dùng khi dự đoán đều tồn tại tại t₀ | Kiểm tra lịch sử thời điểm ghi và snapshot | **Chưa xác minh** |
| Nhãn đáng tin | Định nghĩa “trễ” nhất quán, có kiểm tra mẫu nhãn | Tài liệu nhãn, mẫu đối soát | **Chưa xác minh** |
| Khả năng khái quát hóa | Mô hình vượt baseline trên tập thời gian mới, theo chỉ số nghiệp vụ | Báo cáo so sánh, ma trận lỗi theo nhóm | **Chưa thử** |
| Thời gian đáp ứng | p95 end-to-end ≤ 300 ms tại 120 req/s | Kết quả thử tải trên cấu hình dự kiến | **Chưa đo** |
| Hạ tầng | Không vượt 4 replica trong điều kiện đã chốt | Benchmark, theo dõi CPU/RAM và phụ thuộc | **Có ước lượng, chưa xác minh** |
| Nhân lực & vận hành | Có người chịu trách nhiệm dữ liệu, quy tắc, triển khai và sự cố | Phân công, kế hoạch vận hành, dự toán | **Chưa xác nhận** |

Tránh ghi “PASS” chỉ vì bảng số liệu **trông có vẻ phù hợp**. Phân loại bằng chứng theo ba mức:

- **Đã đo/đã kiểm chứng:** có kết quả, phạm vi, thời điểm và điều kiện đo rõ ràng.
- **Giả định có cơ sở:** có tính toán sơ bộ nhưng cần thử nghiệm xác nhận.
- **Chưa biết:** thiếu dữ liệu hoặc chưa có người chịu trách nhiệm; phải có hành động làm rõ.

### Ba quyết định nên dùng

1. **Khả thi (GO):** các điều kiện bắt buộc có bằng chứng đạt yêu cầu, rủi ro còn lại được chấp nhận.
2. **Khả thi có điều kiện (CONDITIONAL GO):** có phương án thực hiện và các giả định quan trọng đang chờ kiểm chứng; cần chốt mốc kiểm tra, người phụ trách và điều kiện dừng trước khi mở rộng.
3. **Chưa khả thi (NO-GO/RE-SCOPE):** thiếu dữ liệu không thể khắc phục trong phạm vi, không đạt độ trễ, hoặc chi phí vượt giới hạn; thu hẹp mục tiêu, đổi cách tiếp cận hoặc dừng phương án hiện tại.

Với số liệu giả định đã cho, kết luận hợp lý **chỉ là CONDITIONAL GO cho một thử nghiệm nhỏ**. Chưa có cơ sở tuyên bố sản phẩm hoàn chỉnh đáp ứng p95 hoặc mô hình dự đoán đủ tốt.

### Thứ tự thử nghiệm để giảm rủi ro

~~~mermaid
flowchart TD
    A["Định nghĩa đầu vào, đầu ra, thời điểm quyết định và chỉ số"] --> B{"Đầu vào có thể kiểm chứng và dùng đúng thời điểm?"}
    B -->|"Chưa"| C["Làm rõ nguồn, đo thiếu dữ liệu, xác nhận quyền và nhãn"]
    B -->|"Có"| D["Xây baseline đơn giản và kiểm tra chất lượng"]
    C --> B
    D --> E{"Có ích so với baseline/ngưỡng nghiệp vụ?"}
    E -->|"Không"| F["Thay đổi đặc trưng, cách giải hoặc thu hẹp phạm vi"]
    E -->|"Có"| G["Thử tải end-to-end với tài nguyên dự kiến"]
    F --> D
    G --> H{"Đạt độ trễ, độ tin cậy và chi phí?"}
    H -->|"Không"| I["Tối ưu, đổi chế độ xử lý hoặc đề xuất nguồn lực khác"]
    I --> G
    H -->|"Có"| J["Đánh giá vận hành và phê duyệt thử nghiệm triển khai"]
~~~

Sơ đồ mô tả vòng ra quyết định. Trong thực tế, cần **đặt giới hạn số lần thử và ngân sách thí nghiệm**; nếu một điều kiện không đạt sau mốc đã thống nhất, chuyển sang đánh giá lại phạm vi, không lặp vô hạn.

## 7. Phiếu kiểm tra tính khả thi để tái sử dụng

Có thể áp dụng mẫu sau cho một bài toán tìm kiếm, suy luận hoặc học máy:

| Mục | Câu hỏi cần điền | Ví dụ |
| --- | --- | --- |
| 1. Nhu cầu | Ai dùng kết quả, ra quyết định nào và khi nào? | Điều phối viên nhận cảnh báo ngay khi chấp nhận đơn |
| 2. Đầu ra | Kết quả và tiêu chí đúng/tốt là gì? | Điểm rủi ro trễ; đánh giá trên đơn chưa thấy |
| 3. Hướng giải | Tìm kiếm, suy luận, ML hay kết hợp? Vì sao? | ML dự báo, luật kiểm tra điều kiện, tìm đường hỗ trợ tuyến |
| 4. Đầu vào | Trường nào bắt buộc, nguồn và thời điểm có dữ liệu? | Quãng đường dự kiến và thông tin đơn tại t₀ |
| 5. Rủi ro dữ liệu | Thiếu, sai, nhiễu, lệch phân phối hoặc rò rỉ? | Nhãn trễ chưa đối soát, thời tiết chỉ có bản cập nhật sau t₀ |
| 6. Thời gian | p95/p99, thông lượng, lỗi, khung giờ kiểm chứng? | p95 ≤ 300 ms ở 120 req/s |
| 7. Nguồn lực | RAM/CPU, số máy, ngân sách, nhân sự, vận hành? | Giới hạn 4 replica; phân công quản lý dữ liệu |
| 8. Baseline | Cách giải đơn giản để so sánh là gì? | Quy tắc cảnh báo theo giờ cao điểm/quãng đường |
| 9. Bằng chứng | Đã đo gì, còn giả định gì, ai kiểm tra? | Audit dữ liệu, đo p95, so sánh trên tập đơn mới |
| 10. Quyết định | GO, CONDITIONAL GO, NO-GO và điều kiện tiếp theo? | CONDITIONAL GO cho thử nghiệm có giới hạn |

### Những lỗi thường gặp khi lập phiếu

| Lỗi | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Lấy số bản ghi làm bằng chứng đủ dữ liệu | Nhãn có thể sai, trùng lặp, thiếu lớp hiếm | Phân tích chất lượng, số mẫu hữu ích và phân bố theo nhóm |
| Dùng trường có sau t₀ | Đánh giá bị rò rỉ, triển khai không có đầu vào | Kiểm tra nguồn và timestamp của từng đặc trưng |
| Chỉ đo thời gian chạy mô hình | Bỏ qua đọc dữ liệu, hàng đợi, mạng | Đo p95 cuối-đến-cuối dưới tải |
| Cộng p95 của từng bước rồi khẳng định p95 tổng | Các phân vị không có tính cộng đơn giản | Đo độ trễ trên từng yêu cầu hoàn chỉnh |
| Tính số máy từ hiệu năng một máy khi không có tải phụ thuộc | Backend có thể nghẽn khi tăng replica | Thử tải tích hợp ở quy mô mục tiêu |
| Tính chi phí một lần chạy huấn luyện | Bỏ sót pipeline, phục vụ, giám sát, nhãn và vận hành | Lập ngân sách vòng đời |
| Chọn ML trước khi có baseline | Chưa biết mô hình có đem lại giá trị thêm không | So với quy tắc hoặc phương án đơn giản trước |

## 8. Bài tập thực hành

### Bài 1 — Đánh giá dữ liệu

Trong tình huống ở mục 2 có 24.000 đơn, 85% bản ghi đầy đủ đặc trưng dự kiến và khoảng 10% đơn trễ trong toàn tập.

a. Bao nhiêu bản ghi đầy đủ và bao nhiêu bản ghi thiếu ít nhất một đặc trưng?

b. Có thể khẳng định tập đầy đủ có 2.040 đơn trễ không? Vì sao?

c. Nếu chỉ có **giờ hoàn tất thực tế** nhưng không có thời gian dự kiến đã biết tại t₀, nên làm gì trước khi huấn luyện?

### Bài 2 — Ước lượng số replica

Một replica qua benchmark đạt 50 req/s ở mục tiêu độ trễ. Muốn sử dụng không quá 70% khả năng đó, cần bao nhiêu replica khi đỉnh đạt 120 req/s? Nếu một replica không hoạt động trong giờ cao điểm, các replica còn lại có còn đủ ngân sách tải mục tiêu không?

### Bài 3 — Đề xuất bằng chứng

Đội dự án báo cáo: “Mô hình đạt accuracy 94% trên dữ liệu lịch sử; thời gian dự đoán riêng mô hình 15 ms; vì vậy có thể triển khai ngay.” Hãy nêu ít nhất **bốn thông tin còn thiếu** trước khi chấp nhận kết luận.

### Bài 4 — Đổi cách giải

Một chức năng yêu cầu kiểm tra đơn hàng dựa trên **12 quy định nội bộ đã phê duyệt**, cần trả phản hồi trong 100 ms và hiện chưa có nhãn lịch sử. Hãy chọn hướng giải xuất phát, cho biết dữ liệu/tri thức phải kiểm tra và nêu một phép thử khả thi.

### Gợi ý tự đối chiếu

**Bài 1.** a. **20.400 bản ghi đầy đủ, 3.600 bản ghi thiếu**. b. Không thể suy ra có đúng 2.040 đơn trễ trong tập đầy đủ: tỷ lệ trễ 10% được nêu cho **toàn tập**, còn việc thiếu dữ liệu có thể liên quan đến mức độ trễ. c. Làm rõ định nghĩa nhãn, nguồn và thời điểm dữ liệu; tổ chức thu thập/bản chụp tại t₀, hoặc điều chỉnh mục tiêu/đặc trưng để chỉ dùng thông tin có trước quyết định.

**Bài 2.** Khả năng mục tiêu của một replica là **50 × 70% = 35 req/s**. Cần **ceil(120 / 35) = 4 replica**. Khi hỏng một replica, **3 × 35 = 105 req/s**, thấp hơn tải đỉnh 120 req/s; cần thiết kế dự phòng hoặc thay đổi mục tiêu/tài nguyên.

**Bài 3.** Ví dụ các thông tin còn thiếu: tỷ lệ đơn trễ và baseline; precision/recall cho lớp trễ; tách dữ liệu theo thời gian; kiểm tra rò rỉ; độ ổn định theo nhóm/khoảng thời gian; p95 end-to-end khi chịu tải; tỷ lệ lỗi; dữ liệu và hạ tầng thực tế; chi phí vận hành. **Accuracy 94%** có thể kém hơn cách luôn đoán đúng giờ nếu tỷ lệ trễ chỉ khoảng 5%, và **15 ms riêng mô hình** không đại diện toàn bộ yêu cầu.

**Bài 4.** Bắt đầu với **suy luận dựa trên luật** vì đã có quy định tường minh và chưa có nhãn cho học có giám sát. Cần kiểm tra phiên bản, các điều kiện đầu vào có sẵn, ưu tiên khi luật xung đột và hành vi khi thiếu dữ kiện. Thử trên tập ca kiểm thử gồm ca đúng luật, ca biên, dữ liệu thiếu và luật xung đột; đo **p95 end-to-end** dưới tải dự kiến so với ngưỡng 100 ms.

## Tổng kết

**Tính khả thi là một giả thuyết cần kiểm chứng bằng bằng chứng**. Ở bước mô hình hóa bài toán, hãy xác định chính xác dữ liệu/tri thức có dùng được **tại thời điểm ra quyết định** hay không, đo **độ trễ và thông lượng cuối-đến-cuối** thay vì chỉ đo thuật toán, đồng thời tính **nguồn lực cho toàn bộ vòng đời**. Với bài toán tìm kiếm, suy luận hay học máy, chỉ nên chuyển từ thử nghiệm sang triển khai khi các yêu cầu bắt buộc, phương án đối phó với rủi ro và trách nhiệm vận hành đã được kiểm chứng hoặc chấp nhận có điều kiện rõ ràng.
