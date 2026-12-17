# Thiết kế bài toán dự báo một bước, nhiều bước và nhiều biến

> **Học phần:** **AI_DEEP_LEARNING** — chương **Chuỗi thời gian**. Dự báo chuỗi thời gian dùng các quan sát trong quá khứ để ước lượng giá trị tương lai. Một thiết kế đúng phải xác định thời điểm phát dự báo, lượng lịch sử được phép sử dụng, số bước tương lai cần dự đoán và tập biến đầu vào/đầu ra. Bài học phân biệt dự báo một bước, nhiều bước và nhiều biến; so sánh chiến lược recursive, direct, DirRec và multi-output; xây dựng cửa sổ dữ liệu; kiểm soát leakage; chọn baseline, loss và metric; rồi triển khai ví dụ PyTorch có thể điều chỉnh cho dữ liệu cảm biến, kinh doanh, năng lượng hoặc vận hành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Định nghĩa forecast origin, lookback window, horizon, sampling interval và prediction target.
2. Phân biệt dự báo một bước với dự báo nhiều bước và xác định đúng tensor shape cho mỗi trường hợp.
3. Phân biệt univariate forecasting, multivariate input forecasting và multivariate-output forecasting.
4. So sánh recursive, direct, DirRec và multi-output/MIMO strategies.
5. Tạo sliding windows đúng thứ tự thời gian và gắn nhãn với forecast origin.
6. Phân biệt target, observed covariates, known future covariates và static features.
7. Chia train/validation/test theo thời gian hoặc rolling-origin evaluation để tránh leakage.
8. Fit scaler và các bước preprocessing chỉ trên dữ liệu train hợp lệ.
9. Chọn baseline, loss và metric phù hợp cho từng horizon và từng biến.
10. Xây dựng Dataset, DataLoader và mô hình dự báo nhiều bước bằng PyTorch.
11. Đánh giá forecast theo horizon, biến, nhóm thời gian và sai số tổng hợp.
12. Nhận diện drift, missing timestamps, outliers và các lỗi thường gặp trong thực nghiệm.

## 2. Định nghĩa bài toán dự báo

### 2.1. Chuỗi thời gian và quan sát

Một chuỗi đơn biến có thể viết:

\[
y_1,y_2,\ldots,y_t,\ldots
\]

trong đó \(y_t\) là giá trị quan sát tại thời điểm \(t\). Với dữ liệu có nhiều biến:

\[
\mathbf y_t=[y_t^{(1)},y_t^{(2)},\ldots,y_t^{(C)}]^\top
\]

với \(C\) là số biến mục tiêu hoặc số kênh quan sát.

Ví dụ:

- Năng lượng: công suất tiêu thụ, nhiệt độ, độ ẩm.
- Bán lẻ: số đơn hàng, doanh thu, lượt truy cập.
- Công nghiệp: áp suất, nhiệt độ, độ rung, tốc độ động cơ.
- Giao thông: lưu lượng, tốc độ trung bình, mật độ xe.
- Tài chính: giá, khối lượng, biến động hoặc các chỉ báo được phép dùng.

Một hàng dữ liệu thường đại diện cho một timestamp và một vector feature. Trước khi xây dựng model, cần xác định timestamp có đều nhau hay không và một quan sát biểu diễn trung bình, tổng, giá trị cuối hay snapshot tại thời điểm đó.

### 2.2. Forecast origin

**Forecast origin** là thời điểm mà hệ thống phát dự báo. Ký hiệu \(t\). Tại thời điểm này, mô hình được phép dùng dữ liệu đã có sẵn tới \(t\), sau đó dự đoán một hoặc nhiều thời điểm tương lai.

Nếu chuỗi được lấy mẫu mỗi giờ, forecast origin 10:00 có thể dùng các quan sát từ 02:00 đến 10:00 để dự báo 11:00, 12:00, 13:00. Không được dùng giá trị thực tế 11:00 khi tạo input cho dự báo đã phát ở 10:00.

Forecast origin là mốc quan trọng nhất để xác định một feature có hợp lệ hay gây leakage.

### 2.3. Lookback window

Lookback window là số bước lịch sử được đưa vào mô hình. Ký hiệu \(L\):

\[
X_t=[\mathbf y_{t-L+1},\ldots,\mathbf y_t].
\]

Nếu dữ liệu theo giờ và \(L=24\), mô hình nhận 24 quan sát gần nhất, tương ứng một ngày lịch sử. Nếu dữ liệu theo ngày và \(L=30\), mô hình nhận 30 ngày gần nhất.

Lookback dài có thể cung cấp chu kỳ hoặc xu hướng dài hơn nhưng:
- tăng input size và memory;
- làm mô hình khó học nếu nhiều bước không hữu ích;
- tăng nguy cơ đưa dữ liệu cũ không còn đại diện;
- yêu cầu lịch sử dài hơn cho mọi mẫu.

Không mặc định lookback càng dài càng tốt. Chọn bằng validation theo thời gian và kiến thức domain.

### 2.4. Forecast horizon

Horizon là số bước tương lai cần dự báo. Ký hiệu \(H\):

\[
Y_t=[\mathbf y_{t+1},\ldots,\mathbf y_{t+H}].
\]

- \(H=1\): dự báo một bước.
- \(H>1\): dự báo nhiều bước.

Với dữ liệu theo giờ, \(H=24\) là dự báo 24 giờ tiếp theo. Với dữ liệu theo ngày, \(H=7\) là dự báo một tuần tiếp theo.

Horizon phải được hiểu theo sampling interval. Dự báo 24 bước của chuỗi theo phút khác hoàn toàn 24 bước của chuỗi theo ngày.

### 2.5. Sampling interval và timestamp

Nếu dữ liệu được lấy mẫu mỗi \(\Delta t\), chỉ số bước \(k\) tương ứng thời gian \(k\Delta t\) sau forecast origin. Cần kiểm tra:
- timestamp có đều không;
- timezone và daylight saving có được xử lý không;
- có timestamp trùng hoặc bị thiếu không;
- dữ liệu được aggregate theo bucket nào;
- timestamp gắn với đầu hay cuối khoảng đo.

Nếu timestamp không đều, không thể mặc định một bước luôn tương ứng một khoảng thời gian cố định. Có thể resample về lưới thời gian, thêm delta-time hoặc dùng mô hình hỗ trợ thời gian không đều.

### 2.6. Ví dụ xác định cửa sổ

Giả sử chuỗi theo giờ, lookback \(L=4\), horizon \(H=2\). Tại forecast origin \(t=4\):

~~~text
Lịch sử input:   y1  y2  y3  y4
Tương lai target:            y5  y6
                  <--- L=4 ---> <H=2>
~~~

Mẫu tiếp theo có origin \(t=5\):

~~~text
Input:  y2  y3  y4  y5
Target:             y6  y7
~~~

Các cửa sổ chồng lắp là bình thường. Tuy nhiên, khi chia tập, phải bảo đảm quy trình đánh giá phản ánh tình huống triển khai và không để dữ liệu tương lai lọt vào preprocessing hoặc model selection.

## 3. Dự báo một bước (one-step forecasting)

### 3.1. Định nghĩa

Dự báo một bước ước lượng giá trị ở thời điểm kế tiếp:

\[
\hat y_{t+1}=f_\theta(y_{t-L+1},\ldots,y_t).
\]

Với đầu vào nhiều biến:

\[
\hat{\mathbf y}_{t+1}
=f_\theta(\mathbf y_{t-L+1},\ldots,\mathbf y_t).
\]

