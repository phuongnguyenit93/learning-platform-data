# Phân biệt mô tả hiện tượng, dự đoán và giải thích nguyên nhân

Trong phân tích dữ liệu (**Data Analytics**), cùng một bảng dữ liệu có thể phục vụ ba mục tiêu rất khác nhau: **mô tả điều đã xảy ra**, **dự đoán điều có thể xảy ra** và **ước lượng tác động do một nguyên nhân hoặc can thiệp gây ra**. Phân biệt đúng ba mục tiêu này giúp chọn dữ liệu, phương pháp, cách kiểm chứng và khuyến nghị phù hợp.

Bài học thuộc chương **Tổng quan phân tích** của học phần **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo; từ đó đưa ra khuyến nghị có căn cứ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện câu hỏi mô tả, câu hỏi dự đoán và câu hỏi nhân quả trong tình huống kinh doanh.
2. Giải thích vì sao một mối tương quan hoặc một mô hình dự đoán chính xác chưa chứng minh được quan hệ nguyên nhân – kết quả.
3. Lựa chọn đầu ra, dữ liệu, phương pháp và tiêu chí đánh giá cho từng loại câu hỏi.
4. Diễn giải chênh lệch tỷ lệ, ảnh hưởng của cơ cấu nhóm và kết quả thử nghiệm A/B mà không khẳng định quá mức bằng chứng.

## 1. Ba loại câu hỏi, ba loại kết luận

| Khía cạnh | Mô tả hiện tượng (descriptive) | Dự đoán (predictive) | Giải thích nguyên nhân (causal) |
|---|---|---|---|
| Câu hỏi trung tâm | **Điều gì đã xảy ra?** Ở đâu, khi nào, với nhóm nào? | **Điều gì có khả năng xảy ra tiếp theo?** | **Điều gì sẽ thay đổi nếu ta can thiệp?** |
| Đối tượng cần ước lượng | Số liệu quan sát được của kỳ/nhóm đã xác định | Giá trị hoặc xác suất của kết quả chưa biết | Chênh lệch giữa kết quả khi có và khi không có can thiệp |
| Đầu ra điển hình | KPI, biểu đồ xu hướng, phân khúc, tỷ lệ, phân phối | Dự báo doanh thu, xác suất đặt lịch, điểm rủi ro | Tác động tăng thêm của tính năng, chính sách, chiến dịch |
| Công cụ thường dùng | SQL, thống kê mô tả, trực quan hóa, phân tích cohort | Hồi quy, mô hình phân loại, chuỗi thời gian | Thử nghiệm A/B, thiết kế bán thực nghiệm, phương pháp nhân quả |
| Cách kiểm chứng chủ yếu | Định nghĩa chỉ số, độ đầy đủ dữ liệu, tính đối chiếu, sai số lấy mẫu | Chất lượng trên dữ liệu chưa dùng để huấn luyện; so với mốc cơ sở | Tính hợp lệ của phép so sánh, giả định nhận dạng nhân quả, độ bất định |
| Giới hạn quan trọng | Mô tả đúng biến động vẫn chưa biết vì sao biến động xảy ra | Dự đoán tốt vẫn chưa biết điều gì sẽ xảy ra nếu thay đổi chính sách | Không thể nhìn thấy đồng thời hai kết quả phản thực của cùng một đối tượng |

Một phép phân tích có thể kết hợp cả ba mục tiêu, nhưng cần ghi rõ **kết luận nào được dữ liệu hỗ trợ**. Chẳng hạn, bảng điều khiển cho biết tỷ lệ đặt lịch giảm; mô hình dự báo cho biết nhóm nào có nguy cơ không đặt lịch; thử nghiệm có kiểm soát mới giúp ước lượng việc đổi giao diện có làm tăng tỷ lệ đặt lịch hay không.

### Mẹo nhận diện nhanh

- **“Bao nhiêu, tăng giảm thế nào, nhóm nào?”** → ưu tiên mô tả.
- **“Tuần sau bao nhiêu, khách nào có khả năng...?”** → ưu tiên dự đoán.
- **“Nếu thay đổi X, kết quả Y có thay đổi vì X không?”** → cần thiết kế phân tích nhân quả.

