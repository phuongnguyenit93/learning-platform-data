# Tập huấn luyện, kiểm định, kiểm thử và rò rỉ dữ liệu

Một mô hình trí tuệ nhân tạo (AI) có thể dự đoán rất chính xác trên dữ liệu đã thấy nhưng thất bại khi được đưa vào ứng dụng. Lý do thường không nằm ở thuật toán quá đơn giản: cách chia dữ liệu, cách lựa chọn mô hình hoặc thông tin vô tình xuất hiện trong quá trình huấn luyện có thể khiến điểm đánh giá cao hơn năng lực thực tế.

Ba tập dữ liệu **huấn luyện** (training), **kiểm định** (validation) và **kiểm thử** (test) giúp trả lời ba câu hỏi khác nhau:

- **Mô hình học được gì từ những ví dụ đã cung cấp?**
- **Lựa chọn cấu hình nào có khả năng hoạt động tốt trên dữ liệu chưa dùng để học?**
- **Sau khi hoàn tất lựa chọn, hiệu năng của giải pháp có đáng tin trên dữ liệu mới hay không?**

Bài học làm rõ vai trò từng tập, cách tổ chức chia dữ liệu theo thời gian và nhóm đối tượng, các phương pháp kiểm định, hiện tượng **rò rỉ dữ liệu** (*data leakage*) và cách xây dựng quy trình đánh giá nhất quán. Các khái niệm liên hệ trực tiếp với tư duy thuật toán, biểu diễn dữ liệu, cơ sở dữ liệu, hệ điều hành và cách chương trình AI chạy trong hệ thống thật.

## 1. Vì sao phải tách dữ liệu?

Giả sử nền tảng học trực tuyến muốn dự đoán vào tối Chủ nhật liệu người học có hoàn thành bài kiểm tra trong tuần kế tiếp hay không. Mỗi ví dụ chứa đặc trưng về hoạt động học **trước thời điểm dự đoán** và nhãn “hoàn thành/không hoàn thành” được xác nhận sau đó.

Nếu mô hình được đánh giá trên chính những ví dụ đã sử dụng để điều chỉnh tham số, nó có thể nhớ các trường hợp cũ. Điều cần biết lại là khả năng **khái quát hóa** (*generalization*): kết quả trên những trường hợp tương lai mà hệ thống chưa được phép sử dụng để học hoặc chọn cấu hình.

Trong học có giám sát, có thể biểu diễn dữ liệu như:

\[
D=\{(x_i,y_i)\}_{i=1}^{n},
\]

trong đó `x_i` là tập đặc trưng đầu vào và `y_i` là nhãn mục tiêu. Sau khi chia, ta thường có các tập `D_{\text{train}}`, `D_{\text{val}}` và `D_{\text{test}}`.

Với cách chia theo bản ghi thông thường, chúng không chứa chung bản ghi:

\[
D_{\text{train}}\cap D_{\text{val}}=\varnothing,\quad
D_{\text{train}}\cap D_{\text{test}}=\varnothing,\quad
D_{\text{val}}\cap D_{\text{test}}=\varnothing.
\]

Tuy nhiên, **không trùng bản ghi chưa đủ để độc lập**. Hai bản ghi có thể là những lần đo của cùng một người, hai ảnh gần như giống nhau của cùng một vật thể hoặc hai đoạn văn trích từ cùng một tài liệu. Khi đó, tách theo bản ghi vẫn có thể dẫn đến đánh giá lạc quan.

### 1.1. Ba tập dữ liệu và quyền sử dụng

| Tập dữ liệu | Mục đích | Những thao tác được phép | Những thao tác cần tránh |
|---|---|---|---|
| **Huấn luyện (train)** | Ước lượng tham số, học quy luật từ dữ liệu | `fit` mô hình, học giá trị chuẩn hóa, từ vựng, cách mã hóa, tham số xử lý thiếu dữ liệu | Giả định điểm train là chất lượng cuối cùng |
| **Kiểm định (validation/dev)** | Chọn mô hình, siêu tham số, ngưỡng dự đoán và phương án xử lý dữ liệu | So sánh các cấu hình đã huấn luyện trên train | Học trực tiếp tham số mô hình từ validation rồi vẫn coi đó là tập độc lập |
| **Kiểm thử (test/holdout)** | Ước lượng kết quả cuối cùng sau khi đã chọn quy trình | Đánh giá một lần theo kế hoạch đã chốt; báo cáo các chỉ số và sai số | Dùng điểm test để tiếp tục điều chỉnh mô hình, đặc trưng hoặc ngưỡng mà vẫn giữ nguyên tuyên bố test độc lập |

Ở đây, “kiểm định” có nghĩa là **validation trong học máy**; “kiểm thử” có nghĩa là **testing trên tập giữ lại cuối cùng**. Việc dịch thuật có thể khác nhau giữa tài liệu, nhưng vai trò của hai tập cần được phân biệt rõ.

