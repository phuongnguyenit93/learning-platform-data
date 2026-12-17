# Vai trò của dữ liệu, đặc trưng, mô hình và hàm mục tiêu

Trong học phần **AI_MACHINE_LEARNING** thuộc chương **Tổng quan AI và ML**, chúng ta học cách chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, rồi phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào bốn thành phần nền tảng của một hệ thống học máy: **dữ liệu**, **đặc trưng**, **mô hình** và **hàm mục tiêu**.

Sau bài học, bạn có thể:

- Nhận diện bốn thành phần và giải thích chúng liên kết với nhau như thế nào.
- Phân biệt dữ liệu thô, nhãn cần dự đoán và đặc trưng đầu vào có thể sử dụng tại thời điểm dự đoán.
- Phân biệt mô hình, tham số mô hình, dự đoán, hàm mất mát, hàm mục tiêu và chỉ số đánh giá.
- Phát hiện những thiết kế dễ gây rò rỉ dữ liệu, học thuộc tập huấn luyện hoặc tối ưu sai mục tiêu nghiệp vụ.
- Phác thảo một quy trình học máy từ bài toán thực tế đến đánh giá trên dữ liệu chưa từng dùng để huấn luyện.

## 1. Từ vấn đề thực tế đến bài toán học máy

Giả sử một đơn vị giao hàng muốn **cảnh báo sớm những đơn có nguy cơ giao trễ hơn 15 phút so với thời gian đã cam kết**. Cảnh báo cần được tạo ngay khi khách xác nhận đơn, để điều phối viên có thời gian chuẩn bị phương án xử lý.

Ta phải xác định rõ:

1. **Đơn vị dự đoán:** một đơn hàng.
2. **Thời điểm dự đoán:** ngay sau khi xác nhận đơn, gọi là thời điểm T₀.
3. **Đầu ra cần dự đoán:** `y = 1` nếu thời điểm giao thực tế muộn hơn thời điểm cam kết **trên 15 phút**; `y = 0` nếu không. Quy tắc cho đơn hủy hoặc thiếu thời gian giao phải được xác định riêng trước khi tạo nhãn.
4. **Thông tin đầu vào hợp lệ:** chỉ những gì đã biết hoặc có thể lấy được tại T₀, chẳng hạn khoảng cách ước tính, số món, thời tiết hiện tại và khu vực lấy hàng.
5. **Cách sử dụng dự đoán:** cảnh báo khi xác suất giao trễ vượt ngưỡng đã chọn theo chi phí bỏ sót và chi phí báo động nhầm.

Đây là bài toán **phân loại nhị phân có giám sát**: trong dữ liệu lịch sử đã có kết quả giao hàng, còn ở thời điểm dự đoán cho đơn mới thì kết quả chưa xảy ra. Nếu bài toán có quy tắc đủ rõ để lập trình trực tiếp, chưa chắc cần học máy; ta dùng học máy khi cần rút ra quan hệ từ các trường hợp lịch sử và kiểm chứng khả năng dự đoán cho trường hợp mới.

Sơ đồ khái quát:

```text
Bài toán thực tế và thời điểm quyết định
                   |
         Dữ liệu lịch sử + nhãn
                   |
      Làm sạch, chọn/tạo đặc trưng
                   |
          Mô hình với tham số θ
                   |
      Dự đoán -> Hàm mất mát với nhãn
                   |
       Tối ưu hàm mục tiêu -> Cập nhật θ
                   |
   Đánh giá trên dữ liệu chưa dùng để học
                   |
       Dự đoán cho đơn hàng mới tại T₀
```

Các thành phần có vai trò khác nhau:

| Thành phần | Trả lời câu hỏi | Trong ví dụ giao hàng |
| --- | --- | --- |
| **Dữ liệu** | Ta có bằng chứng quan sát nào? | Các đơn đã giao, thông tin tại T₀ và kết quả giao đúng/trễ. |
| **Đặc trưng** | Mỗi đơn được biểu diễn thành những tín hiệu đầu vào nào? | Khoảng cách ước tính, có mưa, giờ cao điểm, khu vực lấy hàng. |
| **Mô hình** | Từ các đặc trưng, ta tính dự đoán bằng quy tắc có thể học nào? | Hồi quy logistic trả về xác suất giao trễ. |
| **Hàm mục tiêu** | Tham số nào được coi là tốt hơn trong lúc học? | Giảm trung bình log loss trên dữ liệu huấn luyện, có thể thêm phạt độ phức tạp. |