Các từ như “ảnh hưởng”, “tác động”, “do”, “khi áp dụng” thường báo hiệu câu hỏi nhân quả. Tuy vậy, phải đọc đúng mục đích: “Các yếu tố liên quan đến việc hủy đặt lịch” có thể chỉ là phân tích tương quan, còn “Giảm phí hủy có làm giảm số lượt hủy không?” là câu hỏi về hiệu quả của can thiệp.

## 2. Một tình huống kinh doanh nhìn từ ba góc độ

Giả sử một nền tảng đặt lịch thuê thiết bị theo dõi số **phiên truy cập đủ điều kiện** và số **phiên có đặt lịch thành công**. Dữ liệu dưới đây là **minh họa giả định**, không phải số liệu thực tế của doanh nghiệp.

| Chỉ số | Tuần 1 | Tuần 2 |
|---|---:|---:|
| Phiên truy cập đủ điều kiện | 12.000 | 12.000 |
| Phiên có đặt lịch thành công | 1.200 | 960 |
| Tỷ lệ đặt lịch | 10,0% | 8,0% |

Với định nghĩa tỷ lệ đặt lịch = số phiên có đặt lịch thành công / số phiên đủ điều kiện:

- **Mô tả:** tỷ lệ giảm từ 10,0% xuống 8,0%, tức **giảm 2,0 điểm phần trăm**. Mức giảm tương đối là \((8\%-10\%)/10\%=-20\%\). Hai cách nói có ý nghĩa khác nhau: “giảm 2 điểm phần trăm” không đồng nghĩa “giảm 2%”.
- **Dự đoán:** “Với xu hướng, nguồn truy cập và mùa vụ đã biết, tỷ lệ đặt lịch tuần 3 có thể là bao nhiêu?” Để trả lời bằng con số đáng tin, cần một phương pháp dự báo và kiểm định trên những tuần trước đó. Không thể lấy riêng hai tuần rồi coi một giá trị suy đoán là dự báo đã được xác thực.
- **Nhân quả:** “Một bước xác nhận mới có làm giảm tỷ lệ đặt lịch hay không?” So sánh tuần trước/sau khi thay đổi giao diện là chưa đủ: nguồn truy cập, nhu cầu theo mùa, giá và chương trình khuyến mãi cũng có thể thay đổi đồng thời.

Ngay trong bước mô tả, cần xác nhận “phiên đủ điều kiện” được ghi nhận giống nhau ở hai tuần; các phiên bị lỗi tracking, lưu lượng bot hoặc trùng lặp có thể làm mẫu số thay đổi. Nếu cách đo thay đổi, mức giảm ghi nhận có thể là lỗi đo lường chứ chưa phải biến động hành vi.

## 3. Mô tả: đo đúng hiện tượng và kiểm tra cơ cấu

Phân tích mô tả thường bắt đầu từ các câu hỏi: tổng quy mô là bao nhiêu, chỉ số tăng giảm khi nào, biến động đến từ nhóm khách nào, có dấu hiệu bất thường hay không? Công việc quan trọng gồm:

1. **Định nghĩa đối tượng và chỉ số:** người dùng hay phiên; đơn được tạo hay đơn hoàn tất; doanh thu gộp hay ròng.
2. **Chốt phạm vi so sánh:** cùng múi giờ, thời gian, kênh, điều kiện tham gia và quy tắc loại trừ.
3. **Phân rã chỉ số:** theo khách mới/quay lại, thiết bị, kênh, khu vực hoặc cohort; kiểm tra đồng thời cả tử số và mẫu số.
4. **Đánh giá chất lượng dữ liệu:** độ đầy đủ, giá trị thiếu, bản ghi trùng, thay đổi tracking; nếu chỉ có mẫu quan sát, cân nhắc sai số lấy mẫu.
5. **Diễn giải:** mô tả điều số liệu cho thấy, tách khỏi phỏng đoán về nguyên nhân.

### Ví dụ: nghịch lý Simpson khi gộp nhóm