Mục tiêu có thể là một biến duy nhất hoặc vector nhiều biến tại bước kế tiếp. Vì vậy, “one-step” mô tả horizon chứ không nói số lượng biến đầu ra.

### 3.2. Khi nào dùng?

- Cập nhật dự báo sau mỗi lần có quan sát mới.
- Dự báo tải hệ thống ở bước kế tiếp.
- Dự báo nhiệt độ hoặc nhu cầu của giờ tiếp theo.
- Dự báo một giá trị cảm biến để phát hiện sai lệch.

One-step thường dễ xây dựng baseline và dễ kiểm tra shape. Tuy nhiên, nếu sản phẩm cần kế hoạch cho nhiều giờ/ngày tương lai, đánh giá one-step riêng là chưa đủ.

### 3.3. Huấn luyện và inference

Khi huấn luyện, mỗi cửa sổ lịch sử tạo một target kế tiếp. Tại inference, mô hình nhận lookback gần nhất và trả về một giá trị hoặc vector tại bước kế tiếp.

Nếu mỗi lần có quan sát mới, hệ thống dịch cửa sổ một bước và dự báo lại. Trong thiết lập này, dự báo ở origin mới có thể dùng quan sát thực tế vừa đến.

### 3.4. One-step không đồng nghĩa với teacher forcing trong mọi trường hợp

Teacher forcing là cách đưa giá trị target thật của bước trước vào decoder khi huấn luyện chuỗi autoregressive. Với một mô hình one-step độc lập, không cần decoder nhiều bước hay teacher forcing. Không nên dùng thuật ngữ này cho mọi mô hình dự báo chỉ vì input chứa lịch sử quan sát thật.

## 4. Dự báo nhiều bước (multi-step forecasting)

Dự báo nhiều bước tạo một vector hoặc ma trận dự báo cho nhiều thời điểm sau forecast origin:

\[
\hat Y_t=
[\hat{\mathbf y}_{t+1},\ldots,\hat{\mathbf y}_{t+H}].
\]

Có nhiều chiến lược xây dựng dự báo nhiều bước. Chúng khác nhau ở cách sử dụng dự báo trước đó, số lượng model/head và cách học sai số tích lũy.

### 4.1. Recursive / iterative forecasting

Mô hình được huấn luyện dự báo một bước. Khi cần nhiều bước, dùng dự báo vừa tạo làm input cho lần tiếp theo:

\[
\hat y_{t+1}=f_\theta(X_t),
\]

\[
\hat y_{t+2}=f_\theta(y_{t-L+2},\ldots,y_t,\hat y_{t+1}),
\]

và tiếp tục cho tới \(t+H\).

**Ưu điểm:**
- chỉ cần một model one-step;
- tái sử dụng được baseline hoặc model hiện có;
- không cần output head có kích thước H.

**Hạn chế:**
- sai số bước trước được đưa vào bước sau;
- dự báo xa có thể lệch mạnh;
- phân phối input tại inference khác train nếu train chỉ dùng giá trị thật;
- phải chạy model lặp H lần.

Ví dụ: nếu dự báo nhu cầu ngày mai thấp hơn thực tế, dự báo ngày kế tiếp dựa trên giá trị thấp đó có thể tiếp tục bị lệch.

### 4.2. Direct forecasting

Huấn luyện một mô hình riêng cho mỗi horizon:

\[
\hat y_{t+h}=f_{\theta_h}(X_t),
\qquad h=1,\ldots,H.
\]

Mỗi model học trực tiếp target ở horizon tương ứng. Ví dụ model h=1 dự báo một bước, model h=24 dự báo 24 bước.

**Ưu điểm:**
- không truyền sai số dự báo trước sang bước sau;
- từng horizon có thể học đặc trưng riêng;
- inference có thể chạy song song các model/horizon.

**Hạn chế:**
- cần nhiều model hoặc nhiều head;
- tốn tài nguyên huấn luyện và lưu trữ;
- các horizon có thể không nhất quán với nhau;
- mỗi model có thể có lượng dữ liệu hữu ích khác nhau.

Nếu cần hàng trăm horizon, huấn luyện riêng từng model có thể không thực tế.

### 4.3. DirRec (Direct-Recursive)

DirRec kết hợp direct và recursive. Ở bước \(h\), mô hình có thể nhận lịch sử cùng các dự báo trước đó:

\[
\hat y_{t+h}
=f_{\theta_h}(X_t,\hat y_{t+1},\ldots,\hat y_{t+h-1}).
\]

Mỗi horizon có model riêng, nhưng đầu vào có thể chứa dự báo trước. Cách này cho phép model ở bước sau tận dụng chuỗi dự báo đã tạo, đồng thời học riêng cho từng horizon.

Tradeoff:
- nhiều model hơn recursive;
- vẫn có thể tích lũy lỗi do dùng dự báo trước;
- cần huấn luyện với input mô phỏng đúng điều kiện inference để giảm exposure bias.

### 4.4. Multi-output / MIMO forecasting

Một mô hình dự đoán trực tiếp toàn bộ horizon:

\[
\hat Y_t=f_\theta(X_t),
\qquad
\hat Y_t\in\mathbb R^H
\]

với bài toán đơn biến; hoặc \(\mathbb R^{H\times C}\) với đầu ra nhiều biến.

**Ưu điểm:**
- một lần forward tạo toàn bộ horizon;
- không cần feed dự báo vào lại input;
- có thể học phụ thuộc giữa các bước tương lai;
- dễ tối ưu loss tổng hợp cho toàn horizon.

**Hạn chế:**
- output head lớn hơn khi H và C lớn;
- một loss tổng có thể bị horizon gần chi phối;
- mô hình phải học nhiều bước cùng lúc;
- cần xử lý trường hợp horizon hoặc target availability thay đổi.

MIMO thường là baseline tốt khi sản phẩm yêu cầu dự báo cố định H bước.

### 4.5. Encoder-decoder autoregressive

Một kiến trúc sequence-to-sequence có encoder đọc lịch sử và decoder sinh từng bước tương lai:

~~~text
Lịch sử y(t-L+1)...y(t)
          |
        Encoder
          |
     context/state
          |
        Decoder
          |
 yhat(t+1) -> yhat(t+2) -> ... -> yhat(t+H)
~~~

Decoder có thể dùng:
- target thật của bước trước trong training (teacher forcing);
- dự báo của chính nó ở inference;
- scheduled sampling hoặc chiến lược khác để giảm chênh lệch train/inference.

Teacher forcing giúp training ổn định hơn nhưng tạo exposure bias: khi inference, decoder phải xử lý các dự báo trước có thể sai. Cần đánh giá theo cách autoregressive thật sự được triển khai.

### 4.6. So sánh chiến lược nhiều bước

| Chiến lược | Số model/head | Dùng dự báo trước làm input? | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- | --- |
| Recursive | Một model one-step | Có | Đơn giản, tái sử dụng model | Sai số tích lũy |
| Direct | Một model cho mỗi horizon hoặc head riêng | Không | Học riêng từng horizon | Nhiều model, thiếu nhất quán |
| DirRec | Thường một model mỗi horizon | Có | Kết hợp horizon-specific và lịch sử dự báo | Vẫn tích lũy sai số, phức tạp |
| MIMO | Một model, output H bước | Không | Dự báo đồng thời, học phụ thuộc horizon | Output lớn, loss cần cân bằng |
| Encoder-decoder autoregressive | Encoder + decoder | Thường có | Biểu diễn chuỗi tương lai linh hoạt | Exposure bias và inference tuần tự |