**Điểm mấu chốt:** bốn thành phần tạo thành một hệ thống. Một mô hình phức tạp không bù được cho nhãn sai; một bộ dữ liệu lớn không bù được cho đặc trưng chứa thông tin từ tương lai; một hàm mục tiêu giảm đều không bảo đảm quyết định kinh doanh tốt.

## 2. Dữ liệu: bằng chứng để hệ thống học

**Dữ liệu (data)** là các quan sát hoặc bản ghi mô tả đối tượng và sự kiện. Trong học có giám sát, một ví dụ huấn luyện thường gồm cặp **(xᵢ, yᵢ)**: `xᵢ` là thông tin dùng để dự đoán, `yᵢ` là kết quả đúng (nhãn/target) theo định nghĩa bài toán.

Một tập dữ liệu minh họa có thể trông như sau:

| Mã đơn | Khoảng cách ước tính (km) | Có mưa tại T₀ | Giờ đặt | Khu lấy hàng | Trễ trên 15 phút? |
| --- | ---: | ---: | ---: | --- | ---: |
| D01 | 2 | 0 | 11 | A | 0 |
| D02 | 8 | 1 | 18 | C | 1 |
| D03 | 5 | 0 | 20 | A | 0 |
| D04 | 10 | 1 | 19 | B | 1 |

Đây chỉ là **bốn bản ghi giả định để minh họa khái niệm**, không đủ để suy ra một quy luật đáng tin cậy. Mã đơn giúp truy vết bản ghi nhưng thông thường không nên đưa trực tiếp vào mô hình như một tín hiệu dự đoán.

### 2.1. Nhãn phản ánh đúng câu hỏi cần giải quyết

Nhãn cần được tạo bằng quy tắc nhất quán. Chẳng hạn:

```text
late_gt_15m = 1 nếu actual_delivered_at > promised_at + 15 phút
late_gt_15m = 0 nếu actual_delivered_at <= promised_at + 15 phút
```

Ở đây, `actual_delivered_at` được dùng **để xác định nhãn sau khi giao**, không phải là đầu vào của mô hình tại T₀. Nếu biến mục tiêu bị đổi thành “giao sau thời điểm cam kết” thay vì “trễ trên 15 phút”, ta đã thay đổi bài toán, ngay cả khi thuật toán huấn luyện không đổi.

Với học **không giám sát**, dữ liệu có thể không có `y` như trên: chẳng hạn gom nhóm đơn theo đặc điểm vận hành. Vai trò của dữ liệu vẫn là cung cấp bằng chứng, nhưng cách xây dựng mục tiêu học sẽ khác.

### 2.2. Chất lượng dữ liệu quyết định những gì có thể học

Khi chuẩn bị dữ liệu, nên kiểm tra:

- **Độ đúng và nhất quán:** đơn vị km hay m; thời gian cùng múi giờ hay chưa; giá trị nhãn có khớp định nghĩa không.
- **Độ đầy đủ:** trường nào bị thiếu, tại sao thiếu, có bị thiếu nhiều hơn ở một khu vực hoặc khung giờ không.
- **Tính đại diện:** dữ liệu có bao phủ các ca giao, mùa mưa, giờ cao điểm và khu vực sẽ gặp khi vận hành không.
- **Trùng lặp và phụ thuộc:** cùng một đơn xuất hiện hai lần hoặc nhiều ảnh chụp trạng thái của cùng đơn có thể khiến đánh giá quá lạc quan.
- **Thời điểm phát sinh:** thông tin có thực sự sẵn tại T₀ hay chỉ được ghi sau khi đơn hoàn thành.
- **Quyền riêng tư:** chỉ giữ thông tin cần thiết, hạn chế dữ liệu định danh và kiểm soát quyền truy cập.

Ví dụ, nếu dữ liệu chỉ gồm các đơn đã giao thành công và bỏ qua mọi đơn bị hủy, mô hình chỉ học được quy luật trong **quần thể đã được chọn**. Muốn xử lý đơn bị hủy, cần định nghĩa mục tiêu và phạm vi dữ liệu tương ứng.