Giả sử một banner ưu đãi được hiển thị chủ yếu cho khách mới. Bảng sau ghi nhận **dữ liệu quan sát giả định**, chưa có phân nhóm ngẫu nhiên:

| Phân khúc | Thấy banner? | Số phiên | Đặt lịch | Tỷ lệ đặt lịch |
|---|---|---:|---:|---:|
| Khách mới | Có | 800 | 64 | 8% |
| Khách mới | Không | 200 | 12 | 6% |
| Khách quay lại | Có | 200 | 40 | 20% |
| Khách quay lại | Không | 800 | 144 | 18% |
| **Tổng** | **Có** | **1.000** | **104** | **10,4%** |
| **Tổng** | **Không** | **1.000** | **156** | **15,6%** |

Nhìn tổng thể, nhóm thấy banner có tỷ lệ đặt lịch **thấp hơn 5,2 điểm phần trăm**. Nhưng trong từng phân khúc, tỷ lệ của nhóm thấy banner lại **cao hơn 2 điểm phần trăm**. Lý do: 80% phiên của nhóm thấy banner là khách mới, trong khi nhóm không thấy banner chỉ có 20% là khách mới. Khách mới vốn có tỷ lệ đặt lịch thấp hơn khách quay lại.

Đây là ví dụ của **nghịch lý Simpson**: kết luận mô tả ở mức gộp có thể đảo chiều khi tách nhóm vì thành phần các nhóm khác nhau. Sự đảo chiều **không chứng minh** rằng banner làm tăng tỷ lệ đặt lịch 2 điểm phần trăm. Ngay cả sau khi phân nhóm khách mới/quay lại, người thấy banner có thể khác người không thấy banner ở nhu cầu, nguồn truy cập hoặc động cơ thuê.

Đoạn Python sau tái tạo đúng phép tính từ bảng:

~~~python
import pandas as pd

df = pd.DataFrame(
    [
        ("Mới", "Có", 800, 64),
        ("Mới", "Không", 200, 12),
        ("Quay lại", "Có", 200, 40),
        ("Quay lại", "Không", 800, 144),
    ],
    columns=["phan_khuc", "banner", "so_phien", "so_dat"],
)
df["ty_le"] = df["so_dat"] / df["so_phien"]

tong = df.groupby("banner")[["so_phien", "so_dat"]].sum()
tong["ty_le"] = tong["so_dat"] / tong["so_phien"]
print("Tỷ lệ khi gộp nhóm:")
print((tong["ty_le"] * 100).round(1))  # Có: 10.4; Không: 15.6

print("\nChênh lệch trong từng phân khúc (điểm phần trăm):")
for phan_khuc, nhom in df.groupby("phan_khuc"):
    ty_le = nhom.set_index("banner")["ty_le"]
    chenhlech = (ty_le["Có"] - ty_le["Không"]) * 100
    print(f"{phan_khuc}: {chenhlech:+.1f}")  # Cả hai nhóm: +2.0
~~~

**Bài học:** trước khi đặt giả thuyết về nguyên nhân, hãy kiểm tra cơ cấu mẫu, cách đo và mức độ so sánh được giữa các nhóm.

## 4. Dự đoán: dự báo kết quả chưa biết và đo sai số ngoài mẫu

Dự đoán tập trung vào **khả năng dự báo**, không mặc nhiên vào lý do khiến kết quả xảy ra. Ví dụ: “Người dùng này có xác suất đặt lịch trong bảy ngày tới là bao nhiêu?” hoặc “Tuần sau có bao nhiêu đơn thuê thành công?”.

Một bài toán dự đoán cần xác định:

- **Đơn vị dự đoán:** một người dùng, một phiên truy cập, một sản phẩm hay một tuần.
- **Mốc thời gian:** dự đoán được tạo lúc nào và cho khoảng tương lai nào; ví dụ dự đoán vào cuối ngày thứ Hai cho bảy ngày tiếp theo.
- **Biến mục tiêu:** có/không đặt lịch, số đặt lịch hoặc giá trị thuê; định nghĩa nhất quán với cách đo.
- **Đặc trưng đầu vào:** chỉ dùng thông tin **đã có tại thời điểm dự đoán** như nguồn truy cập, lịch sử đặt lịch trước đó, thiết bị hoặc mùa vụ.
- **Đường cơ sở:** dự đoán theo tỷ lệ lịch sử, dự đoán bằng giá trị kỳ trước hoặc một mô hình đơn giản; mô hình phức tạp phải chứng minh tốt hơn mốc này.