Ví dụ với 1.000 bản ghi độc lập, một lựa chọn minh họa là 70% train (700), 15% validation (150), 15% test (150). Đây **không phải tỷ lệ bắt buộc**: tập dữ liệu nhỏ có thể dùng kiểm định chéo, còn bài toán theo thời gian hay theo người dùng phải ưu tiên cách chia đúng tình huống triển khai hơn tỷ lệ đẹp.

### 1.2. Luồng đánh giá đúng

```mermaid
flowchart TD
    A["Tập dữ liệu và mục tiêu dự đoán"] --> B["Chia dữ liệu theo đơn vị độc lập phù hợp"]
    B --> C["TRAIN"]
    B --> D["VALIDATION"]
    B --> E["TEST — giữ riêng"]
    C --> F["Học tiền xử lý và huấn luyện"]
    F --> G["Đánh giá trên VALIDATION"]
    D --> G
    G --> H{"Đã chọn cấu hình?"}
    H -->|"Chưa"| F
    H -->|"Rồi"| I["Khóa quy trình; có thể huấn luyện lại trên train + validation"]
    C --> I
    D --> I
    I --> J["Đánh giá cuối cùng trên TEST"]
    E --> J
    J --> K["Báo cáo, triển khai và giám sát"]
```

“Khóa quy trình” nghĩa là chốt loại mô hình, danh sách đặc trưng, bước xử lý, siêu tham số, ngưỡng ra quyết định và chỉ số chính trước khi xem kết quả test. Nếu sau khi xem test vẫn sửa các lựa chọn này, test đã trở thành một nguồn phản hồi cho quá trình phát triển; cần một tập đánh giá cuối cùng khác hoặc một kế hoạch đánh giá mới để có ước lượng độc lập.

## 2. Chọn cách chia theo câu hỏi thực tế

Câu hỏi quan trọng nhất không phải “dùng hàm chia ngẫu nhiên nào?”, mà là: **khi triển khai, hệ thống sẽ dự đoán cho đối tượng nào, vào thời điểm nào và có quyền biết những gì?**

### 2.1. Chia ngẫu nhiên

Khi các ví dụ gần như độc lập và cùng phân phối với các trường hợp sắp gặp, có thể lấy ngẫu nhiên bản ghi vào train/validation/test. Cần cố định `random_state` để kết quả có thể tái tạo.

Với phân loại, **chia phân tầng** (*stratified split*) cố gắng giữ tỷ lệ các lớp tương tự ở các tập. Đây là lựa chọn hữu ích khi một lớp hiếm, nhưng không giải quyết được rò rỉ do cùng người dùng hoặc do thời gian. Nếu dữ liệu có cấu trúc nhóm, hãy xử lý tính độc lập của nhóm trước; có thể cân nhắc phương pháp vừa theo nhóm vừa phân tầng khi phù hợp.

### 2.2. Chia theo nhóm

Nếu một người học có nhiều lượt làm bài, hoặc một bệnh nhân có nhiều lần đo, thì bản ghi cùng người thường có tương quan. Muốn đo khả năng dùng cho **người hoàn toàn mới**, nên bảo đảm một người chỉ xuất hiện ở **một** tập.

Tương tự, khi nhận diện ảnh, nhiều ảnh của cùng một vật thể hoặc cùng một buổi chụp cần được xem là một nhóm nếu mục tiêu là dự đoán cho vật thể/buổi chụp mới.

Ví dụ:

| Bản ghi | Mã người học | Lần luyện tập | Nhãn |
|---|---|---|---|
| A | U01 | 1 | 0 |
| B | U01 | 2 | 1 |
| C | U02 | 1 | 1 |
| D | U03 | 1 | 0 |

Nếu A nằm trong train và B nằm trong test, mô hình có thể được lợi từ đặc điểm riêng của U01. Với mục tiêu đánh giá trên người chưa từng thấy, hãy đưa cả A và B vào cùng một tập. Tuy nhiên, nếu sản phẩm luôn phục vụ **người dùng đã có lịch sử** và dự đoán những lần tương tác tiếp theo, chia theo thời gian **trong phạm vi người dùng** có thể sát mục tiêu hơn. Cách chia phải phản ánh tình huống thật.

### 2.3. Chia theo thời gian

Với dự báo nhu cầu, giá, sự cố hệ thống hoặc kết quả học trong tương lai, cần giữ thứ tự thời gian:

```text
Quá khứ                                          Tương lai
│--------------------│-----------│--------------------│
        TRAIN             VALIDATION         TEST
            thời điểm chốt 1   thời điểm chốt 2
```