### 2.3. Chia dữ liệu để đo khả năng khái quát hóa

Ta thường chia thành:

| Tập | Mục đích | Có được dùng để điều chỉnh mô hình không? |
| --- | --- | --- |
| **Train (huấn luyện)** | Học tham số và học các phép tiền xử lý. | Có. |
| **Validation (xác thực)** | Chọn thuật toán, siêu tham số, ngưỡng quyết định và cách xử lý đặc trưng. | Có, nhưng không học tham số mô hình trực tiếp trên tập này trong mỗi lần thử. |
| **Test (kiểm tra cuối)** | Ước lượng chất lượng sau khi đã chốt lựa chọn. | Không; chỉ đánh giá cuối cùng. |

Với giao hàng, dữ liệu thay đổi theo thời gian nên có thể chia **theo thứ tự thời điểm đặt đơn**: giai đoạn cũ để huấn luyện, giai đoạn kế tiếp để xác thực, giai đoạn mới nhất để kiểm tra. Đây là ví dụ về chia theo thời gian; tỷ lệ và ranh giới cụ thể phụ thuộc lượng dữ liệu và bối cảnh.

Mọi phép “học từ dữ liệu” như điền giá trị thiếu theo trung vị, chuẩn hóa theo trung bình/độ lệch chuẩn, chọn đặc trưng dựa trên nhãn hay mã hóa danh mục có học thống kê đều phải được **fit trên train**. Sau đó chỉ áp dụng phép biến đổi đã học lên validation/test. Ngay cả khi mô hình không trực tiếp nhìn thấy nhãn test, việc tính thống kê tiền xử lý trên toàn bộ dữ liệu vẫn có thể làm sai lệch đánh giá.

## 3. Đặc trưng: cách biểu diễn dữ liệu thành tín hiệu học được

**Đặc trưng (feature)** là một thuộc tính hoặc đại lượng được chọn, chuyển đổi hoặc tạo từ dữ liệu để mô hình sử dụng. Trong bảng trên, khoảng cách ước tính là một đặc trưng số; khu lấy hàng là đặc trưng phân loại; giờ đặt có thể được chuyển thành “giờ cao điểm”.

Ví dụ một đơn có thể được biểu diễn bởi:

```text
x = [distance_km, raining_now, rush_hour, pickup_zone_encoded, ...]
```

Nếu có `n` đơn và `d` đặc trưng số sau mã hóa, ta thu được ma trận đầu vào **X có kích thước n × d**; nhãn phân loại nhị phân tạo thành véc-tơ `y` gồm `n` phần tử 0/1. Số lượng cột sau mã hóa có thể khác số trường gốc.

### 3.1. Dữ liệu thô và đặc trưng không phải lúc nào cũng trùng nhau

| Dữ liệu ban đầu | Đặc trưng có thể tạo | Ý nghĩa và lưu ý |
| --- | --- | --- |
| Tọa độ điểm lấy và giao | Khoảng cách tuyến đường ước tính (km) | Cần dùng tuyến đường hoặc ước tính có sẵn tại T₀, không dùng quãng đường thực chạy sau giao. |
| Thời điểm đặt đơn | Giờ trong ngày, cờ giờ cao điểm | Có thể nắm bắt tính chu kỳ hoặc giờ đông đơn. |
| Khu vực lấy hàng | Mã hóa one-hot khu vực | Không coi mã khu A=1, B=2, C=3 mặc nhiên có thứ bậc. |
| Thời tiết tại T₀ | Có mưa, lượng mưa dự báo | Chú ý độ trễ cập nhật và tính sẵn có khi suy luận. |
| Số món trong đơn | Số món, nhóm số món | Kiểm tra đơn vị và bản ghi thiếu. |

**Feature engineering** là quá trình tạo hoặc biến đổi đặc trưng bằng kiến thức bài toán. Chẳng hạn từ giờ đặt có thể tạo `rush_hour = 1` khi rơi vào khung cao điểm được xác định trước. Đây là một lựa chọn cần kiểm tra bằng validation, không phải quy luật chắc chắn đúng ở mọi thành phố.