### Quy trình đánh giá phù hợp

Với dự báo theo thời gian, nên huấn luyện bằng các kỳ trước và đánh giá bằng **các kỳ sau chưa từng dùng để huấn luyện**. Chia ngẫu nhiên bản ghi có thể cho kết quả lạc quan giả tạo nếu làm rò rỉ thông tin tương lai hoặc đưa các phiên của cùng một người dùng vào cả hai tập mà không kiểm soát.

Các thước đo cần khớp với mục tiêu:

| Đầu ra cần dự đoán | Thước đo gợi ý | Điều phải kiểm tra |
|---|---|---|
| Số đơn mỗi tuần | MAE, RMSE; so với dự báo nền | Sai số có tăng mạnh trong mùa cao điểm không? |
| Xác suất đặt lịch | Log loss, Brier score, đồ thị hiệu chỉnh xác suất | Nhóm được dự đoán 20% có đặt lịch khoảng 20% hay không? |
| Xếp hạng khách có khả năng đặt | Precision/recall ở nhóm được chọn; lift so với nền | Hiệu quả tại ngưỡng mà nhóm vận hành có thể xử lý |

**Rò rỉ dữ liệu (data leakage)** là lỗi đặc biệt nguy hiểm: dùng trạng thái thanh toán sau khi đặt lịch để “dự đoán” việc đặt lịch; hoặc tính thống kê trên cả giai đoạn kiểm định rồi đưa lại vào dữ liệu huấn luyện. Chỉ số đẹp khi kiểm định như vậy không phản ánh khả năng sử dụng thực tế.

Một biến có thể giúp dự đoán rất tốt mà không phải đòn bẩy can thiệp. Ví dụ, lịch sử thuê nhiều lần thường dự báo được khả năng đặt tiếp, nhưng việc ép một tài khoản có “lịch sử thuê nhiều” không phải một hành động khả thi hay một bằng chứng rằng lịch sử đó gây ra quyết định đặt tiếp. Tương tự, **hệ số hồi quy, độ quan trọng của đặc trưng hoặc SHAP** trong mô hình dự đoán giải thích hoạt động của mô hình; chúng không tự động đo tác động nhân quả khi can thiệp vào biến.

## 5. Giải thích nguyên nhân: so sánh với điều lẽ ra đã xảy ra

Câu hỏi nhân quả yêu cầu một phép so sánh **phản thực (counterfactual)**. Nếu ký hiệu \(Y_i(1)\) là kết quả của đối tượng \(i\) khi được áp dụng can thiệp và \(Y_i(0)\) là kết quả khi không áp dụng, thì tác động cá thể là:

\[
\tau_i = Y_i(1) - Y_i(0)
\]

Không thể quan sát đồng thời cả hai trạng thái của chính đối tượng đó trong cùng một thời điểm, nên ta thường ước lượng **tác động trung bình** trên một quần thể được xác định trước:

\[
ATE = E[Y(1)-Y(0)]
\]

Để suy ra nguyên nhân, cần tạo hoặc biện minh được một nhóm đối chứng phản ánh điều sẽ xảy ra với nhóm được can thiệp nếu họ không được can thiệp.

### Vì sao so sánh thông thường chưa đủ?

Trong ví dụ banner, **phân khúc khách** ảnh hưởng đến cả khả năng thấy banner lẫn khả năng đặt lịch. Đây là **biến gây nhiễu (confounder)**. Nếu bỏ qua, chênh lệch giữa nhóm thấy và không thấy banner trộn lẫn tác động của banner với khác biệt vốn có giữa hai nhóm.

Một biểu đồ nhân quả đơn giản cho giả thuyết này:

~~~mermaid
flowchart LR
    S["Khách mới hay quay lại"] --> X["Có thấy banner"]
    S --> Y["Có đặt lịch"]
    X -. "Tác động cần kiểm chứng" .-> Y
~~~

Phân nhóm hoặc hồi quy có thể giảm nhiễu do **các biến đo được**, nhưng không đảm bảo loại bỏ nhiễu chưa quan sát. Dữ liệu “trước và sau thay đổi” còn chịu ảnh hưởng của mùa vụ, tăng giá, chiến dịch quảng cáo và thay đổi đo lường.

### Ví dụ: thiết kế thử nghiệm A/B

Để trả lời “Hiển thị banner có làm tăng xác suất đặt lịch trong bảy ngày không?”, có thể **phân ngẫu nhiên người dùng đủ điều kiện** vào hai nhóm cùng thời điểm:

- **A — đối chứng:** không hiển thị banner.
- **B — can thiệp:** được gán hiển thị banner.

Quy định trước cửa sổ đo bảy ngày, một người dùng chỉ được gán một nhóm, đo kết quả cho **toàn bộ người dùng đã được gán nhóm**, và kiểm tra sự cân bằng cùng chất lượng tracking. Bảng giả định sau minh họa kết quả:

| Kết quả sau 7 ngày | Nhóm A | Nhóm B |
|---|---:|---:|
| Người dùng được phân ngẫu nhiên | 10.000 | 10.000 |
| Người dùng đặt lịch thành công | 1.000 | 1.150 |
| Tỷ lệ đặt lịch | 10,0% | 11,5% |

Chênh lệch ước lượng là \(11,5\%-10,0\%=+1,5\) **điểm phần trăm**, tương đương tăng **15% tương đối** so với nhóm A. Với công thức xấp xỉ chuẩn cho hai tỷ lệ độc lập, khoảng tin cậy 95% của chênh lệch này xấp xỉ **[+0,64; +2,36] điểm phần trăm**. Khoảng này thể hiện độ bất định của phép ước lượng theo quy trình lấy mẫu/ngẫu nhiên hóa; không nên diễn giải là “có 95% xác suất tác động thật nằm trong khoảng” theo nghĩa xác suất hậu nghiệm.

Có thể kiểm tra phép tính bằng Python chuẩn, không cần thư viện bên ngoài:

~~~python
from math import sqrt

n_a, dat_a = 10_000, 1_000
n_b, dat_b = 10_000, 1_150

p_a = dat_a / n_a
p_b = dat_b / n_b
hieu_ung = p_b - p_a
se = sqrt(p_a * (1 - p_a) / n_a + p_b * (1 - p_b) / n_b)
can_duoi = hieu_ung - 1.96 * se
can_tren = hieu_ung + 1.96 * se

print(f"Hiệu ứng: {hieu_ung * 100:+.2f} điểm phần trăm")
print(f"Khoảng tin cậy 95%: [{can_duoi * 100:+.2f}; "
      f"{can_tren * 100:+.2f}] điểm phần trăm")
# Hiệu ứng: +1.50 điểm phần trăm
# Khoảng tin cậy 95%: [+0.64; +2.36] điểm phần trăm
~~~

Ngẫu nhiên hóa giúp làm cho hai nhóm có thể so sánh về các yếu tố gây nhiễu **trung bình theo thiết kế**. Tuy nhiên, kết luận chỉ vững khi việc phân nhóm, thu thập kết quả và phân tích hợp lệ. Cần kiểm tra, chẳng hạn: banner có thực sự được triển khai cho nhóm B; có người dùng bị đưa sang cả hai nhóm; chỉ số có bị mất dữ liệu khác nhau giữa hai nhóm; có can thiệp nào đồng thời ảnh hưởng lệch một nhóm; và việc nhiều người dùng tương tác với nhau có làm phát sinh ảnh hưởng chéo không.

Khi có người được gán nhóm B nhưng không thực sự nhìn thấy banner, phép so sánh theo **nhóm được phân ngẫu nhiên** ước lượng tác động của **việc gán can thiệp** (intention-to-treat), không nhất thiết là tác động của việc thực sự nhìn thấy banner. Cần gọi đúng đại lượng được ước lượng trước khi ra quyết định.