Huấn luyện trên giai đoạn trước, điều chỉnh trên giai đoạn tiếp theo và kiểm thử trên khoảng thời gian sau cùng. Trong bài toán có nhãn hình thành sau một **khoảng dự báo** (ví dụ “có bỏ học trong 14 ngày tới không?”), còn phải xét khoảng thời gian cần chờ nhãn và có thể cần **khoảng đệm/loại bỏ mẫu gần ranh giới** (*gap/embargo*) để các cửa sổ mục tiêu không chồng lấn và không sử dụng nhãn chưa thể biết tại thời điểm huấn luyện.

Một cách đánh giá ổn định hơn là **kiểm định tiến theo thời gian** (*rolling/forward validation*): dùng nhiều mốc thời gian và đo trên từng giai đoạn tương lai liên tiếp. Điều này giúp phát hiện mô hình chỉ phù hợp với một khoảng thời gian thuận lợi.

### 2.4. So sánh các cách chia

| Tình huống triển khai | Cách chia thường phù hợp | Điều cần kiểm tra |
|---|---|---|
Phân loại các ví dụ độc lập cùng phân phối | Ngẫu nhiên, có thể phân tầng theo lớp | Tỷ lệ lớp, bản ghi trùng và nguồn dữ liệu |
| Dự đoán cho người dùng, thiết bị hoặc tài liệu mới | Theo nhóm định danh thực thể | Không có cùng thực thể hoặc bản gần trùng qua các tập |
| Dự đoán những sự kiện tương lai | Theo thời gian, có thể dùng rolling validation | Đặc trưng và nhãn có thực sự tồn tại trước mốc dự đoán |
| Dự báo cho khu vực địa lý chưa thấy | Theo vùng/nhóm không gian phù hợp | Dữ liệu ở vùng lân cận có gây tương quan mạnh không |
| Nhiều người dùng và nhiều thời điểm | Kết hợp nhóm, thời gian theo mục tiêu sản phẩm | Mục tiêu là người mới, thời điểm mới hay cả hai |

Không có chiến lược chia nào luôn tối ưu. Cách chia tốt là cách tái hiện được sự không chắc chắn mà chương trình sẽ gặp khi vận hành.

## 3. Tập kiểm định giúp chọn mô hình như thế nào?

**Tham số** là giá trị được thuật toán học từ dữ liệu train, chẳng hạn các trọng số của hồi quy logistic. **Siêu tham số** là lựa chọn điều khiển việc học, chẳng hạn độ mạnh điều chuẩn, số cây, độ sâu cây hoặc tốc độ học. Validation giúp so sánh các lựa chọn đó.

Giả sử huấn luyện ba mô hình và đo F1 trên cùng tập validation:

| Cấu hình | F1 trên train | F1 trên validation | Nhận xét |
|---|---:|---:|---|
| A: quá đơn giản | 0,69 | 0,67 | Có thể thiếu khớp |
| B: vừa phải | 0,91 | 0,86 | Ứng viên tốt trong ví dụ này |
| C: quá phức tạp | 0,99 | 0,74 | Có dấu hiệu quá khớp |

Các con số là **minh họa**, không phải kết quả thí nghiệm. Nếu chỉ nhìn train, C có vẻ tốt nhất; nhưng xét khả năng khái quát qua validation, B phù hợp hơn.

Lưu ý: khi thử quá nhiều phương án dựa trên cùng validation, đội phát triển có thể dần **quá khớp với validation**. Vì thế nên ghi nhận các lần thử, ưu tiên giả thuyết có căn cứ và để test ở ngoài vòng lặp lựa chọn.

### 3.1. Kiểm định chéo (cross-validation)

Khi dữ liệu ít, một lần chia validation có thể gây kết quả thiếu ổn định. **K-fold cross-validation** chia phần dữ liệu dùng để phát triển thành `K` phần. Mỗi lượt giữ một phần làm validation và huấn luyện trên `K-1` phần còn lại.

\[
\widehat{M}_{CV}=\frac{1}{K}\sum_{j=1}^{K}M_j,
\]

với `M_j` là chỉ số trên phần kiểm định ở lượt `j`. Đây là giá trị trung bình theo các lượt; nên xem cả độ biến thiên, số lượng ví dụ và mức độ độc lập của từng phần.

Ví dụ `K=5`:

```text
Lượt 1   VAL  | TRAIN | TRAIN | TRAIN | TRAIN
Lượt 2   TRAIN| VAL   | TRAIN | TRAIN | TRAIN
Lượt 3   TRAIN| TRAIN | VAL   | TRAIN | TRAIN
Lượt 4   TRAIN| TRAIN | TRAIN | VAL   | TRAIN
Lượt 5   TRAIN| TRAIN | TRAIN | TRAIN | VAL
```

Điểm test cuối cùng vẫn cần giữ riêng nếu mục tiêu là ước lượng độc lập sau khi chọn cấu hình. Với dữ liệu theo nhóm hãy dùng cách chia fold tôn trọng nhóm; với chuỗi thời gian hãy dùng các fold theo chiều thời gian. K-fold ngẫu nhiên không được mặc định phù hợp cho mọi bài toán.