Khi xử lý dữ liệu số, chuẩn hóa có thể giúp một số mô hình tối ưu ổn định hơn. Với biến phân loại, one-hot encoding là một lựa chọn phổ biến; với dữ liệu thiếu, có thể điền khuyết và bổ sung cờ “bị thiếu”. Các phép này phải được xây dựng thành quy trình áp dụng **giống nhau khi train và khi dự đoán thực tế**.

### 3.2. Đặc trưng tốt phải hợp lệ ở thời điểm ra quyết định

Giả sử muốn cảnh báo tại T₀. Ba trường dưới đây có vấn đề:

- **Thời gian giao thực tế:** chỉ biết khi đã giao; trực tiếp liên quan đến cách tính nhãn.
- **Tổng số phút xe thực sự đứng chờ ở điểm lấy hàng:** có thể chỉ biết sau T₀.
- **Trạng thái “giao trễ” trong hệ thống báo cáo:** chính là kết quả cần dự đoán.

Đưa chúng vào tập train có thể tạo kết quả gần hoàn hảo, nhưng khi dự đoán đơn mới thì không có các thông tin này. Đây là **rò rỉ dữ liệu (data leakage)**, cụ thể là rò rỉ thông tin tương lai hoặc thông tin nhãn.

Một câu hỏi thực dụng trước khi chấp nhận đặc trưng là: **“Giá trị này có thực sự tồn tại, đúng phiên bản và đúng lúc hệ thống cần dự đoán không?”**

Không phải đặc trưng càng nhiều càng tốt. Đặc trưng nhiễu, trùng lặp, thiếu ổn định hoặc có chi phí thu thập cao có thể làm mô hình khó vận hành. Cần cân nhắc giá trị dự đoán, tính giải thích được và tính khả dụng.

## 4. Mô hình: ánh xạ từ đặc trưng đến dự đoán

**Mô hình (model)** là một hàm hoặc cấu trúc có tham số, nhận đặc trưng `x` và tạo dự đoán. Ký hiệu tổng quát:

```text
ŷ = fθ(x)
```

Trong đó `θ` (theta) là các **tham số được học từ train**; `ŷ` là đầu ra dự đoán. Mô hình có thể là hồi quy tuyến tính, hồi quy logistic, cây quyết định, rừng ngẫu nhiên, máy véc-tơ hỗ trợ, v.v. Loại mô hình được chọn phụ thuộc loại nhãn, quy mô dữ liệu, yêu cầu giải thích và các ràng buộc vận hành.

### 4.1. Ví dụ hồi quy logistic

Để dự đoán xác suất giao trễ, một mô hình logistic rất đơn giản có thể dùng hai đặc trưng:

```text
z = b + w1 × distance_km + w2 × raining_now
p = σ(z) = 1 / (1 + exp(-z))
```

`b`, `w1`, `w2` là các tham số; `p` là xác suất dự đoán cho nhãn `y=1` theo mô hình. Hàm sigmoid `σ` đưa giá trị thực `z` về khoảng từ 0 đến 1. Việc diễn giải `p` như xác suất hữu ích còn cần kiểm tra **độ hiệu chuẩn xác suất (calibration)** trên dữ liệu chưa dùng huấn luyện.

Chẳng hạn, với các **hệ số đặt giả định để minh họa**, `b = -2`, `w1 = 0,2` và `w2 = 1`:

```text
Đơn cách 5 km, trời mưa: z = -2 + 0,2 × 5 + 1 × 1 = 0
                         p = 1 / (1 + exp(0)) = 0,5
```

Kết quả `p = 0,5` có nghĩa mô hình đưa ra mức nguy cơ 50% cho đơn giả định này; **không có nghĩa đơn chắc chắn trễ 50% thời gian** và cũng không khẳng định bộ hệ số trên đã được học từ dữ liệu thực.

Để chuyển xác suất thành cảnh báo, có thể đặt ngưỡng `τ` (tau), chẳng hạn **cảnh báo khi `p ≥ τ`**. `τ = 0,5` chỉ là ngưỡng minh họa, không phải mặc định luôn tối ưu về nghiệp vụ. Nếu bỏ sót đơn trễ gây hại lớn hơn cảnh báo nhầm, ngưỡng thấp hơn có thể phù hợp; cần kiểm tra trên validation cùng với chi phí thực tế.