Không có chiến lược tốt nhất cho mọi bài toán. Cần so sánh trên cùng forecast origins, cùng horizon và cùng tập dữ liệu đánh giá.

## 5. Dự báo đơn biến và đa biến

### 5.1. Univariate forecasting

Univariate forecasting dùng lịch sử của một biến để dự đoán chính biến đó:

\[
[y_{t-L+1},\ldots,y_t]
\rightarrow
[y_{t+1},\ldots,y_{t+H}].
\]

Input có thể có shape [B,L,1], output [B,H,1] hoặc [B,H]. Ví dụ dự báo doanh thu từ lịch sử doanh thu.

Ưu điểm là pipeline đơn giản và dễ diễn giải. Hạn chế là không tận dụng tín hiệu từ biến liên quan như giá, khuyến mãi, nhiệt độ hoặc lịch nghỉ.

### 5.2. Multivariate input, univariate output

Mô hình dùng nhiều biến đầu vào nhưng chỉ dự báo một biến:

\[
X_t\in\mathbb R^{L\times C}
\rightarrow
\hat Y_t\in\mathbb R^H.
\]

Ví dụ dùng nhiệt độ, độ ẩm, lịch ngày và mức tiêu thụ trước đó để dự báo công suất điện.

Đây là thiết lập phổ biến trong vận hành. Phải xác định biến nào có sẵn tại forecast origin và biến nào có thể biết trước cho tương lai.

### 5.3. Multivariate input, multivariate output

Mô hình dùng lịch sử của C biến và dự báo C biến trong H bước:

\[
X_t\in\mathbb R^{L\times C}
\rightarrow
\hat Y_t\in\mathbb R^{H\times C}.
\]

Ví dụ dự báo đồng thời nhiệt độ, áp suất và độ rung của máy trong 12 bước tiếp theo.

Đầu ra nhiều biến có thể tận dụng tương quan giữa các mục tiêu, nhưng cũng làm bài toán khó hơn:
- các biến có đơn vị và thang đo khác nhau;
- missingness có thể khác nhau theo biến;
- một biến dễ dự báo có thể chi phối loss;
- forecast errors có thể có mức độ quan trọng khác nhau theo domain.

### 5.4. Phân biệt số biến đầu vào và số biến mục tiêu

Không phải mọi input feature đều cần được dự báo. Ví dụ:
- target: doanh thu;
- observed covariate: lượt truy cập đã đo tới hiện tại;
- known future covariate: ngày trong tuần, lịch khuyến mãi đã lên kế hoạch;
- static feature: khu vực cửa hàng hoặc loại máy.

Cần xác định rõ biến nào nằm trong \(X\), biến nào nằm trong \(Y\), biến nào được biết trước trong tương lai. Không gọi toàn bộ feature là “target multivariate” nếu chỉ một biến cần dự báo.

### 5.5. Shape conventions

Với batch size B, lookback L, horizon H và C biến:

| Tensor | Shape thường dùng | Ý nghĩa |
| --- | --- | --- |
| Input history | [B,L,C] | L bước lịch sử, C biến |
| One-step target đơn biến | [B,1] hoặc [B,1,1] | Một giá trị tại bước kế |
| One-step target đa biến | [B,C] hoặc [B,1,C] | C giá trị tại bước kế |
| Multi-step target đơn biến | [B,H] hoặc [B,H,1] | H bước một biến |
| Multi-step target đa biến | [B,H,C] | H bước, C biến |
| MIMO prediction | [B,H,C] | Dự báo đồng thời toàn horizon |

Chọn một convention và giữ nhất quán từ Dataset tới loss, metric và model. Tránh squeeze tùy tiện làm mất batch dimension khi B=1.

## 6. Covariates: biến quan sát, biến biết trước và biến tĩnh

### 6.1. Observed historical covariates

Đây là biến chỉ quan sát được đến forecast origin, ví dụ:
- nhiệt độ đo thực tế;
- lượng truy cập đã xảy ra;
- áp suất cảm biến;
- giá bán đã ghi nhận.

Chúng có thể làm input lịch sử. Giá trị tương lai chưa biết không được đưa vào input như thể đã quan sát.

### 6.2. Known future covariates

Một số feature tương lai có thể biết trước tại forecast origin:
- giờ trong ngày;
- thứ trong tuần;
- ngày lễ đã được công bố;
- lịch ca làm;
- kế hoạch bảo trì;
- chương trình khuyến mãi đã lên lịch.

Có thể đưa các feature này vào mô hình cho từng horizon. Tuy nhiên, kế hoạch có thể thay đổi; chỉ dùng phiên bản kế hoạch thực sự có sẵn tại thời điểm dự báo, không dùng dữ liệu kế hoạch được cập nhật sau đó.

### 6.3. Unknown future covariates

Ví dụ:
- nhiệt độ thực tế ngày mai;
- lượng truy cập ngày mai;
- giá thị trường chưa được công bố;
- trạng thái cảm biến trong tương lai.

Các biến này không thể được sử dụng như known future inputs. Có thể:
- dự báo chúng bằng model khác;
- dùng kịch bản hoặc dự báo ngoại sinh có sẵn tại origin;
- bỏ qua;
- xây dựng mô hình joint forecast nhiều biến.

Nếu dùng dự báo thời tiết từ một dịch vụ bên ngoài, phải dùng phiên bản forecast đã phát tại forecast origin, không dùng weather observation tương lai đã biết sau sự kiện.

### 6.4. Static covariates

Static features không thay đổi theo thời gian hoặc thay đổi rất chậm, ví dụ:
- vị trí cửa hàng;
- loại thiết bị;
- công suất danh định;
- nhóm sản phẩm.

Có thể embedding hoặc concatenate chúng với representation của chuỗi. Nếu static feature mã hóa ID người dùng/thiết bị, cần kiểm tra mục tiêu generalization và nguy cơ model ghi nhớ identity.

### 6.5. Ví dụ phân loại biến

| Biến | Loại | Có dùng cho forecast origin tương lai? |
| --- | --- | --- |
| Nhiệt độ đo lúc 10:00 | Observed historical | Có trong input nếu đã có lúc 10:00 |
| Nhiệt độ thực tế lúc 11:00 | Unknown future | Không |
| Thứ trong tuần lúc 11:00 | Known future | Có |
| Lịch bảo trì đã xác nhận cho 11:00 | Known future | Có nếu version lịch đã biết tại 10:00 |
| ID khu vực | Static | Có |
| Doanh thu lúc 11:00 | Target tương lai | Không đưa vào input |

## 7. Tạo sliding windows

### 7.1. Công thức cửa sổ

Với chuỗi có N timestamp, lookback L, horizon H và stride S, mỗi mẫu có origin \(t\):

\[
X_t=[x_{t-L+1},\ldots,x_t],
\]

\[
Y_t=[y_{t+1},\ldots,y_{t+H}].
\]

Origin hợp lệ phải bảo đảm:
- \(t-L+1\ge 0\);
- \(t+H\le N-1\).

Stride là khoảng cách giữa hai forecast origins liên tiếp. Stride=1 tạo nhiều mẫu chồng lắp; stride lớn hơn giảm số mẫu và giảm mức chồng lắp.

### 7.2. Ví dụ

Giả sử N=10, L=4, H=2, stride=1. Các origin hợp lệ từ index 3 đến 7:

| Origin | Input indices | Target indices |
| ---: | --- | --- |
| 3 | 0,1,2,3 | 4,5 |
| 4 | 1,2,3,4 | 5,6 |
| 5 | 2,3,4,5 | 6,7 |
| 6 | 3,4,5,6 | 7,8 |
| 7 | 4,5,6,7 | 8,9 |