Nếu cần so sánh rất nhiều siêu tham số và muốn có ước lượng đánh giá ít thiên lệch hơn trong dữ liệu nhỏ, có thể xem xét **nested cross-validation**: vòng trong chọn cấu hình, vòng ngoài ước lượng kết quả của toàn bộ quy trình lựa chọn. Chi phí tính toán cao hơn nhưng tách rõ hai mục tiêu.

### 3.2. Chọn thước đo phù hợp

Các tập validation và test chỉ có ý nghĩa khi chỉ số phản ánh đúng mục tiêu:

| Loại bài toán | Chỉ số ví dụ | Lưu ý |
|---|---|---|
Phân loại | Precision, recall, F1, ROC-AUC, PR-AUC | Khi lớp dương rất hiếm, cần chú ý precision/recall và PR-AUC |
| Hồi quy | MAE, RMSE | RMSE nhạy hơn với sai số lớn |
| Dự báo xác suất | Log loss, Brier score và độ hiệu chuẩn | Phân biệt dự đoán lớp với dự đoán xác suất đáng tin |
| Hệ thống ra quyết định theo chuỗi | Tổng phần thưởng, tỷ lệ thành công, vi phạm an toàn | Kiểm tra nhiều tình huống và điều kiện vận hành |

Trong phân loại, **ngưỡng** chuyển xác suất thành nhãn (ví dụ từ 0,5 lên 0,7) cũng là một lựa chọn mô hình; nếu cần điều chỉnh ngưỡng, hãy dùng validation, không dùng test.

## 4. Rò rỉ dữ liệu (data leakage) là gì?

**Rò rỉ dữ liệu trong học máy** xảy ra khi quá trình huấn luyện, chọn mô hình hoặc xây dựng đặc trưng tận dụng thông tin mà quy trình dự đoán thực tế hoặc phép đánh giá độc lập **không được phép có**. Hậu quả thường là chỉ số thử nghiệm đẹp một cách giả tạo và giảm mạnh khi triển khai.

Khái niệm này chủ yếu nói về **sai lệch trong học và đánh giá mô hình**. Nó khác với việc tiết lộ thông tin cá nhân hoặc sự cố bảo mật dữ liệu, dù một hệ thống có thể gặp cả hai vấn đề.

### 4.1. Rò rỉ từ mục tiêu hoặc tương lai (target/look-ahead leakage)

Ví dụ: dự đoán người học có vượt qua bài kiểm tra ngày thứ Sáu hay không bằng biến “số lần làm lại bài kiểm tra cho đến khi đạt”. Biến này chứa thông tin chỉ xuất hiện **sau** kết quả cần dự đoán. Mô hình sẽ rất chính xác trong dữ liệu lịch sử nhưng không thể dùng biến ấy vào tối Chủ nhật trước kỳ thi.

Một số dấu hiệu:

- Đặc trưng được tổng hợp bằng cửa sổ thời gian kéo dài qua mốc dự đoán.
- Trường dữ liệu chỉ được hệ thống cập nhật sau khi nhãn đã xảy ra (ví dụ `resolution_status` sau khi sự cố được xử lý).
- Các phép gộp, thống kê hoặc nối bảng dùng bản ghi phát sinh trong tương lai.
- Một đặc trưng là bản mã hóa trực tiếp hoặc gián tiếp của nhãn, kể cả khi tên trường không nói rõ.

**Nguyên tắc:** viết rõ thời điểm cần đưa ra dự đoán `t_0`. Mỗi đặc trưng phải có thể thu thập và sẵn sàng trước hoặc đúng `t_0`; thời điểm sự kiện xảy ra chưa chắc trùng với thời điểm dữ liệu được ghi nhận trong hệ thống.

### 4.2. Rò rỉ khi tiền xử lý trước khi chia

Một cách làm sai phổ biến là chuẩn hóa, điền dữ liệu thiếu, chọn đặc trưng hoặc biến đổi dữ liệu dựa trên **toàn bộ dữ liệu** rồi mới chia train/validation/test.

Ví dụ chuẩn hóa với trung bình `\mu` và độ lệch chuẩn `\sigma`:

\[
z=\frac{x-\mu}{\sigma}.
\]

Nếu `\mu` và `\sigma` được tính từ cả test, một phần thông tin thống kê của test đã ảnh hưởng đến quá trình học. Dù không đọc trực tiếp nhãn test, kết quả đánh giá vẫn không còn thuần độc lập.

**Cách làm đúng:** chia dữ liệu trước, học mọi phép biến đổi có tham số từ tập train của mỗi lượt huấn luyện, sau đó chỉ **áp dụng** phép biến đổi đã học lên validation và test.

Các thao tác cần chú ý:

| Thao tác | Nguy cơ | Cách tổ chức |
|---|---|---|
Chuẩn hóa, điền thiếu, PCA | Thống kê hoặc trục biểu diễn bị ảnh hưởng bởi validation/test | `fit` trên train, `transform` trên các tập còn lại |
| Chọn đặc trưng theo tương quan với nhãn | Nhãn test tác động gián tiếp đến bộ đặc trưng | Chọn đặc trưng trong train và từng fold; dùng validation để so sánh cấu hình |
| Mã hóa mục tiêu (*target encoding*) | Thông tin nhãn rò vào đặc trưng, thậm chí ngay trong train | Mã hóa theo fold, tránh dùng nhãn của chính hàng cần mã hóa |
| Tăng mẫu/SMOTE | Ví dụ tổng hợp và hàng gốc có thể rơi vào cả train lẫn test | Chia trước; chỉ lấy mẫu lại bên trong phần train của từng fold |
| Tạo từ điển hoặc học vector biểu diễn từ toàn bộ tập thử nghiệm | Phụ thuộc không được công bố vào dữ liệu cần đánh giá | Xác định rõ phạm vi dữ liệu được phép học; quản lý phiên bản mô hình tiền huấn luyện |

Các phép biến đổi hoàn toàn cố định, không học tham số từ dữ liệu (ví dụ chuyển độ C sang độ F theo công thức), không gây kiểu rò rỉ thống kê này. Vấn đề nằm ở **thông tin được học từ đâu và sử dụng khi nào**.

### 4.3. Rò rỉ do trùng lặp, quan hệ nhóm và nguồn thu thập

Những trường hợp điển hình:

- Nhiều hàng cùng người, thiết bị, khách hàng hoặc bệnh nhân trải sang các tập.
- Hai ảnh gần trùng, hai đoạn mã có cùng nguồn, hai văn bản sao chép ở các tập khác nhau.
- Bản ghi train và test tạo từ những cửa sổ thời gian chồng lấn.
- Cùng một nhãn được lặp nhiều lần qua các bản ghi tương quan mạnh.
- Dữ liệu được thu từ nhiều đợt khảo sát, nhưng việc chia ngẫu nhiên khiến mô hình học dấu vết đặc trưng của đợt thu thập thay cho quy luật cần dự đoán.

Để khắc phục, xác định **đơn vị độc lập thực sự** như người dùng, phiên làm việc, tài liệu gốc hoặc giai đoạn thời gian. Sau đó thiết kế phân chia theo đơn vị ấy và kiểm tra trùng lặp cả chính xác lẫn gần trùng khi cần.

### 4.4. Rò rỉ qua việc liên tục xem điểm test

Giả sử nhóm phát triển thử 50 cách tạo đặc trưng, mỗi lần đều nhìn điểm test rồi giữ lại phương án tốt nhất. Khi đó họ đã gián tiếp tối ưu hóa theo test, dù mã nguồn không hề gọi `fit(X_test, y_test)`. Đây là **test contamination** hoặc “quá khớp với bộ kiểm thử”.

Tập test là một nguồn thông tin hữu hạn. Một lần đánh giá cuối cùng theo quy trình đã định giúp bảo toàn vai trò của nó. Nếu cần lặp lại nhiều vòng cải tiến sau khi đã xem kết quả, nên công khai điều đó và chuẩn bị phép đánh giá độc lập mới.

## 5. Ví dụ thực hành: Chia theo người dùng và tiền xử lý an toàn

Đoạn Python sau dùng `scikit-learn` để minh họa quy trình train–validation–test, không lấy dữ liệu từ người dùng thật. Mỗi nhóm gồm sáu hàng; các nhóm được phân chia độc lập. Dữ liệu và nhãn là **giả lập**, nên kết quả F1 không chứng minh chất lượng cho một hệ thống thực tế.

```python
import numpy as np
from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

# 100 nhóm; mỗi nhóm có 6 bản ghi.
X, y = make_classification(
    n_samples=600,
    n_features=8,
    n_informative=5,
    n_redundant=1,
    random_state=42,
)
groups = np.repeat(np.arange(100), 6)

# 1) Giữ riêng 20% nhóm để kiểm thử cuối cùng.
test_split = GroupShuffleSplit(
    n_splits=1, test_size=0.20, random_state=42
)
trainval_idx, test_idx = next(
    test_split.split(X, y, groups=groups)
)

# 2) Trong 80% nhóm còn lại, lấy 25% làm validation.
# Kết quả tổng thể: khoảng 60% train, 20% val, 20% test.
validation_split = GroupShuffleSplit(
    n_splits=1, test_size=0.25, random_state=11
)
train_local, val_local = next(
    validation_split.split(
        X[trainval_idx],
        y[trainval_idx],
        groups=groups[trainval_idx],
    )
)
train_idx = trainval_idx[train_local]
val_idx = trainval_idx[val_local]

assert set(groups[train_idx]).isdisjoint(set(groups[val_idx]))
assert set(groups[train_idx]).isdisjoint(set(groups[test_idx]))
assert set(groups[val_idx]).isdisjoint(set(groups[test_idx]))

# 3) Thử siêu tham số trên validation.
best_C, best_f1 = None, -1.0

def build_model(C):
    # StandardScaler được fit CHỈ trên dữ liệu truyền vào fit().
    return Pipeline([
        ("scale", StandardScaler()),
        ("model", LogisticRegression(C=C, max_iter=1000)),
    ])

for C in [0.1, 1.0, 10.0]:
    candidate = build_model(C)
    candidate.fit(X[train_idx], y[train_idx])
    val_f1 = f1_score(y[val_idx], candidate.predict(X[val_idx]))
    if val_f1 > best_f1:
        best_f1, best_C = val_f1, C

# 4) Đã chốt cấu hình: huấn luyện lại trên train + val.
final_model = build_model(best_C)
final_model.fit(X[trainval_idx], y[trainval_idx])

# 5) Chỉ bây giờ mới sử dụng tập test.
test_f1 = f1_score(y[test_idx], final_model.predict(X[test_idx]))
print("C đã chọn:", best_C)
print("F1 trên validation:", round(best_f1, 3))
print("F1 trên test:", round(test_f1, 3))
```