### 4.2. Tham số và siêu tham số

- **Tham số** như các hệ số `b, w1, w2` được thuật toán học trong quá trình tối ưu trên train.
- **Siêu tham số** như độ mạnh regularization, độ sâu tối đa của cây hoặc số cây do người thiết kế chọn, thường dựa trên validation.
- **Ngưỡng cảnh báo** là tham số của chính sách ra quyết định sau dự đoán xác suất; nên chọn theo mục tiêu nghiệp vụ trên validation.

Khi mô hình được dùng trong hệ thống thật, nó phải nhận đúng đặc trưng theo cùng quy tắc tiền xử lý. Không được đổi cách mã hóa khu vực hoặc cách tính khoảng cách giữa train và suy luận.

## 5. Hàm mất mát và hàm mục tiêu: tiêu chuẩn để học

Biết mô hình có những tham số nào chưa đủ; cần trả lời **tham số nào tốt hơn**. Thuật toán huấn luyện dùng một thước đo sai số để cập nhật tham số.

**Hàm mất mát (loss)** đo mức không phù hợp giữa dự đoán và nhãn của một hoặc một nhóm quan sát. **Hàm mục tiêu (objective)** là đại lượng tổng thể mà thuật toán tìm cách tối thiểu hóa hoặc tối đa hóa. Trong học có giám sát, một hàm mục tiêu thông dụng là trung bình loss cộng phần phạt để kiểm soát độ phức tạp:

```text
J(θ) = (1/n) × Σ[i=1..n] L(yᵢ, fθ(xᵢ)) + λ Ω(θ)
θ* = argminθ J(θ)
```

Ở đây, `n` là số ví dụ trong train, `L` là loss theo từng ví dụ, `Ω(θ)` là thành phần regularization và `λ ≥ 0` điều khiển mức phạt. Khi `λ = 0`, biểu thức không có phạt regularization. `θ*` là bộ tham số tối ưu theo hàm mục tiêu đã chọn (hoặc xấp xỉ đạt được bởi thuật toán).

### 5.1. Loss phụ thuộc dạng bài toán

| Bài toán | Đầu ra | Loss phổ biến | Ý nghĩa |
| --- | --- | --- | --- |
| Hồi quy: dự đoán số phút giao | Một số thực | MSE: trung bình bình phương `(y - ŷ)²` | Phạt nặng các sai số lớn. |
| Phân loại nhị phân: trễ hay không | Xác suất `p` của lớp 1 | Binary cross-entropy / log loss | Phạt dự đoán xác suất tự tin nhưng sai. |
| Phân loại nhiều lớp | Các xác suất theo lớp | Multiclass cross-entropy | Phạt xác suất thấp gán cho lớp đúng. |

Với nhãn nhị phân `y ∈ {0,1}` và xác suất dự đoán `0 < p < 1`:

```text
Llog(y, p) = -[y × ln(p) + (1 - y) × ln(1 - p)]
```

Ví dụ khi **nhãn thật là 1**:

- Dự đoán `p = 0,9` cho loss bằng `-ln(0,9) ≈ 0,105`.
- Dự đoán `p = 0,1` cho loss bằng `-ln(0,1) ≈ 2,303`.

Mô hình bị phạt nhiều khi **rất tin rằng đơn không trễ nhưng đơn thực sự trễ**. Đó là lý do log loss khác với chỉ đếm số dự đoán đúng/sai.

### 5.2. Hàm mục tiêu không đồng nghĩa chỉ số đánh giá

Ta cần phân biệt ba tầng:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Hàm mục tiêu khi huấn luyện** | Thuật toán tối ưu tham số theo tiêu chí toán học nào? | Giảm log loss cộng regularization trên train. |
| **Chỉ số đánh giá mô hình** | Trên dữ liệu chưa học, mô hình dự đoán tốt đến đâu? | Recall của lớp trễ, precision, PR-AUC, log loss, calibration. |
| **Mục tiêu nghiệp vụ** | Quyết định cuối tạo lợi ích hay chi phí gì? | Giảm số đơn trễ bị bỏ sót trong giới hạn số cảnh báo điều phối viên xử lý được. |