Các target của những mẫu khác nhau có thể trùng nhau. Điều này không sai trong training, nhưng khi đánh giá phải xác định rõ mỗi forecast origin có ý nghĩa gì và tránh coi các cửa sổ chồng lắp là các mẫu độc lập hoàn toàn khi ước lượng uncertainty.

### 7.3. Tạo cửa sổ bằng NumPy

~~~python
import numpy as np


def make_windows(values, lookback, horizon, stride=1):
    values = np.asarray(values, dtype=np.float32)

    if values.ndim == 1:
        values = values[:, None]

    if lookback <= 0 or horizon <= 0 or stride <= 0:
        raise ValueError("lookback, horizon and stride must be positive")

    n_steps, n_features = values.shape
    max_origin = n_steps - horizon - 1

    if max_origin < lookback - 1:
        raise ValueError("not enough observations for one window")

    origins = range(lookback - 1, max_origin + 1, stride)

    xs, ys = [], []
    for origin in origins:
        x = values[origin - lookback + 1 : origin + 1]
        y = values[origin + 1 : origin + horizon + 1]

        xs.append(x)
        ys.append(y)

    return (
        np.stack(xs),  # [samples, lookback, features]
        np.stack(ys),  # [samples, horizon, features]
    )


series = np.arange(20, dtype=np.float32)
X, Y = make_windows(series, lookback=5, horizon=3)

print(X.shape)  # [13, 5, 1]
print(Y.shape)  # [13, 3, 1]
~~~

Hàm giả định chuỗi đã được sắp xếp theo thời gian và không có timestamp bị thiếu. Với dữ liệu nhiều series độc lập, phải tạo windows riêng trong từng series; không nối cuối series A với đầu series B.

### 7.4. Cửa sổ qua ranh giới split

Cách đơn giản là chia raw timeline thành train/validation/test rồi chỉ tạo target nằm trọn trong từng đoạn. Tuy nhiên, trong rolling evaluation, forecast origin thuộc validation có thể hợp lệ dùng lịch sử train trước đó vì những quan sát đó đã có sẵn tại thời điểm dự báo.

Điều quan trọng là:
- không dùng target tương lai để fit model/scaler;
- input tại origin chỉ chứa quan sát có sẵn;
- không để target của train vượt qua cutoff vào validation;
- định nghĩa rõ liệu validation/test có được dùng các quan sát thực tế mới nhất làm context cho origin kế tiếp hay không.

Nếu mục tiêu là dự báo nhiều lần theo thời gian, sau khi target thực tế đã xảy ra, nó có thể trở thành lịch sử cho forecast origin tiếp theo. Đây là rolling/online evaluation hợp lệ nếu mô phỏng đúng thời điểm hệ thống nhận dữ liệu.

## 8. Chia tập và ngăn data leakage

### 8.1. Không random split các cửa sổ chồng lắp

Random split từng sliding window thường không phù hợp cho time series. Hai mẫu liên tiếp chia sẻ phần lớn input và target. Một mẫu ở train có thể chứa timestamp gần như giống mẫu test, tạo kết quả quá lạc quan.

Nên chia theo timeline trước khi tạo mẫu hoặc định nghĩa split theo forecast origin và target range. Không shuffle toàn bộ dữ liệu thời gian rồi mới chia như dữ liệu IID thông thường.

### 8.2. Temporal holdout

Ví dụ:
- train: các timestamp tới hết tháng 8;
- validation: tháng 9;
- test: tháng 10.

Khi tạo mẫu validation, input có thể dùng lịch sử cuối train nếu đó là lịch sử có sẵn tại forecast origin đầu tiên của validation. Nhưng target validation phải nằm trong khoảng validation. Với test, model và preprocessing đã được khóa trước khi đánh giá.

### 8.3. Rolling-origin evaluation

Rolling-origin evaluation lặp lại đánh giá tại nhiều forecast origins:

~~~text
Fold 1: train ----------- | validation
Fold 2: train ---------------- | validation
Fold 3: train --------------------- | validation
                         thời gian ->
~~~

Có thể dùng expanding window (tập train tăng dần) hoặc sliding window (giữ độ dài train cố định). Rolling-origin phù hợp khi cần biết model ổn định qua nhiều giai đoạn, thay vì chỉ tốt tại một cutoff.

Nếu mỗi origin tạo H target, các horizon có thể chồng lắp giữa các origin. Điều đó phản ánh cách sử dụng thực tế nhưng các sai số không độc lập; khi tính confidence interval hoặc so sánh model, cần cân nhắc dependence theo thời gian.

### 8.4. Global split và panel data

Nếu dữ liệu gồm nhiều entity (cửa hàng, máy, người dùng), cần chọn mục tiêu:
- dự báo tương lai của các entity đã thấy;
- dự báo cho entity mới;
- dự báo tương lai ở khu vực/thiết bị mới.

Với mục tiêu thứ nhất, có thể split theo thời gian trên từng entity. Với mục tiêu entity mới, cần group holdout theo entity. Không để các bản ghi cùng entity hoặc cùng nguồn bị rò rỉ qua split ngoài ý muốn.

### 8.5. Fit preprocessing trên train

Các phép biến đổi học tham số từ dữ liệu như:
- mean/std normalization;
- min-max scaling;
- imputation statistics;
- feature selection;
- PCA;
- target encoding;

phải fit trên phần train được phép dùng trong fold. Sau đó dùng cùng tham số để transform validation/test.

Không fit scaler trên toàn bộ chuỗi trước khi split. Dù scaler không dùng nhãn, thống kê từ tương lai vẫn tiết lộ phân phối test và làm thay đổi protocol đánh giá.

### 8.6. Leakage từ feature tương lai

Ví dụ leakage:
- dùng doanh thu ngày t+1 để dự báo doanh thu t+1;
- dùng rolling mean có chứa giá trị target hiện tại/tương lai;
- dùng centered rolling window cho feature tại origin;
- dùng weather observation tương lai thay vì forecast đã phát tại origin;
- dùng kế hoạch đã cập nhật sau forecast origin;
- normalize bằng toàn bộ timeline;
- tạo lag sai dấu, khiến shift(-1) lọt vào input.

Mọi feature phải trả lời được câu hỏi: “Giá trị này có thực sự biết tại thời điểm phát dự báo không?”

## 9. Baseline cho dự báo chuỗi thời gian

Trước khi dùng mạng nơ-ron, cần xây dựng baseline. Nếu model phức tạp không vượt baseline phù hợp, hãy kiểm tra dữ liệu và protocol trước khi tăng độ sâu.

### 9.1. Naive forecast

Dự báo bước tiếp theo bằng giá trị cuối cùng:

\[
\hat y_{t+h}=y_t.
\]

Với nhiều bước, naive giữ nguyên giá trị cuối cho toàn horizon. Baseline này hữu ích cho chuỗi có tính persistence cao.

### 9.2. Seasonal naive

Dự báo bằng giá trị ở cùng mùa trước đó:

\[
\hat y_{t+h}=y_{t+h-m\cdot q},
\]

với chu kỳ mùa vụ m và \(q=\lceil h/m\rceil\), để chỉ số bên phải không vượt forecast origin t. Ví dụ chuỗi theo giờ có chu kỳ ngày m=24; các horizon trong 24 giờ đầu dùng giá trị cùng giờ của ngày trước, nếu dữ liệu đó đã có.