Trong `Pipeline`, bước `StandardScaler` học trung bình và độ lệch chuẩn từ đúng các hàng đưa vào `fit`, còn bước `predict` tự áp dụng cách biến đổi đó cho tập mới. Cấu trúc này giúp tránh lỗi phổ biến: tự chuẩn hóa toàn bộ bảng dữ liệu một lần trước khi tách.

Điểm tinh tế của ví dụ:

1. **Tách nhóm trước:** bản ghi của một mã nhóm không đồng thời xuất hiện ở hai tập.
2. **Tối ưu trên validation:** giá trị `C` của hồi quy logistic được chọn bằng `F1` validation; tập test không tham gia.
3. **Huấn luyện lại sau khi chọn:** mô hình cuối cùng dùng toàn bộ phần train + validation để ước lượng các tham số; đây là cách làm hợp lệ nếu quy trình lựa chọn đã chốt trước khi xem test.
4. **Kiểm thử độc lập:** `test_f1` đo trên nhóm mà quy trình xây dựng mô hình không được xem.

Để đánh giá bài toán thực, cần thay dữ liệu tổng hợp bằng dữ liệu có nhãn hợp lệ, chọn cách chia đúng với mục tiêu sản phẩm và kiểm tra thêm các đặc trưng chỉ có sau thời điểm dự đoán. Chia nhóm không tự động xử lý được rò rỉ theo thời gian.

## 6. Cơ sở dữ liệu và thời điểm sẵn có của thông tin

Trong phần mềm thật, đặc trưng thường được tạo bằng câu truy vấn SQL, tác vụ ETL hoặc API tới những dịch vụ khác. Lỗi rò rỉ có thể xảy ra từ **logic ghép dữ liệu**, không phải từ thư viện học máy.

Hãy phân biệt:

- **`event_time`:** thời điểm sự kiện xảy ra trong thế giới thực.
- **`available_time`:** thời điểm hệ thống thực sự nhận được, xử lý và có thể dùng dữ liệu.
- **`prediction_time`:** thời điểm phải đưa ra dự đoán.

Một bản ghi sự kiện xảy ra lúc 08:00 nhưng đến 10:00 mới được đồng bộ. Nếu hệ thống phải dự đoán lúc 09:00, bản ghi đó **không được phép** có mặt trong đặc trưng, dù `event_time` nhỏ hơn 09:00.

Ví dụ truy vấn theo thời điểm:

```sql
-- Chỉ đếm sự kiện đã xảy ra VÀ đã sẵn sàng khi dự đoán.
SELECT COUNT(*) AS completed_events
FROM learning_events
WHERE user_id = :user_id
  AND event_time < :prediction_time
  AND available_time <= :prediction_time;
```

Trong triển khai thực tế, nên dùng phép nối **theo thời điểm** (*point-in-time join*) để gắn mỗi bản ghi huấn luyện với phiên bản đặc trưng có hiệu lực và có sẵn tại thời điểm dự đoán tương ứng. Một phép nối thông thường chỉ dựa vào `user_id` có thể vô tình gắn giá trị mới nhất của hôm nay vào dữ liệu huấn luyện của nhiều tháng trước.

### 6.1. Ví dụ phân biệt đặc trưng hợp lệ và rò rỉ

Mục tiêu: lúc 20:00 Chủ nhật, dự đoán người học có hoàn thành bài đánh giá vào thứ Sáu kế tiếp hay không.