Một mô hình có loss thấp hơn chưa chắc đạt chi phí kinh doanh thấp hơn khi áp dụng cùng ngưỡng. Chẳng hạn, **false negative** (đơn trễ nhưng không cảnh báo) có thể gây tổn thất lớn hơn **false positive** (cảnh báo nhưng đơn đúng giờ). Khi ấy có thể cần chọn ngưỡng, cân nhắc trọng số lớp hoặc một mục tiêu tối ưu khác, nhưng các lựa chọn phải được kiểm chứng trên validation và test.

### 5.3. Khi nhãn mất cân bằng

Giả sử chỉ **10%** đơn giao trễ. Mô hình luôn dự đoán “không trễ” sẽ có **accuracy = 90%**, nhưng **recall của lớp trễ = 0%**: không phát hiện được đơn trễ nào. Bởi vậy, accuracy không đủ để mô tả chất lượng của hệ thống cảnh báo.

- **Precision lớp trễ** = số đơn trễ được cảnh báo đúng / tổng số đơn được cảnh báo.
- **Recall lớp trễ** = số đơn trễ được cảnh báo đúng / tổng số đơn thực sự trễ.
- **PR-AUC** tổng hợp đánh đổi precision–recall ở nhiều ngưỡng, thường hữu ích khi lớp cần quan tâm hiếm.
- **Log loss** đánh giá chất lượng xác suất, không phụ thuộc một ngưỡng cảnh báo cố định.

Những chỉ số này trả lời các câu hỏi khác nhau. Chọn chỉ số trước khi so sánh mô hình giúp tránh tình trạng đổi tiêu chí để hợp thức hóa một kết quả đã có.

## 6. Một phép so sánh nhỏ: cùng dự đoán đúng nhưng loss khác nhau

Xét hai đơn có nhãn thật `y = [0, 1]`. Hai mô hình cho xác suất giao trễ:

| Quan sát | Nhãn thật | Mô hình A | Mô hình B |
| --- | ---: | ---: | ---: |
| Đơn 1 | 0 | 0,1 | 0,4 |
| Đơn 2 | 1 | 0,9 | 0,6 |

Với ngưỡng `0,5`, cả hai mô hình đều đoán đúng **2/2 đơn**, tức accuracy đều bằng **100% trên hai ví dụ này**. Tuy nhiên:

```text
Log loss trung bình A = [-ln(0,9) - ln(0,9)] / 2 ≈ 0,105
Log loss trung bình B = [-ln(0,6) - ln(0,6)] / 2 ≈ 0,511
```

A có loss thấp hơn vì gán xác suất lớn hơn cho các nhãn đúng. Ví dụ này giải thích ý nghĩa hàm mục tiêu; **hai quan sát không đủ** để kết luận A khái quát hóa tốt hơn B trong thực tế.

Đoạn mã Python sau minh họa quan hệ giữa đặc trưng, nhãn, mô hình và loss bằng dữ liệu đồ chơi có hai cột đã được chuẩn bị sẵn:

```python
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, recall_score

# X = [khoang_cach_km, co_mua]; y = tre_hon_15_phut
# Du lieu gia dinh de hieu API, khong dung de ket luan hieu nang thuc.
X_train = np.array([
    [1, 0], [2, 0], [3, 0], [4, 1],
    [5, 0], [6, 1], [7, 0], [8, 1],
])
y_train = np.array([0, 0, 0, 0, 1, 1, 1, 1])

X_valid = np.array([[2.5, 0], [6.5, 1], [4.5, 0], [7.5, 1]])
y_valid = np.array([0, 1, 0, 1])

model = LogisticRegression(max_iter=1000)  # mac dinh co L2 regularization
model.fit(X_train, y_train)                 # hoc tham so tu train

p_valid = model.predict_proba(X_valid)[:, 1]  # xac suat lop tre
pred_valid = (p_valid >= 0.5).astype(int)     # chinh sach nguong
print("Validation log loss:", round(log_loss(y_valid, p_valid), 3))
print("Validation recall:", round(recall_score(y_valid, pred_valid), 3))
```