Seasonal naive thường là baseline mạnh khi chuỗi có seasonality ổn định.

### 9.3. Moving average

Dự báo bằng trung bình một cửa sổ lịch sử:

\[
\hat y_{t+1}=
\frac{1}{K}\sum_{j=0}^{K-1}y_{t-j}.
\]

Có thể mở rộng giữ forecast bằng cùng giá trị trung bình cho nhiều bước. Baseline này làm mượt noise nhưng phản ứng chậm khi có trend hoặc điểm đổi chế độ.

### 9.4. Drift baseline

Dự báo tiếp tục xu hướng tuyến tính giữa điểm đầu và cuối của lịch sử:

\[
\hat y_{t+h}=y_t+
h\frac{y_t-y_{t-L+1}}{L-1}.
\]

Drift baseline hữu ích khi chuỗi có xu hướng gần tuyến tính trong cửa sổ. Cần kiểm tra độ nhạy với outliers ở hai đầu.

### 9.5. Baseline tuyến tính và mô hình thống kê

Có thể so với:
- linear regression trên lag features;
- autoregressive model;
- exponential smoothing;
- ARIMA/SARIMA;
- regression với calendar/known-future covariates.

Baseline phải được tune trên validation bằng cùng protocol. Không so neural model đã tune kỹ với baseline mặc định quá yếu rồi kết luận kiến trúc sâu vượt trội.

## 10. Scaling, missing values và outliers

### 10.1. Standardization

Với từng feature \(c\):

\[
z_t^{(c)}=
\frac{x_t^{(c)}-\mu_c}{\sigma_c+\epsilon}.
\]

Mean và standard deviation phải fit trên train. Với multi-entity data, có thể:
- dùng scaler global;
- scaler riêng theo entity nếu đủ lịch sử và triển khai cho phép;
- robust scaler dựa trên median/IQR.

Chọn cách phù hợp với mục tiêu generalization. Scaler riêng theo entity không khả dụng cho entity mới nếu không có đủ dữ liệu fit.

### 10.2. Min-max scaling

\[
x'=\frac{x-x_{\min}}{x_{\max}-x_{\min}}.
\]

Min-max có thể hữu ích khi model nhạy với range, nhưng outlier trong train có thể nén phần lớn dữ liệu vào khoảng hẹp. Giá trị validation/test có thể nằm ngoài [0,1]; không nên clip tự động nếu việc clip che mất mức vượt range có ý nghĩa.

### 10.3. Scale target và inverse transform

Nếu target được scale, metric cần được báo trên đơn vị gốc khi mục tiêu sản phẩm cần hiểu theo đơn vị thật. Quy trình:
1. fit target scaler trên train;
2. transform target train;
3. train model trên scale đã chuẩn hóa;
4. inverse-transform prediction và reference;
5. tính MAE/RMSE trên đơn vị gốc.

Nếu các biến có scale khác nhau, loss trên standardized values giúp cân bằng hơn, nhưng metric business có thể cần weighting riêng theo biến.

### 10.4. Missing timestamps và missing values

Hai loại thiếu khác nhau:
- **Missing timestamp:** không có bản ghi cho một khoảng thời gian.
- **Missing value:** timestamp có nhưng một feature không được đo.

Có thể:
- resample về grid cố định;
- impute bằng forward fill/interpolation/model;
- thêm missingness indicator;
- dùng mask;
- loại mẫu nếu thiếu quá nhiều theo policy.

Forward fill có thể hợp lệ cho trạng thái tồn tại lâu nhưng gây sai với biến thay đổi nhanh. Interpolation dùng điểm sau có thể gây leakage nếu dùng trong online forecast; cần chỉ dùng dữ liệu có sẵn tại origin hoặc đánh giá offline theo đúng thông tin khả dụng.

### 10.5. Outliers

Outlier có thể là:
- lỗi cảm biến;
- sự kiện thực như spike nhu cầu;
- thay đổi chế độ;
- lỗi nhập liệu.

Không xóa outlier chỉ vì giá trị lớn. Cần phân biệt lỗi dữ liệu với sự kiện thực. Robust loss (Huber), robust scaling hoặc capping có thể được cân nhắc, nhưng mọi ngưỡng/cấu hình phải fit trên train và được kiểm tra trên validation.

## 11. Loss functions cho forecasting

### 11.1. Mean Absolute Error

\[
MAE=\frac{1}{N}\sum_{i=1}^{N}|y_i-\hat y_i|.
\]

MAE dễ diễn giải theo đơn vị target và ít nhạy với outlier hơn RMSE. Nó tối ưu median có điều kiện trong một số giả định.

### 11.2. Mean Squared Error và RMSE

\[
MSE=\frac{1}{N}\sum_{i=1}^{N}(y_i-\hat y_i)^2,
\]

\[
RMSE=\sqrt{MSE}.
\]

MSE phạt sai số lớn mạnh hơn MAE. RMSE cùng đơn vị với target và hữu ích khi sai số lớn cần bị phạt nhiều. Outlier có thể chi phối metric.

### 11.3. Huber loss

Huber loss kết hợp bình phương sai số nhỏ và trị tuyệt đối sai số lớn:

\[
L_\delta(e)=
\begin{cases}
\frac12e^2,&|e|\le\delta\\
\delta(|e|-\frac12\delta),&|e|>\delta.
\end{cases}
\]

Huber có thể ổn định hơn MSE khi có outlier, đồng thời mượt quanh 0 hơn MAE. Tham số delta cần cân nhắc theo scale target.

### 11.4. MAPE và sMAPE

MAPE:

\[
MAPE=\frac{100}{N}\sum_i
\left|\frac{y_i-\hat y_i}{y_i}\right|.
\]

MAPE không ổn định khi \(y_i=0\) hoặc gần 0 và có thể phóng đại lỗi. Không nên dùng nó một mình cho chuỗi có nhiều giá trị zero.

sMAPE có nhiều convention khác nhau; một dạng phổ biến:

\[
sMAPE=\frac{100}{N}\sum_i
\frac{2|y_i-\hat y_i|}
{|y_i|+|\hat y_i|+\epsilon}.
\]

Cần công bố đúng công thức. sMAPE vẫn cần diễn giải cẩn thận khi cả actual và forecast gần zero.

### 11.5. MASE

Mean Absolute Scaled Error so sánh MAE của model với sai số naive trên train:

\[
MASE=
\frac{\operatorname{mean}(|y-\hat y|)}
{\operatorname{mean}(|y_t-y_{t-m}|)_{\mathrm{train}}}.
\]

Với chuỗi không mùa vụ thường dùng m=1; với chuỗi mùa vụ dùng seasonal period phù hợp. MASE dưới 1 nghĩa là lỗi nhỏ hơn baseline naive/seasonal naive tương ứng theo scale đã chọn. Nếu denominator bằng 0, cần xử lý riêng.

### 11.6. Loss cho nhiều horizon và nhiều biến

Với prediction \(\hat Y\in\mathbb R^{B\times H\times C}\), loss có thể lấy trung bình trên batch, horizon và feature:

\[
\mathcal L=
\frac{1}{BHC}
\sum_{b=1}^{B}\sum_{h=1}^{H}\sum_{c=1}^{C}
\ell(y_{b,h,c},\hat y_{b,h,c}).
\]

Nhưng trung bình đều không phải lúc nào cũng phù hợp. Có thể đặt trọng số:
- horizon gần và xa khác nhau;
- biến có mức quan trọng khác nhau;
- bước thời gian quan trọng hơn;
- mask cho target bị thiếu.

Ví dụ:

\[
\mathcal L=
\frac{\sum_{b,h,c}m_{b,h,c}w_hw_c
\ell(y_{b,h,c},\hat y_{b,h,c})}
{\sum_{b,h,c}m_{b,h,c}w_hw_c},
\]

trong đó m là mask hợp lệ và \(w_h,w_c\) là trọng số.

Trọng số phải được chọn theo mục tiêu sản phẩm hoặc validation, không dùng test để tune.

## 12. Đánh giá theo horizon và biến

### 12.1. Không chỉ báo một con số tổng

Với horizon H, nên báo metric theo từng bước:

| Horizon | MAE | RMSE |
| ---: | ---: | ---: |
| 1 | ... | ... |
| 2 | ... | ... |
| ... | ... | ... |
| H | ... | ... |

Sai số thường tăng theo horizon nhưng không bắt buộc đơn điệu; mùa vụ hoặc chu kỳ có thể khiến một số bước xa dễ dự báo hơn bước giữa.

### 12.2. Metric theo từng biến

Với multivariate-output, báo MAE/RMSE theo từng biến và đơn vị gốc. Nếu gộp mọi biến sau standardization, kết quả có thể che biến quan trọng hoặc làm biến dễ dự báo chi phối.

Có thể thêm normalized metrics hoặc weighted aggregate, nhưng phải báo cả cách scale và trọng số.

### 12.3. Macro và micro aggregation

- **Micro:** cộng tổng sai số hoặc phần tử trước khi tính metric, biến/chuỗi có nhiều quan sát có trọng số lớn hơn.
- **Macro:** tính metric từng entity/biến rồi trung bình, mỗi entity/biến có trọng số bằng nhau.

Với panel data, hai phép tổng hợp trả lời câu hỏi khác nhau. Công bố rõ aggregation.

### 12.4. Prediction intervals và probabilistic forecast

Một dự báo điểm chỉ cung cấp một giá trị. Trong nhiều ứng dụng, cần khoảng bất định:
- prediction intervals;
- quantile forecasts;
- distributional forecasts;
- ensemble hoặc Monte Carlo dropout trong một số thiết kế.

Ví dụ mô hình dự báo quantiles \(q_{0.1},q_{0.5},q_{0.9}\) cho từng horizon. Có thể đánh giá bằng pinball loss và coverage của interval. Một interval 80% nên chứa actual xấp xỉ 80% trong điều kiện calibration phù hợp; coverage cao nhưng interval quá rộng không tự động là tốt.

### 12.5. Baseline-relative skill

Có thể báo skill score so với baseline:

\[
Skill=1-\frac{Error_{\mathrm{model}}}{Error_{\mathrm{baseline}}}.
\]

Skill dương nghĩa model giảm error so với baseline theo metric đã chọn; skill âm nghĩa model kém hơn baseline. Nếu baseline error bằng 0, skill không xác định.

## 13. Ví dụ PyTorch: Dataset cho multi-step multivariate forecasting

### 13.1. Dataset

Ví dụ nhận mảng float có shape [N,C], tạo input [L,C] và target [H,C]. Chuỗi phải được sắp xếp theo thời gian và scaler được fit trước trên train.

~~~python
import numpy as np
import torch
from torch.utils.data import Dataset


class WindowDataset(Dataset):
    def __init__(self, values, lookback, horizon, stride=1):
        values = np.asarray(values, dtype=np.float32)

        if values.ndim == 1:
            values = values[:, None]

        if lookback <= 0 or horizon <= 0 or stride <= 0:
            raise ValueError("window sizes and stride must be positive")

        self.values = torch.as_tensor(values, dtype=torch.float32)
        self.lookback = lookback
        self.horizon = horizon
        self.stride = stride

        last_origin = len(values) - horizon - 1
        if last_origin < lookback - 1:
            raise ValueError("not enough time steps")

        self.origins = list(
            range(lookback - 1, last_origin + 1, stride)
        )

    def __len__(self):
        return len(self.origins)

    def __getitem__(self, index):
        origin = self.origins[index]

        x = self.values[
            origin - self.lookback + 1 : origin + 1
        ]
        y = self.values[
            origin + 1 : origin + self.horizon + 1
        ]

        return x, y


# Ví dụ 500 timestamp, 3 biến.
values = np.random.randn(500, 3).astype(np.float32)

dataset = WindowDataset(
    values,
    lookback=48,
    horizon=12,
    stride=1,
)

x0, y0 = dataset[0]
print(x0.shape)  # [48, 3]
print(y0.shape)  # [12, 3]
~~~

Dataset trên không tự chia train/validation/test và không tự fit scaler. Hãy truyền riêng từng đoạn timeline hoặc tạo sampler/index phù hợp với protocol đã chọn. Không tạo windows trên một mảng đã nối các entity độc lập.

### 13.2. DataLoader

~~~python
from torch.utils.data import DataLoader

train_loader = DataLoader(
    dataset,
    batch_size=32,
    shuffle=True,
    drop_last=False,
)
~~~

Shuffle windows trong tập train có thể phù hợp khi mỗi window là mẫu training độc lập và không carry hidden state giữa các batch. Việc shuffle batch không có nghĩa được random split timeline. Với stateful RNN cần giữ thứ tự stream, phải thiết kế sampler khác và quản lý hidden state theo entity.

## 14. Ví dụ PyTorch: LSTM MIMO cho nhiều bước và nhiều biến

### 14.1. Kiến trúc

Encoder LSTM đọc input [B,L,C]. Hidden state cuối được đưa qua linear head để tạo H×C giá trị:

\[
[B,L,C]\rightarrow[B,H,C].
\]

~~~python
import torch
from torch import nn


class LSTMMultiStep(nn.Module):
    def __init__(
        self,
        input_size,
        hidden_size,
        horizon,
        output_size,
        num_layers=2,
        dropout=0.1,
    ):
        super().__init__()
        self.horizon = horizon
        self.output_size = output_size

        self.encoder = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Linear(
            hidden_size,
            horizon * output_size,
        )

    def forward(self, x):
        # x: [B, L, input_size]
        _, (h_n, c_n) = self.encoder(x)

        # LSTM unidirectional: trạng thái cuối layer cuối.
        context = h_n[-1]
        prediction = self.head(context)

        return prediction.view(
            x.size(0),
            self.horizon,
            self.output_size,
        )


model = LSTMMultiStep(
    input_size=3,
    hidden_size=64,
    horizon=12,
    output_size=3,
)

batch_x = torch.randn(16, 48, 3)
prediction = model(batch_x)

assert prediction.shape == (16, 12, 3)
~~~

Đây là MIMO model: một forward pass tạo toàn bộ 12 bước và 3 biến. Nó không feed prediction bước 1 trở lại làm input bước 2.

### 14.2. Training step

~~~python
import torch.nn.functional as F

optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

model.train()
for batch_x, batch_y in train_loader:
    optimizer.zero_grad(set_to_none=True)

    batch_x = batch_x.float()
    batch_y = batch_y.float()

    prediction = model(batch_x)
    loss = F.mse_loss(prediction, batch_y)

    loss.backward()
    torch.nn.utils.clip_grad_norm_(
        model.parameters(), max_norm=1.0
    )
    optimizer.step()
~~~

Ví dụ giả định input và target đã được scale theo cùng preprocessing và không có missing targets. Nếu có missing values, cần mask loss. Trong thực tế, cần validation theo thời gian, scheduler, early stopping, checkpoint và inverse transform khi báo metric.

### 14.3. Masked loss cho target thiếu