Nếu không thể thử nghiệm, có thể cân nhắc các thiết kế **khác biệt-trong-khác biệt (difference-in-differences)**, **hồi quy gián đoạn (regression discontinuity)**, **biến công cụ (instrumental variables)** hoặc phân tích quan sát có điều chỉnh. Mỗi cách đòi hỏi giả định riêng có thể kiểm tra hoặc phải giải thích rõ, ví dụ giả định xu hướng song song của difference-in-differences. **Không có một thao tác hồi quy đơn giản nào tự động biến tương quan thành nhân quả.**

## 6. Từ câu hỏi kinh doanh đến kế hoạch phân tích

Có thể dùng khung sau khi tiếp nhận một yêu cầu phân tích:

| Bước | Câu hỏi cần chốt | Ví dụ với nền tảng đặt lịch thuê |
|---|---|---|
| 1. Quyết định cần hỗ trợ | Ai sẽ sử dụng kết quả để quyết định điều gì? | Nhóm sản phẩm cần quyết định giữ hay bỏ banner |
| 2. Loại kết luận | Muốn mô tả, dự báo hay đo hiệu quả can thiệp? | Đo hiệu quả can thiệp |
| 3. Đối tượng và thời gian | Người dùng nào, thời điểm bắt đầu, cửa sổ quan sát? | Người dùng đủ điều kiện, theo dõi 7 ngày từ lúc phân nhóm |
| 4. Chỉ số và dữ liệu | Tử số/mẫu số, nguồn tracking, cách xử lý thiếu dữ liệu? | Tỷ lệ người dùng đặt lịch trong 7 ngày, theo nhóm được gán |
| 5. Thiết kế phân tích | Có nhóm đối chứng hợp lệ không; các giả định là gì? | Phân ngẫu nhiên theo người dùng; kiểm tra phân nhóm và dữ liệu |
| 6. Kiểm chứng và độ bất định | Đánh giá bằng gì và có thể sai ở đâu? | Chênh lệch tỷ lệ, khoảng tin cậy, chỉ số bảo vệ, kiểm tra chất lượng |
| 7. Khuyến nghị | Hành động nào được bằng chứng hiện có hỗ trợ? | Cân nhắc triển khai khi hiệu quả, chi phí và các chỉ số bảo vệ phù hợp |

Với **mô tả**, bước 5 thường là kế hoạch truy vấn, đối chiếu và phân rã KPI; bước 6 là tính toàn vẹn, tính so sánh được và độ bất định của số liệu. Với **dự đoán**, bước 5 là quy trình tạo đặc trưng, mốc thời gian huấn luyện/kiểm định và mô hình; bước 6 là sai số ngoài mẫu, hiệu chỉnh xác suất và độ ổn định theo phân khúc.

Không nhất thiết mọi yêu cầu đều cần mô hình máy học hoặc A/B. Hãy chọn phương pháp **đơn giản nhất đáp ứng đúng loại câu hỏi** và xác định trước dấu hiệu nào sẽ khiến kết luận không còn đáng tin.

## 7. Những nhầm lẫn thường gặp