Trong mã trên, `X_train` là **đặc trưng**; `y_train` là **nhãn**; `LogisticRegression` là **loại mô hình**; `fit` học **tham số** bằng tối ưu hóa; `log_loss` là cách **đo lại một phần mục tiêu dự đoán** trên validation; `recall_score` đo khả năng bắt được lớp trễ tại ngưỡng đã chọn. Vì đây là dữ liệu đồ chơi rất nhỏ, các chỉ số in ra chỉ có giá trị minh họa thao tác. Trong dự án thật, cần xử lý dữ liệu, chia theo thời gian phù hợp và giữ riêng tập test.

## 7. Quy trình thực hành từ dữ liệu đến mô hình có thể đánh giá

Một quy trình cơ bản cho bài toán cảnh báo giao trễ:

1. **Chốt mục tiêu và thời điểm dự đoán.** Ghi rõ định nghĩa “trễ trên 15 phút”, điều kiện loại trừ, đầu ra cần thiết và quyết định sẽ dùng dự đoán.
2. **Thu thập và kiểm tra dữ liệu lịch sử.** Chuẩn hóa mốc thời gian, đơn vị, mã đơn; kiểm tra nhãn, thiếu dữ liệu, trùng lặp và các nhóm ít xuất hiện.
3. **Chia train/validation/test trước khi học tiền xử lý.** Nếu mô phỏng dự đoán tương lai, ưu tiên chia theo thời gian và kiểm tra xem cùng một đơn/đối tượng có lọt sang nhiều tập không.
4. **Thiết kế đặc trưng từ những trường sẵn có tại T₀.** Ghi rõ nguồn, công thức, thời điểm cập nhật và xử lý giá trị thiếu của từng đặc trưng.
5. **Xây dựng baseline rồi huấn luyện.** So sánh với quy tắc đơn giản hoặc mô hình logistic trước khi thử mô hình phức tạp; chọn hàm mục tiêu phù hợp loại nhãn.
6. **Đánh giá trên validation.** Xem log loss, precision–recall, calibration, chất lượng ở từng khu vực/khung giờ; tìm nguyên nhân sai, không chỉ nhìn một điểm số tổng.
7. **Chốt mô hình và ngưỡng theo chi phí.** Ví dụ cân bằng tỷ lệ bỏ sót đơn trễ với số cảnh báo có thể xử lý; sau đó đánh giá **một lần trên test** chưa dùng để lựa chọn.
8. **Triển khai nhất quán và theo dõi.** Bảo đảm quy trình tính đặc trưng khi vận hành khớp với lúc huấn luyện; theo dõi thiếu dữ liệu, thay đổi phân phối, xác suất dự đoán và chất lượng sau khi nhãn thực tế xuất hiện.

Không nên dùng tập test lặp đi lặp lại để sửa mô hình. Nếu làm như vậy, test dần biến thành một phần của quá trình lựa chọn và không còn cung cấp phép đo độc lập.

## 8. Những nhầm lẫn và lỗi thiết kế thường gặp

| Nhầm lẫn | Hệ quả có thể gặp | Cách tự kiểm tra |
| --- | --- | --- |
| “Nhiều dữ liệu là đủ.” | Nhãn sai, thiếu ca hiếm hoặc dữ liệu lệch tạo mô hình yếu. | Dữ liệu có đúng câu hỏi, đúng thời gian và đại diện tương lai không? |
| “Cứ có tương quan là dùng làm feature.” | Rò rỉ nhãn/tương lai, dự đoán tốt giả tạo. | Tại T₀, tính được giá trị feature đó không? |
| “Model score cao trên train là tốt.” | Học thuộc dữ liệu, kém trên đơn mới. | Khoảng cách train–validation–test ra sao? |
| “Hàm loss chính là KPI kinh doanh.” | Loss giảm nhưng quá nhiều đơn trễ bị bỏ sót hoặc quá tải cảnh báo. | Đã đo precision, recall và chi phí quyết định chưa? |
| “Chọn ngưỡng 0,5 là luôn đúng.” | Cân bằng sai giữa cảnh báo nhầm và bỏ sót. | Ngưỡng đã được chọn trên validation theo mục tiêu thật chưa? |
| “Fit scaler/encoder lên toàn bộ dữ liệu không sao.” | Dữ liệu validation/test ảnh hưởng quy trình học. | Mọi thống kê tiền xử lý đã được fit chỉ từ train chưa? |
| “Dự đoán xác suất 0,8 nghĩa là chắc chắn đúng 80%.” | Diễn giải sai mức tin cậy. | Đã kiểm tra calibration theo các nhóm xác suất trên dữ liệu độc lập chưa? |