| Trường dữ liệu | Có thể dùng lúc 20:00 Chủ nhật? | Giải thích |
|---|---|---|
Số bài luyện đã hoàn thành đến 19:59 Chủ nhật và đã đồng bộ | Có | Thông tin hiện hữu tại thời điểm dự đoán |
| Tỷ lệ đúng của các câu hỏi trong tuần trước | Có, nếu đã được cập nhật | Cần kiểm tra thời điểm dữ liệu sẵn có |
| Số lần làm lại bài đánh giá vào thứ Sáu | Không | Xảy ra sau mốc dự đoán |
| Trạng thái “đã đạt” do hệ thống cập nhật sau kỳ thi | Không | Là thông tin từ tương lai và gần với nhãn |
| Điểm trung bình của toàn bộ người dùng tính tại cuối tháng | Không dùng nguyên giá trị đó cho mốc Chủ nhật | Có thể chứa sự kiện phát sinh sau Chủ nhật |

Nguyên tắc “có thể biết tại thời điểm dự đoán” cần được diễn đạt bằng điều kiện dữ liệu cụ thể, sau đó kiểm tra bằng thử nghiệm hoặc truy vấn tự động.

## 7. Phân biệt chất lượng đánh giá và chất lượng khi triển khai

Ngay cả khi không có rò rỉ, kết quả test vẫn chỉ là **ước lượng trên một mẫu** của tình huống mà tập test đại diện. Cần xét thêm:

- **Phân bố thay đổi (distribution shift):** người dùng mới, nội dung mới hoặc cách ghi nhận sự kiện mới có thể khiến hiệu năng thay đổi.
- **Mẫu nhỏ và lớp hiếm:** điểm đo có thể dao động mạnh; nên báo kích thước từng lớp và khoảng tin cậy hoặc mức biến thiên nếu phù hợp.
- **Độc lập có điều kiện:** nếu nhiều ví dụ xuất phát từ cùng người hoặc phiên, khoảng tin cậy tính như các ví dụ hoàn toàn độc lập có thể quá lạc quan.
- **Tính phù hợp của chỉ số:** accuracy cao có thể vô nghĩa khi gần như tất cả các trường hợp đều thuộc lớp âm.
- **Tính tái lập:** dữ liệu, phiên bản mã, hạt giống ngẫu nhiên, cấu hình tiền xử lý, mô hình và tiêu chí cần được ghi nhận.

Trong vận hành, nên giám sát thống kê đặc trưng đầu vào, tỷ lệ thiếu dữ liệu, độ trễ suy luận và chất lượng khi nhãn thực tế đến sau. Nếu nhãn có độ trễ, không được diễn giải sự thiếu vắng nhãn vừa xảy ra thành “dự đoán sai”.

### 7.1. Gắn quy trình với hệ thống khoa học máy tính

```mermaid
flowchart LR
    A["Cơ sở dữ liệu và nhật ký sự kiện"] --> B["Tạo snapshot theo thời điểm"]
    B --> C["Chia train / validation / test"]
    C --> D["Pipeline tiền xử lý + học mô hình"]
    D --> E["Đánh giá và lưu phiên bản"]
    E --> F["Dịch vụ dự đoán qua API"]
    F --> G["Ứng dụng sử dụng kết quả"]
    G --> H["Ghi nhận phản hồi, kiểm tra chất lượng"]
    H --> A
```

Cách xây dựng này liên quan đến nhiều kiến thức nền tảng:

| Khái niệm khoa học máy tính | Vai trò trong quy trình |
|---|---|
| **Biểu diễn thông tin** | Xác định một hàng, một nhãn, một đặc trưng và thời điểm sẵn có có nghĩa gì |
| **Logic và điều kiện** | Diễn đạt điều kiện lọc, thời điểm cắt, quyền sử dụng dữ liệu |
| **Thuật toán và cấu trúc dữ liệu** | Chia tập, lấy mẫu, tạo fold, lưu chỉ mục, phát hiện trùng lặp |
| **Độ phức tạp** | K-fold với `K` lượt huấn luyện làm tăng chi phí so với một lần huấn luyện; mỗi cấu hình thử thêm cũng tăng chi phí |
| **Cơ sở dữ liệu** | Snapshot, khóa nhóm, truy vấn theo thời gian, kiểm soát dòng dữ liệu giữa các giai đoạn |
| **Hệ điều hành và mạng** | Quản lý tài nguyên CPU/GPU, bộ nhớ, tiến trình huấn luyện, kết nối API và thời gian trễ dữ liệu |

Với `K` fold và `H` cấu hình cần thử, một quá trình kiểm định chéo đơn giản có thể yêu cầu khoảng `K \times H` lần `fit` (chưa kể huấn luyện lại). Đó là lý do cần thiết kế thử nghiệm có mục đích, lưu kết quả và tái sử dụng dữ liệu/phép biến đổi hợp lệ khi phù hợp.

## 8. Quy trình kiểm soát rò rỉ trước khi công bố kết quả

Có thể sử dụng bảng kiểm sau trong mỗi dự án AI:

| Câu hỏi kiểm tra | Bằng chứng cần có |
|---|---|
Mục tiêu dự đoán và thời điểm dự đoán đã được định nghĩa chưa? | Mô tả nhãn, thời điểm cắt và khoảng dự báo |
| Tập dữ liệu đại diện cho trường hợp sẽ gặp khi triển khai không? | Lý do chọn chia ngẫu nhiên, theo nhóm, thời gian hoặc kết hợp |
| Cùng thực thể hoặc bản gần trùng có xuất hiện ở nhiều tập không? | Kiểm tra khóa nhóm, trùng lặp và nguồn gốc |
| Mỗi đặc trưng có sẵn tại thời điểm dự đoán không? | Kiểm tra `event_time`, `available_time` và truy vấn tạo đặc trưng |
| Tiền xử lý có học thông số từ validation/test không? | Pipeline cho phép `fit` chỉ trên train của từng lượt |
| Tăng mẫu, chọn đặc trưng, mã hóa theo nhãn có nằm trong fold huấn luyện không? | Cấu hình và kiểm tra luồng xử lý của từng fold |
| Đã chọn chỉ số chính, ngưỡng và cấu hình trước khi xem test chưa? | Ghi nhận kế hoạch thử nghiệm, siêu tham số và lần đánh giá cuối |
| Kết quả có được tái tạo không? | Phiên bản dữ liệu, mã nguồn, môi trường, hạt giống và mô hình đã lưu |
| Đã đánh giá các nhóm và điều kiện vận hành quan trọng chưa? | Kết quả theo thời gian, nhóm, lớp hiếm và mốc tham chiếu |

Khi phát hiện rò rỉ, không nên chỉ xóa một cột nghi ngờ rồi giữ lại điểm test cũ. Cần xác định **rò rỉ bắt đầu từ bước nào**, tái tạo tập dữ liệu và các bước huấn luyện chịu ảnh hưởng, sau đó đánh giá lại trên tập độc lập phù hợp. Nếu đã dùng test nhiều lần để tối ưu, hãy ghi rõ giới hạn của kết quả và chuẩn bị phép đánh giá mới.

## 9. Ba tình huống cần phân tích

**Tình huống A — điền giá trị thiếu:** Một nhà phát triển dùng trung bình tuổi tính trên toàn bộ 10.000 hàng để điền tuổi thiếu, rồi mới chia train/test. Đây là rò rỉ **thống kê từ test** vì trung bình phụ thuộc cả những hàng sẽ được dùng để đánh giá. Sửa bằng cách chia trước, tính trung bình trên train và áp dụng giá trị đó cho test.

**Tình huống B — cùng thiết bị:** Các cảm biến từ cùng một máy được đo liên tục và chia ngẫu nhiên theo giây. Dự đoán trên giây tiếp theo của cùng máy có thể là một bài toán hợp lệ, nhưng kết quả sẽ không chứng minh được khả năng hoạt động trên **máy mới**. Nếu mục tiêu là máy mới, cần chia theo mã máy và kiểm tra trên máy chưa xuất hiện ở train.

**Tình huống C — dự báo quá khứ bằng dữ liệu cập nhật hôm nay:** Một mô hình dự đoán lỗi máy chủ vào thứ Hai dựa trên bảng `server_status` được xuất ra vào thứ Sáu. Trường “đã sửa lỗi” vào thứ Ba có thể phản ánh hậu quả của sự kiện thứ Hai. Cần xây dựng snapshot theo thời điểm dự báo và chỉ nối trạng thái đã sẵn có trước thời điểm đó.

Ba ví dụ cho thấy kiểm soát rò rỉ là bài toán **ngữ nghĩa dữ liệu và thiết kế phép thử**, không chỉ là lời gọi hàm trong thư viện.

## 10. Kết luận: Xây dựng niềm tin vào kết quả mô hình

**Train** giúp thuật toán học tham số. **Validation** giúp nhà phát triển lựa chọn quy trình và cấu hình. **Test** cung cấp một phép đánh giá cuối cùng trên dữ liệu được giữ độc lập khỏi quá trình lựa chọn. Nếu còn dùng điểm test để sửa mô hình, không thể tiếp tục xem nó là phép đánh giá hoàn toàn độc lập.

**Rò rỉ dữ liệu** xuất hiện khi thông tin từ tương lai, nhãn mục tiêu, tập test, các thực thể trùng lặp hoặc các bước tiền xử lý lọt vào quá trình học/đánh giá vượt quá phạm vi cho phép. Phòng tránh bắt đầu bằng việc xác định **đúng thời điểm, đúng đơn vị độc lập và đúng quyền sử dụng thông tin**, tiếp theo mới là chọn cách chia, tổ chức pipeline và đo chỉ số.

Kỹ năng này là nền tảng cho mọi hệ thống AI đáng tin: hiểu một kết quả đo đã được tạo ra như thế nào và liệu nó có thực sự dự báo được điều sẽ xảy ra khi chương trình chạy ngoài thế giới thực.