| Nhận định vội | Vấn đề | Cách diễn đạt thận trọng hơn |
|---|---|---|
| “Sau khi ra banner, tỷ lệ đặt lịch tăng; banner đã làm tăng tỷ lệ.” | Biến động trước/sau có thể do tác động đồng thời khác. | “Tỷ lệ tăng sau khi ra banner; cần đối chứng để ước lượng phần do banner gây ra.” |
| “Khách thấy banner chuyển đổi thấp hơn 5,2 điểm phần trăm; banner có hại.” | Khác biệt cơ cấu khách mới/quay lại, có thể còn nhiều nhiễu. | “Chênh lệch quan sát gộp là −5,2 điểm phần trăm; chưa xác định hiệu quả nhân quả.” |
| “Mô hình có AUC cao; biến đứng đầu chắc chắn gây ra kết quả.” | Khả năng phân loại và quan hệ nhân quả là hai thuộc tính khác nhau. | “Biến có ích cho dự đoán; muốn ước lượng tác động cần thêm thiết kế nhân quả.” |
| “Giảm từ 10% xuống 8% tức giảm 2%.” | Nhầm chênh lệch tuyệt đối với tương đối. | “Giảm 2 điểm phần trăm, tương đương giảm 20% tương đối.” |
| “Mô hình dự đoán tốt trên tập huấn luyện nên dùng ngay.” | Có thể overfit hoặc rò rỉ thông tin tương lai. | “Cần kiểm tra trên dữ liệu ngoài mẫu theo đúng thời điểm dự đoán.” |
| “Thử nghiệm cho kết quả có ý nghĩa thống kê thì chắc chắn đáng triển khai.” | Ý nghĩa thống kê không tự nói lên giá trị kinh doanh hay tác dụng phụ. | “Đối chiếu độ lớn tác động, chi phí, độ bền và các chỉ số bảo vệ trước khi quyết định.” |

## 8. Tự luyện tập và đối chiếu

Dùng dữ liệu minh họa của mục 2 và mục 3 để trả lời:

1. Câu “Tỷ lệ đặt lịch tuần 2 thấp hơn tuần 1 bao nhiêu?” thuộc loại nào? Tính mức chênh lệch theo **điểm phần trăm** và mức thay đổi **tương đối**.
2. Câu “Người dùng nào có xác suất đặt lịch tuần sau cao nhất?” thuộc loại nào? Nêu một nguy cơ rò rỉ dữ liệu và một cách kiểm chứng.
3. Dựa trên bảng banner ở mục 3, có thể khẳng định banner làm giảm chuyển đổi 5,2 điểm phần trăm không? Vì sao?
4. Câu “Nếu áp dụng phí hủy mới, số lượt hủy có giảm so với việc không áp dụng không?” thuộc loại nào? Đề xuất nhóm đối chứng và một chỉ số bảo vệ.

**Tự đối chiếu**

1. **Mô tả.** Chênh lệch là \(8\%-10\%=-2\) điểm phần trăm; thay đổi tương đối là \(-20\%\). Không suy ra nguyên nhân chỉ từ phép tính này.
2. **Dự đoán.** Không dùng hành động đặt lịch hoặc trạng thái thanh toán xảy ra *sau thời điểm chấm điểm* làm đặc trưng. Kiểm tra mô hình trên kỳ thời gian sau kỳ huấn luyện và so với mô hình nền; với dự đoán xác suất, kiểm tra thêm độ hiệu chỉnh.
3. **Không.** Chênh lệch gộp \(-5,2\) điểm phần trăm là quan sát mô tả; thành phần khách trong hai nhóm khác nhau. Ngay cả khi đã tách nhóm, các biến chưa quan sát vẫn có thể gây nhiễu.
4. **Nhân quả.** Có thể ngẫu nhiên gán người dùng đủ điều kiện vào nhóm chính sách cũ và chính sách mới trong cùng kỳ, rồi đo tỷ lệ hủy theo người dùng trong cửa sổ xác định trước. Ngoài số lượt hủy, có thể theo dõi tỷ lệ đặt lịch, khiếu nại hoặc tỷ lệ khách quay lại làm **chỉ số bảo vệ**; cân nhắc ảnh hưởng đến trải nghiệm khách và tính khả thi của thử nghiệm.

## Ghi nhớ

- **Mô tả** cho biết **đã quan sát được gì**.
- **Dự đoán** cho biết **có khả năng quan sát được gì trong tương lai hoặc ở trường hợp chưa biết**.
- **Phân tích nhân quả** ước lượng **kết quả sẽ khác đi thế nào nếu can thiệp**, với một đối chứng và những giả định được nêu rõ.

Một báo cáo dữ liệu đáng tin luôn nói rõ **mục tiêu, dữ liệu, phương pháp, độ bất định và giới hạn suy luận**. Đây là nền tảng để biến câu hỏi kinh doanh thành khuyến nghị có căn cứ.