Một thay đổi ở mỗi thành phần có thể làm thay đổi kết quả toàn hệ thống. Chẳng hạn giữ nguyên dữ liệu, mô hình và loss nhưng thay feature “khoảng cách đường chim bay” bằng “ước tính thời gian di chuyển tại T₀” có thể cải thiện dự đoán. Ngược lại, giữ feature và mô hình nhưng đổi định nghĩa nhãn từ “trễ trên 15 phút” thành “trễ trên 5 phút” sẽ làm thay đổi ý nghĩa của mọi thước đo.

## 9. Tự luyện tập và tự đối chiếu

**Bài 1 — Xác định thành phần.** Một mô hình dùng `distance_km`, `raining_now` và `rush_hour` để dự đoán xác suất giao trễ. Thuật toán điều chỉnh các hệ số nhằm giảm log loss trên train. Hãy chỉ ra dữ liệu, đặc trưng, mô hình và hàm mục tiêu.

**Bài 2 — Phát hiện rò rỉ.** Khi cảnh báo tại T₀, trong các trường sau trường nào **không hợp lệ** để sử dụng trực tiếp làm đặc trưng: khoảng cách ước tính lúc xác nhận, giờ đặt đơn, thời gian giao thực tế, có mưa tại T₀, tổng thời gian tài xế chờ lấy hàng sau khi đơn kết thúc?

**Bài 3 — Đọc chỉ số.** Một tập test có 1.000 đơn, trong đó 100 đơn giao trễ. Hệ thống luôn dự đoán “không trễ”. Accuracy và recall của lớp trễ là bao nhiêu? Vì sao cách đánh giá chỉ bằng accuracy chưa đủ?

**Bài 4 — Chọn tiêu chí.** Điều phối viên chỉ xử lý được một số lượng cảnh báo nhất định mỗi giờ. Bạn sẽ kiểm tra những chỉ số nào trên validation trước khi quyết định ngưỡng cảnh báo? Giải thích bằng một hoặc hai câu.

### Gợi ý tự đối chiếu

1. **Dữ liệu:** các đơn lịch sử cùng nhãn giao trễ theo quy tắc đã xác định. **Đặc trưng:** ba biến đầu vào. **Mô hình:** hàm dự đoán có hệ số được học, ví dụ logistic. **Hàm mục tiêu:** tổng hợp log loss trên train, có thể cộng regularization.
2. Không hợp lệ: **thời gian giao thực tế** và **tổng thời gian chờ được đo sau khi đơn kết thúc**, bởi chúng chưa sẵn tại T₀. Các trường còn lại chỉ hợp lệ khi hệ thống thật có thể lấy đúng giá trị tại T₀.
3. Accuracy = **900/1.000 = 90%**; recall lớp trễ = **0/100 = 0%**. Hệ thống không phát hiện bất kỳ đơn trễ nào, dù accuracy trông cao.
4. Cần xem **precision và recall lớp trễ ở nhiều ngưỡng**, số lượng cảnh báo dự kiến theo giờ, chi phí false positive/false negative và độ hiệu chuẩn xác suất. Ưu tiên ngưỡng đáp ứng năng lực xử lý và mục tiêu giảm đơn trễ bị bỏ sót, rồi kiểm chứng trên test.

## 10. Ghi nhớ

**Dữ liệu** là bằng chứng về những gì đã xảy ra. **Đặc trưng** là cách biểu diễn những tín hiệu hợp lệ để mô hình dùng. **Mô hình** là quy tắc có tham số biến đầu vào thành dự đoán. **Hàm mục tiêu** quy định trong quá trình học thế nào là một bộ tham số tốt hơn. Cả bốn cần bám sát **mục tiêu thực tế, thời điểm ra quyết định và phép đánh giá độc lập**, để kết quả không chỉ tốt trên tập huấn luyện mà còn hữu ích khi gặp dữ liệu mới.