~~~python
def masked_mse(prediction, target, valid_mask):
    # prediction/target: [B, H, C]
    # valid_mask: cùng shape, True tại target hợp lệ
    squared_error = (prediction - target).square()
    mask = valid_mask.to(squared_error.dtype)

    denominator = mask.sum().clamp_min(1.0)
    return (squared_error * mask).sum() / denominator
~~~

Mask phải phản ánh target thật sự thiếu. Không thay missing target bằng zero rồi tính loss như quan sát hợp lệ. Nếu imputation đã được áp dụng, nên lưu missingness indicator để model có thể phân biệt giá trị đo thật với giá trị điền.

## 15. Ví dụ recursive one-step forecasting

Mô hình one-step nhận một cửa sổ [B,L,C] và trả về [B,C]. Để tạo H bước, lặp lại và đưa dự báo mới vào cửa sổ:

~~~python
@torch.no_grad()
def recursive_forecast(model, history, horizon):
    # history: [B, L, C]
    model.eval()
    window = history.clone()
    forecasts = []

    for _ in range(horizon):
        next_value = model(window)  # [B, C]
        forecasts.append(next_value.unsqueeze(1))

        window = torch.cat(
            [window[:, 1:, :], next_value.unsqueeze(1)],
            dim=1,
        )

    return torch.cat(forecasts, dim=1)  # [B, H, C]
~~~

Đoạn code giả định model trả về đúng một vector ở bước kế tiếp và input/output có cùng số biến C. Nếu mô hình chỉ dự báo một biến từ nhiều feature, cần cập nhật input theo quy tắc rõ ràng: feature nào được thay bằng dự báo, feature nào giữ, feature nào không có giá trị tương lai.

Recursive forecasting phải được đánh giá bằng rollout nhiều bước như inference thực tế. Đánh giá one-step với actual history ở mỗi bước sẽ tạo kết quả lạc quan hơn nếu sản phẩm thực tế cần dự báo xa mà không có quan sát mới.

## 16. Ví dụ dự báo với known future covariates

Một số mô hình tách lịch sử target, lịch sử observed covariates và known future covariates:

~~~text
Past target + past observed features
                |
              Encoder
                |
       representation tại origin
                |
Known future calendar / schedule
                |
             Decoder
                |
        Forecast H bước
~~~

Ví dụ:
- lịch sử nhu cầu và nhiệt độ đo;
- lịch giờ, ngày trong tuần và ngày lễ cho H bước tới;
- model dự báo nhu cầu.

Nếu lịch khuyến mãi thay đổi sau forecast origin, không được dùng lịch đã chỉnh sửa về sau trong backtest. Nên lưu snapshot/version của covariates known-future tại từng origin nếu nguồn dữ liệu có cập nhật.

## 17. Lựa chọn kiến trúc theo bài toán

| Bài toán | Kiến trúc có thể cân nhắc | Lưu ý |
| --- | --- | --- |
| One-step, chuỗi ngắn | Linear/MLP, AR model, GRU/LSTM | Baseline đơn giản có thể đủ |
| One-step, nhiều biến | MLP, GRU/LSTM, TCN, Transformer | Kiểm tra tương tác giữa feature |
| Multi-step horizon cố định | MIMO MLP/CNN/RNN/Transformer | Output head H×C, cân bằng loss |
| Multi-step cần sinh tuần tự | Encoder-decoder autoregressive | Đánh giá rollout và exposure bias |
| Nhiều entity cùng loại | Global model với entity features | Split theo thời gian và entity đúng mục tiêu |
| Quan sát không đều | Model có delta-time hoặc resampling | Không giả định mỗi index cách nhau bằng nhau |
| Dữ liệu rất dài | TCN, Transformer hiệu quả, state-space hoặc chunking | Đo memory và latency |
| Cần bất định | Quantile/distributional model hoặc ensemble | Đánh giá calibration và coverage |

LSTM chỉ là một lựa chọn minh họa. Các kiến trúc như TCN, Transformer, state-space model hoặc mô hình thống kê có thể phù hợp hơn tùy độ dài, cấu trúc mùa vụ và ngân sách.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không định nghĩa forecast origin | Không rõ feature nào đã có sẵn | Ghi rõ thời điểm phát dự báo |
| Nhầm lookback với horizon | Cửa sổ input/target sai | Định nghĩa L và H riêng |
| Dùng random split trên sliding windows | Leakage do cửa sổ chồng lắp | Split timeline trước khi tạo windows |
| Fit scaler trên toàn bộ timeline | Thống kê tương lai lọt vào train | Fit trên train của từng fold |
| Dùng covariate tương lai chưa biết | Backtest lạc quan | Chỉ dùng known-future tại origin |
| Recursive train/inference mismatch | Sai số rollout tăng mạnh | Train với chiến lược mô phỏng inference hoặc chọn MIMO/direct |
| Đánh giá multi-step bằng one-step | Không đo sai số tích lũy | Rollout đúng horizon |
| Ghép windows qua ranh giới entity | Input chứa dữ liệu từ series khác | Tạo windows riêng từng entity |
| Không xử lý missing timestamp | Horizon thời gian bị lệch | Resample hoặc biểu diễn delta-time |
| Impute bằng dữ liệu tương lai | Leakage | Chỉ dùng thông tin có sẵn tại origin |
| Gộp metric nhiều biến không scale | Biến có đơn vị lớn chi phối | Báo per-variable metrics và scale policy |
| Dùng MAPE khi target gần zero | Metric vô hạn hoặc mất ổn định | MAE/RMSE/MASE hoặc metric phù hợp |
| Chỉ báo metric tổng | Che lỗi horizon xa | Báo theo từng horizon |
| Không so baseline | Không biết model có giá trị gia tăng | Naive/seasonal naive/linear baseline |
| Shuffle khi carry hidden state | State thuộc sai chuỗi | Stateful sampler giữ identity và thứ tự |
| Squeeze làm mất batch dimension | Lỗi shape khi batch size=1 | Giữ convention tensor nhất quán |

## 19. Quy trình thực nghiệm từ dữ liệu đến forecast

1. **Xác định use case:** dự báo biến nào, tại thời điểm nào, cho bao nhiêu bước.
2. **Kiểm tra timestamp:** frequency, timezone, duplicate, missing periods và aggregation.
3. **Phân loại feature:** target, observed past, known future và static covariates.
4. **Chọn protocol:** one-step/multi-step, univariate/multivariate, forecast origins và retraining cadence.
5. **Chia temporal splits:** train, validation, test hoặc rolling-origin folds.
6. **Fit preprocessing:** scaler, imputation và feature transforms chỉ trên train hợp lệ.
7. **Tạo windows:** chọn lookback, horizon và stride; giữ entity boundaries.
8. **Tạo baseline:** naive, seasonal naive, moving average, drift và linear/statistical.
9. **Chọn model strategy:** recursive, direct, DirRec, MIMO hoặc encoder-decoder.
10. **Huấn luyện:** loss, optimizer, scheduler, gradient clipping và early stopping.
11. **Đánh giá:** metric theo horizon, biến, entity và nhóm điều kiện.
12. **Phân tích lỗi:** seasonality, drift, outlier, missingness và horizon degradation.
13. **Benchmark:** latency, throughput, memory và thời điểm cập nhật dữ liệu.
14. **Chốt artifact:** scaler, feature schema, model config, training cutoff và forecast protocol.
15. **Giám sát sau triển khai:** error drift, feature drift, missing data và model refresh.

### 19.1. Bảng báo cáo kết quả tối thiểu

Một báo cáo forecast nên có:

| Hạng mục | Thông tin cần ghi |
| --- | --- |
| Forecast target | Tên biến và đơn vị |
| Sampling interval | Ví dụ 15 phút, 1 giờ hoặc 1 ngày |
| Forecast origin | Cách chọn origin và tần suất phát forecast |
| Lookback | Số bước và khoảng thời gian |
| Horizon | Số bước và khoảng thời gian |
| Input covariates | Past observed, known future, static |
| Output dimensions | Số biến mục tiêu |
| Split protocol | Temporal, rolling-origin, group/entity |
| Preprocessing | Scaling, imputation, transforms |
| Forecast strategy | Recursive, direct, DirRec, MIMO, decoder |
| Baselines | Naive, seasonal naive, linear/statistical |
| Metrics | MAE/RMSE/MASE và cách aggregation |
| Results by horizon | Bảng từng bước |
| Results by variable | Bảng từng biến và đơn vị |
| Runtime | Latency, throughput, memory |
| Artifact version | Model, scaler, schema và data cutoff |

## 20. Bài tập và tự đối chiếu

### 20.1. Đề bài

1. Một chuỗi theo giờ có lookback 48 và horizon 24. Hãy diễn giải hai tham số theo thời gian thực.
2. Forecast origin là 10:00. Mô hình dùng nhiệt độ thực tế 11:00 để dự báo nhu cầu 11:00. Đây là leakage hay không? Vì sao?
3. Với chuỗi có N=100, lookback L=12, horizon H=6, stride=1, có bao nhiêu cửa sổ hợp lệ?
4. Phân biệt one-step univariate với one-step multivariate-output.
5. Mô tả cách recursive forecasting tạo ra H=3 dự báo từ model one-step.
6. Nêu hai ưu điểm và hai hạn chế của direct forecasting.
7. Một model MIMO nhận input [B,48,5] và dự báo horizon 12 cho 3 biến. Shape output là gì?
8. Vì sao random split các sliding windows có thể tạo kết quả test quá lạc quan?
9. Phân biệt observed historical covariate và known future covariate. Cho một ví dụ mỗi loại.
10. Tại sao fit StandardScaler trên toàn bộ timeline trước khi split là sai protocol?
11. Target thực tế có nhiều giá trị zero. Vì sao MAPE có thể không phù hợp?
12. Model A có MAE tốt hơn model B ở horizon 1 nhưng tệ hơn ở horizon 24. Cần báo cáo và lựa chọn thế nào?
13. Khi nào cần split theo entity thay vì chỉ theo thời gian?
14. Một chuỗi có missing timestamps và mỗi index không còn tương ứng một giờ cố định. Cần xử lý gì trước khi dùng sliding window?
15. Vì sao recursive forecast cần được đánh giá bằng rollout thay vì luôn dùng actual history ở mỗi bước?

### 20.2. Tự đối chiếu

1. Lookback 48 là 48 giờ lịch sử; horizon 24 là 24 giờ tương lai sau mỗi forecast origin.
2. Leakage. Tại 10:00, nhiệt độ thực tế 11:00 chưa có; chỉ được dùng forecast nhiệt độ đã phát trước 10:00 nếu có.
3. Origin hợp lệ từ index 11 đến index 93 inclusive: \(93-11+1=83\) cửa sổ.
4. One-step univariate dự báo một giá trị của một biến ở bước kế; one-step multivariate-output dự báo vector C biến tại bước kế.
5. Dự báo y(t+1), đưa dự báo đó vào cửa sổ thay giá trị cũ nhất; dự báo y(t+2), tiếp tục cập nhật và dự báo y(t+3).
6. Direct không truyền dự báo trước nên tránh tích lũy sai số qua input; mỗi horizon có thể học riêng. Hạn chế là cần nhiều model/head và dự báo giữa horizon có thể không nhất quán.
7. [B,12,3].
8. Các cửa sổ gần nhau chia sẻ nhiều timestamp và target; train có thể chứa thông tin gần như trùng test. Cần split timeline trước khi tạo windows.
9. Observed historical: nhiệt độ đo lúc 10:00 đã có. Known future: thứ trong tuần lúc 11:00 hoặc lịch bảo trì đã xác nhận tại 10:00.
10. Scaler sẽ dùng mean/std hoặc min/max của validation/test, tức thông tin phân phối tương lai lọt vào preprocessing. Fit trên train rồi transform các split sau.
11. Mẫu số y bằng 0 gây chia cho zero; giá trị gần zero tạo phần trăm lỗi rất lớn. Có thể dùng MAE/RMSE/MASE hoặc metric được định nghĩa phù hợp.
12. Báo MAE theo từng horizon và ưu tiên theo horizon quan trọng của use case. Có thể chọn model khác nhau hoặc multi-objective weighting nếu sản phẩm có nhiều horizon; không chỉ dựa vào một metric trung bình.
13. Khi mục tiêu là dự báo cho cửa hàng/máy/người dùng chưa từng thấy hoặc muốn tránh cùng entity xuất hiện ở train/test. Group split kiểm tra generalization sang entity mới.
14. Kiểm tra missing periods, resample về grid cố định hoặc biểu diễn delta-time; không mặc định mỗi index là một giờ.
15. Trong triển khai không có actual future để cập nhật input giữa các bước; model phải dùng dự báo của chính nó. Rollout mô phỏng đúng điều kiện này và thể hiện sai số tích lũy.

## 21. Checklist thiết kế bài toán forecasting

- [ ] Đã xác định forecast target và đơn vị đo.
- [ ] Đã định nghĩa forecast origin và thời điểm feature thực sự có sẵn.
- [ ] Đã chọn sampling interval và xử lý timezone/duplicate/missing timestamps.
- [ ] Đã xác định lookback L và horizon H theo thời gian thực.
- [ ] Đã phân biệt one-step và multi-step.
- [ ] Đã phân biệt univariate, multivariate-input và multivariate-output.
- [ ] Đã phân loại observed past, known future và static covariates.
- [ ] Đã chọn recursive, direct, DirRec, MIMO hoặc encoder-decoder theo use case.
- [ ] Đã chia temporal/group splits trước khi tạo windows hoặc theo protocol rolling-origin rõ ràng.
- [ ] Đã fit scaler/imputer/feature transform chỉ trên train của từng fold.
- [ ] Đã tạo windows đúng thứ tự, không nối qua entity boundaries.
- [ ] Đã xử lý missing values, outliers và mask target.
- [ ] Đã xây naive/seasonal naive và baseline thống kê.
- [ ] Đã chọn loss và metric phù hợp; không phụ thuộc MAPE khi target gần zero.
- [ ] Đã báo metric theo horizon, biến và entity.
- [ ] Đã đánh giá rollout nhiều bước đúng điều kiện inference.
- [ ] Đã benchmark latency, throughput, memory và retraining cadence.
- [ ] Đã lưu scaler, feature schema, model version và forecast protocol cùng artifact.

**Kết luận:** Thiết kế forecasting bắt đầu từ việc xác định forecast origin, lookback và horizon; sau đó mới chọn mô hình và cách tạo cửa sổ. One-step dự đoán bước kế tiếp, multi-step có thể dùng recursive, direct, DirRec, MIMO hoặc encoder-decoder. Dự báo đa biến cần phân biệt input features với target variables và biết feature tương lai nào thực sự có sẵn. Một đánh giá đáng tin phải chia dữ liệu theo thời gian, chống leakage, so với baseline và báo sai số theo horizon lẫn từng biến trên đơn vị có ý nghĩa.
