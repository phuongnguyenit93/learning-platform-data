# Tổ chức vòng lặp chọn mẫu, gán nhãn và cập nhật mô hình

Trong mô-đun **AI_MACHINE_LEARNING**, nhiều bài toán thực tế có rất ít dữ liệu đã gán nhãn nhưng lại có một lượng lớn dữ liệu chưa gán nhãn. Việc yêu cầu chuyên gia gán nhãn toàn bộ dữ liệu có thể tốn kém, chậm và khó mở rộng. Học bán giám sát (semi-supervised learning) tận dụng cả dữ liệu có nhãn và dữ liệu chưa có nhãn để cải thiện mô hình. Một quy trình hiệu quả thường cần tổ chức được vòng lặp chọn những mẫu đáng gán nhãn, thu nhận nhãn đáng tin cậy, cập nhật tập huấn luyện và đánh giá mô hình sau mỗi vòng.

Vòng lặp chọn mẫu và yêu cầu con người gán nhãn thường được gọi là **active learning**. Active learning bổ sung một cơ chế quyết định mẫu nào nên được gán nhãn tiếp theo; semi-supervised learning là nhóm phương pháp tận dụng dữ liệu chưa gán nhãn. Hai hướng có thể kết hợp: active learning chọn một số mẫu để nhận nhãn thật, trong khi mô hình bán giám sát có thể sử dụng phần dữ liệu chưa được chọn thông qua pseudo-labeling, consistency regularization hoặc phương pháp khác. Cần phân biệt nhãn do chuyên gia xác nhận với nhãn giả do mô hình tự tạo.

Bài thuộc chương **Học bán giám sát**, tập trung vào tổ chức vòng lặp chọn mẫu, gán nhãn và cập nhật mô hình. Nội dung trình bày kiến trúc vòng lặp, cách chọn mẫu theo độ bất định và độ đa dạng, quy trình quản lý chất lượng nhãn, cập nhật mô hình, đánh giá theo ngân sách gán nhãn và ví dụ Python mô phỏng quy trình human-in-the-loop.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của tập có nhãn, tập chưa nhãn, tập validation và tập test trong quy trình bán giám sát.
2. Mô tả vòng lặp chọn mẫu, yêu cầu gán nhãn, kiểm tra nhãn và cập nhật mô hình.
3. Phân biệt active learning, pseudo-labeling và các phương pháp bán giám sát.
4. Chọn mẫu theo uncertainty sampling, margin sampling hoặc entropy.
5. Kết hợp độ bất định với tính đa dạng và mức đại diện của mẫu.
6. Thiết kế batch gán nhãn phù hợp với ngân sách và năng lực chuyên gia.
7. Quản lý bất đồng, nhãn không chắc chắn, từ chối gán nhãn và sửa nhãn.
8. Cập nhật mô hình mà không làm rò rỉ thông tin validation/test.
9. Đánh giá hiệu quả theo số nhãn đã sử dụng, chất lượng mô hình và chi phí vận hành.
10. Xác định điều kiện dừng, theo dõi drift và tái khởi động vòng lặp khi dữ liệu thay đổi.

## 2. Bối cảnh: ít nhãn, nhiều dữ liệu chưa nhãn

Giả sử một nền tảng cần phân loại yêu cầu hỗ trợ thành các nhóm như thanh toán, tài khoản, giao hàng và lỗi kỹ thuật. Hệ thống có hàng chục nghìn yêu cầu cũ, nhưng chỉ một phần nhỏ đã được nhân viên phân loại. Gán nhãn toàn bộ kho dữ liệu cần nhiều giờ chuyên gia và có thể làm chậm dự án.

Ta có thể chia dữ liệu thành:

- **Tập có nhãn \(L\):** các mẫu đã được con người hoặc quy trình có thẩm quyền gán nhãn;
- **Tập chưa nhãn \(U\):** các mẫu có đặc trưng nhưng chưa có nhãn xác nhận;
- **Tập validation \(V\):** dữ liệu có nhãn dành để lựa chọn cấu hình, theo dõi tiến bộ và quyết định dừng;
- **Tập test \(T\):** dữ liệu có nhãn được giữ riêng để đánh giá cuối cùng.

Tập \(L\) thường nhỏ lúc bắt đầu. Tập \(U\) có thể lớn hơn nhiều. Mục tiêu của vòng lặp là chọn một phần tử trong \(U\) để chuyên gia gán nhãn, sau đó chuyển mẫu cùng nhãn đã xác nhận vào \(L\) và huấn luyện lại hoặc cập nhật mô hình.

### 2.1. Vì sao không chọn ngẫu nhiên toàn bộ mẫu?

Lấy mẫu ngẫu nhiên là baseline hữu ích và thường tạo tập nhãn đại diện tốt theo phân phối hiện tại. Tuy nhiên, nhiều mẫu ngẫu nhiên có thể rất giống nhau hoặc đã nằm ở vùng mô hình dự đoán chắc chắn. Trong khi đó, các mẫu gần ranh giới quyết định, thuộc nhóm hiếm hoặc đại diện cho vùng dữ liệu mới có thể đem lại nhiều thông tin hơn.

Active learning tìm cách ưu tiên những mẫu mà việc biết nhãn có khả năng cải thiện mô hình hoặc giảm bất định. Lựa chọn thông minh có thể giảm số nhãn cần thu thập, nhưng hiệu quả phụ thuộc chiến lược chọn mẫu, chất lượng oracle và mức phù hợp của mô hình.

### 2.2. Khi nào vòng lặp này phù hợp?

Vòng lặp chọn mẫu phù hợp khi:

- Có kho dữ liệu chưa gán nhãn đủ lớn;
- Nhãn cần chuyên gia hoặc quy trình xác minh có chi phí;
- Có thể gửi một batch mẫu cho người gán nhãn;
- Nhãn sau khi xác nhận có thể được đưa trở lại quy trình huấn luyện;
- Có cách đánh giá độc lập để kiểm tra mô hình.

Nếu nhãn gần như miễn phí, dữ liệu chưa nhãn ít hoặc quy trình chọn mẫu không thể tác động đến chi phí, lấy mẫu ngẫu nhiên có thể đơn giản và hiệu quả hơn.

## 3. Kiến trúc của vòng lặp

Một vòng lặp cơ bản gồm các thành phần:

1. **Khởi tạo tập nhãn:** lấy một tập nhỏ nhưng có độ bao phủ phù hợp;
2. **Huấn luyện:** fit mô hình trên dữ liệu có nhãn hiện tại, có thể kết hợp thuật toán bán giám sát;
3. **Chấm điểm tập chưa nhãn:** tính xác suất, độ bất định, khoảng cách hoặc tín hiệu đại diện;
4. **Chọn batch:** chọn những mẫu có giá trị thông tin cao và phù hợp với ngân sách;
5. **Gán nhãn:** gửi mẫu cho người gán nhãn hoặc oracle có thẩm quyền;
6. **Kiểm tra nhãn:** kiểm tra định dạng, hướng dẫn, bất đồng và trường hợp không xác định;
7. **Cập nhật dữ liệu:** thêm mẫu đã được xác nhận vào tập có nhãn;
8. **Cập nhật mô hình:** huấn luyện lại hoặc cập nhật theo chiến lược đã định;
9. **Đánh giá và quyết định:** đo hiệu quả, chi phí và quyết định tiếp tục hay dừng.

Quy trình có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Tập có nhãn ban đầu L"] --> B["Huấn luyện mô hình"]
    U["Kho dữ liệu chưa nhãn U"] --> C["Chấm điểm mẫu trong U"]
    B --> C
    C --> D["Chọn batch theo chiến lược"]
    D --> E["Người gán nhãn xác nhận"]
    E --> F["Kiểm tra và xử lý nhãn"]
    F --> G["Chuyển mẫu đã nhãn vào L"]
    G --> B
    B --> H["Đánh giá trên validation"]
    H --> I{"Đạt điều kiện dừng?"}
    I -->|Chưa| C
    I -->|Rồi| J["Khóa mô hình và đánh giá test"]
```

Tập test không tham gia chọn mẫu, huấn luyện, hiệu chỉnh ngưỡng hoặc quyết định dừng. Validation có thể được dùng trong suốt vòng lặp, nhưng cần lưu ý việc ra quyết định lặp lại dựa trên cùng một validation có thể làm quy trình dần thích nghi quá mức với tập đó.

### 3.1. Khởi tạo tập có nhãn

Tập ban đầu cần có đủ lớp hoặc đủ vùng dữ liệu quan trọng để mô hình có thể học. Nếu lấy một số ít mẫu hoàn toàn ngẫu nhiên, lớp hiếm có thể không xuất hiện.

Một số cách khởi tạo:

- Lấy mẫu phân tầng nếu đã có nhãn sơ bộ hoặc nguồn metadata đáng tin;
- Lấy mẫu ngẫu nhiên từ các nhóm nguồn, thời gian hoặc khu vực;
- Nhờ chuyên gia chọn một tập seed bao phủ các trường hợp điển hình;
- Kết hợp một phần ngẫu nhiên với một phần có chủ đích.

Không được dùng nhãn của tập test để bảo đảm seed có đủ lớp. Nếu có metadata được dùng để lấy mẫu phân tầng, cần ghi rõ nguồn và tránh dùng trường được tạo sau thời điểm dự đoán.

### 3.2. Tập chưa nhãn sau mỗi vòng

Khi một mẫu đã được chọn và gán nhãn, cần loại mẫu đó khỏi pool chưa nhãn để tránh hỏi lại. Nếu nhãn bị từ chối hoặc cần xác minh, mẫu có thể được đưa vào hàng chờ riêng thay vì tự động coi là đã gán nhãn.

Nên lưu trạng thái theo từng mẫu: chưa chọn, đã chọn, đang chờ, đã gán nhãn, cần adjudication, bị từ chối hoặc đã đưa vào huấn luyện. Trạng thái rõ ràng giúp tránh gán nhãn trùng và cho phép kiểm toán chi phí.

## 4. Phân biệt chọn mẫu, gán nhãn và pseudo-labeling

Ba hoạt động này có vai trò khác nhau.

| Hoạt động | Ai tạo nhãn? | Mục đích | Độ tin cậy |
|---|---|---|---|
| Gán nhãn thủ công | Chuyên gia/người gán nhãn | Tạo nhãn tham chiếu | Phụ thuộc hướng dẫn và kiểm soát chất lượng |
| Active learning | Thuật toán chọn mẫu; con người gán nhãn | Ưu tiên mẫu cần hỏi | Điểm chọn mẫu không phải nhãn |
| Pseudo-labeling | Mô hình dự đoán nhãn | Tận dụng thêm dữ liệu chưa nhãn | Có thể sai và cần kiểm soát |

Active learning không tự gán nhãn. Nó chọn mẫu để gửi cho oracle. Pseudo-labeling không cần người xác nhận từng mẫu, nhưng có nguy cơ củng cố lỗi dự đoán nếu mô hình quá tự tin hoặc dữ liệu ngoài phân phối.

Trong một hệ thống bán giám sát, có thể kết hợp hai cách: active learning thu thập nhãn thật cho vùng khó, còn pseudo-labeling tận dụng một phần mẫu mà mô hình dự đoán đủ tin cậy. Hai nguồn nhãn phải được lưu riêng để theo dõi nguồn gốc và trọng số huấn luyện.

## 5. Chọn mẫu theo độ bất định (uncertainty sampling)

Một chiến lược phổ biến là chọn những mẫu mà mô hình chưa chắc chắn về nhãn. Với mô hình phân loại trả xác suất lớp, ta có thể tính các thước đo sau.

### 5.1. Least confidence

Với xác suất dự đoán lớp cao nhất:

\[
p_{\max}(\mathbf{x})=\max_k P(Y=k\mid\mathbf{x}),
\]

độ bất định theo least confidence có thể định nghĩa:

\[
U_{\mathrm{LC}}(\mathbf{x})=1-p_{\max}(\mathbf{x}).
\]

Mẫu có xác suất lớp cao nhất thấp sẽ được ưu tiên. Cách này dễ tính, nhưng chỉ nhìn xác suất lớn nhất và có thể bỏ qua phân bố của các lớp còn lại.

### 5.2. Margin sampling

Gọi \(p_{(1)}\) và \(p_{(2)}\) là hai xác suất lớn nhất. Margin:

\[
M(\mathbf{x})=p_{(1)}-p_{(2)}.
\]

Mẫu có margin nhỏ là mẫu mà hai lớp dẫn đầu có mức hỗ trợ gần nhau. Có thể chọn theo margin tăng dần.

Margin sampling thường hữu ích khi sự nhầm lẫn chủ yếu xảy ra giữa hai lớp. Với nhiều lớp, cần xem thêm các xác suất còn lại nếu chúng phân tán đáng kể.

### 5.3. Entropy sampling

Entropy của phân phối xác suất:

\[
H(\mathbf{x})=
-\sum_{k=1}^{K}p_k(\mathbf{x})\log p_k(\mathbf{x}).
\]

Entropy cao khi xác suất phân tán trên nhiều lớp và thấp khi một lớp chiếm ưu thế. Chọn các mẫu có entropy cao là một cách ưu tiên những dự đoán bất định.

Có thể chuẩn hóa entropy bằng \(\log K\) để giá trị nằm trong khoảng từ 0 đến 1 khi có \(K\) lớp và xác suất hợp lệ.

### 5.4. So sánh các tiêu chí

| Chiến lược | Điểm ưu tiên | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Least confidence | \(1-p_{(1)}\) lớn | Đơn giản, dễ triển khai | Chỉ dựa vào xác suất cao nhất |
| Margin | \(p_{(1)}-p_{(2)}\) nhỏ | Tập trung vùng khó phân biệt giữa hai lớp | Có thể ít chú ý các lớp còn lại |
| Entropy | \(H(\mathbf{x})\) lớn | Xét toàn bộ phân phối lớp | Phụ thuộc chất lượng xác suất |
| Random sampling | Ngẫu nhiên | Baseline, giảm phụ thuộc mô hình | Có thể tốn nhãn ở vùng đã rõ |

### 5.5. Không đồng nhất bất định với giá trị thông tin

Một mẫu rất khó phân loại chưa chắc là mẫu hữu ích nhất. Nó có thể là dữ liệu lỗi, ngoài phạm vi, mơ hồ ngay cả với chuyên gia hoặc thuộc một vùng hiếm không ảnh hưởng nhiều đến mục tiêu.

Vì vậy, nên kết hợp uncertainty với kiểm tra chất lượng dữ liệu, mức đại diện, chi phí gán nhãn và khả năng hành động. Một chiến lược chỉ lấy các điểm bất định nhất có thể tập trung quá nhiều vào outlier hoặc các trường hợp không thể giải quyết bằng nhãn hiện tại.
## 6. Độ đa dạng và tính đại diện của batch

Nếu chọn toàn bộ batch chỉ theo uncertainty, nhiều mẫu có thể gần như trùng nhau. Ví dụ, một hệ thống có hàng nghìn câu yêu cầu hỗ trợ chỉ khác vài từ; chọn 100 câu bất định nhất có thể gửi cho người gán nhãn một tập gần lặp, làm lãng phí ngân sách.

Do đó, nhiều quy trình kết hợp **độ bất định** với **độ đa dạng** hoặc **tính đại diện**.

### 6.1. Diversity sampling

Diversity sampling tìm các mẫu khác nhau về đặc trưng hoặc biểu diễn. Một cách đơn giản:

1. Lấy một tập ứng viên có uncertainty cao;
2. Biểu diễn các ứng viên bằng vector đặc trưng hoặc embedding;
3. Chọn các điểm cách xa nhau trong không gian biểu diễn;
4. Giữ batch có độ bao phủ rộng hơn.

Có thể dùng farthest-first selection: chọn một điểm đầu tiên, sau đó lặp chọn điểm có khoảng cách nhỏ nhất tới tập đã chọn là lớn nhất. Cách này tạo độ phủ không gian, nhưng kết quả phụ thuộc metric và embedding.

### 6.2. Cluster-based sampling

Có thể phân cụm tập chưa nhãn hoặc tập ứng viên rồi chọn đại diện từ các cụm khác nhau. Ví dụ:

- Chọn một số mẫu bất định trong mỗi cụm;
- Phân bổ ngân sách theo kích thước cụm;
- Bảo đảm cụm nhỏ nhưng quan trọng vẫn có cơ hội được xem xét;
- Chọn mẫu gần centroid để đại diện hoặc xa centroid để khám phá vùng biên, tùy mục tiêu.

Chọn đúng một điểm gần centroid của mỗi cụm có thể bỏ qua các trường hợp khó. Chỉ chọn điểm xa centroid có thể ưu tiên outlier. Cần kết hợp với uncertainty và kiểm tra chất lượng.

### 6.3. Representativeness

Một mẫu có tính đại diện khi nó phản ánh một vùng có nhiều dữ liệu hoặc một nhóm quan trọng trong quần thể. Có thể ước lượng tính đại diện bằng mật độ lân cận, khoảng cách đến prototype hoặc trọng số theo cụm.

Độ bất định và tính đại diện trả lời hai câu hỏi khác nhau:

- Uncertainty: mô hình đang khó quyết định ở đâu?
- Representativeness: mẫu này đại diện cho bao nhiêu dữ liệu hoặc một vùng quan trọng nào?

Kết hợp hai tín hiệu có thể tránh việc chỉ hỏi nhãn cho những outlier rất bất thường.

### 6.4. Query by committee

Query by committee huấn luyện nhiều mô hình hoặc nhiều thành viên có cấu hình khác nhau. Mẫu được ưu tiên nếu các thành viên bất đồng về dự đoán.

Với phân loại, có thể đo disagreement bằng:

- Vote entropy trên nhãn dự đoán;
- KL divergence giữa phân phối dự đoán;
- Jensen–Shannon divergence;
- Query-by-committee variation ratio.

Ưu điểm là bất đồng giữa mô hình có thể phản ánh vùng mà dữ liệu chưa đủ để xác định ranh giới. Giới hạn là chi phí huấn luyện nhiều mô hình và sự đồng thuận giả nếu mọi thành viên cùng chia sẻ bias.

## 7. Chọn batch và phân bổ ngân sách gán nhãn

Trong thực tế, người gán nhãn thường xử lý theo batch thay vì một mẫu mỗi lần. Kích thước batch ảnh hưởng tới độ trễ, chi phí vận hành và khả năng cập nhật mô hình.

### 7.1. Batch lớn và batch nhỏ

| Batch nhỏ | Batch lớn |
|---|---|
| Có thể cập nhật mô hình thường xuyên | Giảm chi phí điều phối và chuyển giao |
| Vòng lặp phản hồi nhanh | Tận dụng năng lực xử lý theo lô |
| Có thể khai thác nhãn mới sớm | Có nguy cơ batch chứa nhiều mẫu tương tự |
| Tăng overhead của huấn luyện và quản lý | Mô hình dùng để chọn mẫu có thể đã cũ khi nhãn về |

Chọn batch size theo thời gian phản hồi của người gán nhãn, chi phí huấn luyện, tốc độ dữ liệu đến và mức thay đổi của mô hình.

### 7.2. Chọn mẫu theo ngân sách

Nếu ngân sách còn \(B\) lượt gán nhãn và chi phí mỗi mẫu khác nhau, không nên chỉ tối đa hóa số mẫu. Có thể đặt bài toán chọn tập \(Q\):

\[
\max_{Q} \sum_{x\in Q} value(x)
\]

với ràng buộc:

\[
\sum_{x\in Q} cost(x)\le B.
\]

Trong thực tế, giá trị thông tin của mẫu khó ước lượng chính xác. Có thể dùng uncertainty, diversity, mức độ quan trọng nghiệp vụ và chi phí gán nhãn làm proxy. Cần ghi lại giả định và đánh giá hiệu quả trên validation.

### 7.3. Phân bổ ngân sách theo lớp hoặc nhóm

Nếu có lớp hiếm, có thể đặt quota tối thiểu cho một số nhóm, nhưng cần nguồn thông tin hợp lệ để nhận diện nhóm đó. Có thể phân bổ theo:

- Nhóm nguồn dữ liệu;
- Loại yêu cầu hoặc danh mục;
- Cụm trong không gian biểu diễn;
- Vùng địa lý hoặc thời gian;
- Mức rủi ro nghiệp vụ.

Quota cần được kiểm tra để không tạo sai lệch quá lớn so với quần thể mục tiêu. Khi đánh giá, có thể cần trọng số hoặc tập test đại diện cho phân phối triển khai.

### 7.4. Khám phá ngẫu nhiên có kiểm soát

Một phần ngân sách nên dành cho lấy mẫu ngẫu nhiên hoặc khám phá vùng ít được chọn. Nếu chỉ dùng uncertainty, mô hình có thể tạo vòng lặp tự tập trung vào vùng mà nó đã coi là khó, bỏ qua các nhóm khác.

Một chiến lược hybrid có thể dành 70–90% batch cho mẫu theo chiến lược chủ động và phần còn lại cho mẫu ngẫu nhiên hoặc quota. Tỷ lệ cụ thể phải được thử nghiệm, không phải quy tắc cố định.

## 8. Quy trình gán nhãn và kiểm soát chất lượng

Giá trị của active learning phụ thuộc vào chất lượng nhãn được trả về. Nếu người gán nhãn không hiểu định nghĩa lớp hoặc thiếu dữ kiện, việc chọn đúng mẫu vẫn không cải thiện được mô hình.

### 8.1. Hướng dẫn gán nhãn

Trước khi bắt đầu, cần chuẩn bị:

- Định nghĩa từng lớp và phạm vi áp dụng;
- Tiêu chí phân biệt các lớp gần nhau;
- Ví dụ điển hình và phản ví dụ;
- Quy tắc xử lý trường hợp thiếu thông tin;
- Nhãn “không xác định”, “khác” hoặc “cần chuyên gia” nếu cần;
- Quy tắc phiên bản khi taxonomy thay đổi.

Hướng dẫn cần ngắn gọn nhưng đủ để hai người gán nhãn độc lập hiểu giống nhau.

### 8.2. Gán nhãn kép và adjudication

Với mẫu rủi ro cao hoặc nhãn khó, có thể yêu cầu hai người gán nhãn độc lập. Khi kết quả khác nhau:

1. Đưa mẫu vào hàng chờ bất đồng;
2. Kiểm tra hướng dẫn và thông tin gốc;
3. Chuyển cho người có thẩm quyền phân xử;
4. Ghi lại nhãn cuối, lý do và phiên bản quy tắc.

Không tự động coi nhãn đa số là đúng nếu người gán nhãn có mức chuyên môn khác nhau hoặc cùng hiểu sai hướng dẫn.

### 8.3. Đo mức đồng thuận

Với hai người gán nhãn, có thể dùng Cohen's kappa; với nhiều người hoặc dữ liệu thiếu nhãn, có thể xem Fleiss' kappa hoặc Krippendorff's alpha tùy thiết kế. Tỷ lệ đồng thuận thô cũng hữu ích nhưng không điều chỉnh mức đồng thuận ngẫu nhiên.

Các chỉ số đồng thuận cần được đọc cùng phân phối lớp, ma trận nhầm lẫn giữa người gán nhãn và loại trường hợp gây bất đồng. Kappa thấp có thể phản ánh hướng dẫn mơ hồ, lớp chồng lấp hoặc phân phối lớp lệch.

### 8.4. Gold examples và kiểm tra chất lượng

Chèn một số mẫu đã có nhãn chuẩn vào batch để kiểm tra chất lượng người gán nhãn. Những mẫu này không nên bị trình bày như mẫu mới cần huấn luyện. Có thể dùng chúng để phát hiện người gán nhãn bỏ qua hướng dẫn hoặc có xu hướng chọn một lớp quá thường xuyên.

### 8.5. Không chắc chắn và từ chối gán nhãn

Cho phép người gán nhãn đánh dấu “không đủ thông tin” hoặc “cần chuyên gia” nếu dữ liệu không hỗ trợ quyết định. Đây là tín hiệu hữu ích để:

- Cải thiện hướng dẫn;
- Bổ sung dữ liệu ngữ cảnh;
- Tách lớp mới;
- Loại mẫu không thuộc phạm vi;
- Xây dựng quy tắc abstain khi triển khai.

Không ép người gán nhãn đoán một nhãn chắc chắn cho mọi mẫu.

## 9. Cập nhật tập dữ liệu sau mỗi batch

Sau khi nhận nhãn, cần xử lý chúng như dữ liệu có nguồn gốc và trạng thái rõ ràng.

### 9.1. Lưu provenance

Mỗi nhãn nên có thông tin:

- ID mẫu và phiên bản dữ liệu;
- Nhãn ban đầu và nhãn cuối cùng;
- Người hoặc hệ thống gán nhãn;
- Thời điểm gán;
- Phiên bản hướng dẫn;
- Trạng thái review/adjudication;
- Lý do từ chối hoặc không xác định;
- Batch và vòng lặp đã chọn mẫu.

Provenance cho phép truy vết khi mô hình thay đổi hoặc nhãn bị sửa.

### 9.2. Chống trùng lặp và cập nhật đúng trạng thái

Trước khi thêm mẫu vào tập có nhãn:

1. Kiểm tra mẫu đã có nhãn thật chưa;
2. Kiểm tra có yêu cầu gán nhãn đang mở không;
3. Đối chiếu nhãn mới với nhãn cũ;
4. Xử lý nhãn sửa đổi theo chính sách phiên bản;
5. Chuyển trạng thái mẫu khỏi pool chưa nhãn;
6. Ghi nhận chi phí và thời gian.

Nếu cùng một mẫu xuất hiện nhiều lần do bản sao hoặc sự kiện lặp, cần quyết định gộp theo entity hoặc giữ riêng theo đơn vị quan sát.

### 9.3. Nhãn thay đổi theo thời gian

Một số nhãn phụ thuộc trạng thái mới nhất. Ví dụ, yêu cầu hỗ trợ ban đầu được phân loại “đang xử lý” nhưng sau khi điều tra được xác nhận là “lỗi thanh toán”. Cần xác định nhãn đại diện cho thời điểm nào và mục tiêu dự đoán là trạng thái tại thời điểm nào.

Không ghi đè lịch sử nhãn mà không giữ audit trail. Nếu taxonomy thay đổi, có thể cần ánh xạ nhãn cũ sang nhãn mới hoặc huấn luyện lại từ dữ liệu đã được chuẩn hóa.

## 10. Cập nhật mô hình sau khi nhận nhãn

Có ba cách cập nhật thường gặp.

### 10.1. Huấn luyện lại từ đầu

Mỗi vòng, kết hợp toàn bộ tập có nhãn mới nhất và fit lại mô hình.

Ưu điểm:

- Quy trình đơn giản và dễ tái lập;
- Không phụ thuộc trạng thái optimizer cũ;
- Dễ so sánh các phiên bản mô hình trên cùng dữ liệu.

Giới hạn:

- Chi phí có thể cao với mô hình lớn;
- Thời gian vòng lặp tăng khi dữ liệu tích lũy;
- Cần lưu pipeline và cấu hình cho từng vòng.

Với nhiều mô hình scikit-learn, retrain toàn bộ là baseline phù hợp.

### 10.2. Cập nhật tăng dần (incremental learning)

Một số estimator hỗ trợ `partial_fit`, cho phép cập nhật từ batch mới mà không huấn luyện lại toàn bộ.

Ưu điểm:

- Phù hợp luồng dữ liệu và batch liên tục;
- Có thể tiết kiệm thời gian;
- Giữ trạng thái mô hình giữa các vòng.

Giới hạn:

- Không phải mô hình nào cũng hỗ trợ;
- Thứ tự batch có thể ảnh hưởng kết quả;
- Cần quản lý lớp, optimizer và trạng thái;
- Khó tái lập hơn nếu không lưu đầy đủ checkpoint và thứ tự cập nhật.

Không gọi partial_fit cho estimator không hỗ trợ hoặc giả định rằng mọi mô hình đều có thể cập nhật an toàn.

### 10.3. Fine-tuning

Với mô hình lớn hoặc embedding model, có thể fine-tune từ checkpoint trước. Cần kiểm soát learning rate, số epoch, catastrophic forgetting và sự thay đổi phân phối. Có thể giữ một tập replay từ các vòng trước để tránh mô hình quên nhóm dữ liệu cũ.

### 10.4. Chọn chiến lược cập nhật

| Điều kiện | Chiến lược có thể thử |
|---|---|
| Dữ liệu vừa, estimator không hỗ trợ incremental | Retrain từ đầu |
| Luồng dữ liệu lớn, estimator hỗ trợ partial_fit | Incremental learning |
| Mô hình pretrained có biểu diễn hữu ích | Fine-tuning |
| Phân phối thay đổi mạnh | Retrain có kiểm soát, đánh giá theo thời gian |
| Cần tái lập và audit đơn giản | Lưu snapshot và retrain theo phiên bản |

Dù chọn cách nào, cần version hóa dữ liệu, nhãn, preprocessing, cấu hình và model artifact.

## 11. Kết hợp active learning với phương pháp bán giám sát

Active learning và semi-supervised learning có thể cùng dùng một pool dữ liệu chưa nhãn nhưng cần tách rõ vai trò.

### 11.1. Pseudo-labeling

Mô hình dự đoán nhãn cho một số mẫu chưa nhãn. Nếu độ tin cậy vượt ngưỡng, mẫu có thể được thêm vào tập huấn luyện với trạng thái pseudo-label.

Ví dụ:

\[
\hat y=\arg\max_k P(Y=k\mid x),
\]

chỉ thêm mẫu khi:

\[
\max_kP(Y=k\mid x)\ge\tau.
\]

Ngưỡng \(\tau\) càng cao thì số mẫu pseudo-label ít hơn nhưng thường đáng tin hơn theo score của mô hình. Tuy nhiên, xác suất không calibration hoặc mô hình sai có hệ thống có thể tạo pseudo-label sai với độ tự tin cao.

### 11.2. Tách nhãn thật và nhãn giả

Không gộp provenance của nhãn con người và pseudo-label. Có thể dùng trọng số khác nhau trong loss, ví dụ nhãn thật có trọng số 1 và pseudo-label có trọng số nhỏ hơn, hoặc dùng ngưỡng theo lớp.

Khi một mẫu pseudo-labeled sau đó được con người xác nhận, cần thay trạng thái nguồn nhãn thành human-verified và giữ lịch sử pseudo-label cũ để kiểm tra sai lệch.

### 11.3. Consistency regularization

Một số phương pháp bán giám sát yêu cầu mô hình đưa ra dự đoán nhất quán khi cùng một mẫu chưa nhãn được biến đổi nhẹ. Ý tưởng là dùng dữ liệu chưa nhãn để ràng buộc hình dạng hàm dự đoán, không cần gán nhãn thật cho từng mẫu.

Active learning có thể bổ sung nhãn cho các vùng mà consistency hoặc pseudo-labeling chưa đủ tin cậy. Tuy nhiên, biến đổi phải bảo toàn nhãn theo bài toán; augmentation không phù hợp có thể làm sai giả định nhất quán.

### 11.4. Graph-based methods

Có thể xây đồ thị lân cận giữa mẫu có nhãn và chưa nhãn, rồi lan truyền nhãn dựa trên cấu trúc đồ thị. Khi đó, active learning có thể ưu tiên các mẫu nằm ở vùng bất định hoặc có ảnh hưởng lớn tới nhiều nút khác.

Đồ thị có thể khuếch đại lỗi nếu cấu trúc lân cận không phù hợp hoặc các cụm chứa nhiều lớp. Cần kiểm tra chất lượng embedding, metric và mức đồng nhất nhãn trong vùng lân cận.

### 11.5. Một vòng lặp kết hợp

Một quy trình có thể gồm:

1. Fit mô hình trên nhãn thật hiện có;
2. Dùng phương pháp bán giám sát để tận dụng một phần pool chưa nhãn;
3. Ước lượng uncertainty trên các mẫu chưa được pseudo-label hoặc chưa đủ tin cậy;
4. Chọn batch để con người gán nhãn;
5. Xác nhận nhãn và cập nhật tập nhãn thật;
6. Tạo lại pseudo-label bằng mô hình mới;
7. Đánh giá trên validation độc lập.

Cần lưu riêng nhãn thật, pseudo-label, confidence, phiên bản mô hình sinh nhãn và thời điểm tạo.

## 12. Thiết kế validation, test và tránh leakage

Vòng lặp active learning có nhiều lần nhìn vào dữ liệu chưa nhãn và nhiều lần cập nhật mô hình. Nếu chia dữ liệu không đúng, kết quả đánh giá có thể quá lạc quan.

### 12.1. Vai trò từng tập

- **Labeled seed/train:** khởi đầu huấn luyện và tăng dần khi nhận nhãn;
- **Unlabeled pool:** nguồn mẫu được chọn;
- **Validation:** theo dõi metric, chọn chiến lược và quyết định dừng;
- **Test:** đánh giá cuối cùng, không tham gia vòng lặp.

Nếu dùng validation để so sánh nhiều chiến lược qua rất nhiều vòng, cần cân nhắc một validation phụ hoặc nested evaluation. Test phải được giữ kín cho tới khi đã khóa quy trình.

### 12.2. Không dùng nhãn test để chọn query

Nếu nhãn test được dùng để quyết định mẫu nào nên hỏi, hiệu quả query hoặc mô hình nào nên giữ, test đã trở thành một phần của quá trình phát triển. Điều này làm mất tính độc lập của đánh giá cuối.

### 12.3. Chia theo nhóm hoặc thời gian

Nếu nhiều mẫu thuộc cùng khách hàng, bệnh nhân, thiết bị hoặc tài liệu, cần chia theo group để tránh cùng thực thể xuất hiện ở cả train và test. Nếu dự đoán tương lai, nên dùng split theo thời gian.

Unlabeled pool cũng cần phản ánh quần thể mà hệ thống sẽ gặp. Nếu pool chứa dữ liệu tương lai, phải bảo đảm đặc trưng được dùng là những gì có sẵn tại thời điểm dự đoán.

### 12.4. Preprocessing trong pipeline

Imputer, scaler, encoder, feature selection và embedding fine-tuning phải được fit đúng phạm vi train. Không fit preprocessing trên validation/test nếu thống kê đó không có sẵn trong kịch bản triển khai. Nếu dùng unlabeled pool để học biểu diễn theo một phương pháp bán giám sát, cần ghi rõ đó là một phần của thuật toán và bảo đảm test vẫn không tham gia.

## 13. Đánh giá hiệu quả của vòng lặp

Không chỉ đánh giá mô hình cuối. Cần đánh giá toàn bộ quy trình chọn mẫu và gán nhãn.

### 13.1. Learning curve theo số nhãn

Vẽ metric validation/test theo số nhãn thật đã thu thập. Ví dụ:

- Macro F1 sau 100 nhãn;
- Macro F1 sau 200 nhãn;
- Macro F1 sau 400 nhãn;
- Macro F1 sau 800 nhãn.

So sánh active learning với random sampling trên cùng seed, cùng ngân sách và cùng tập đánh giá. Nếu active learning đạt cùng chất lượng với ít nhãn hơn, đó là bằng chứng về hiệu quả gán nhãn.

### 13.2. Metric theo bài toán

Với phân loại mất cân bằng, xem macro F1, balanced accuracy, recall theo lớp, precision và PR-AUC. Với hồi quy, dùng MAE, RMSE hoặc metric chi phí phù hợp. Nếu cần xác suất, đánh giá log loss, Brier score và calibration.

### 13.3. Hiệu quả theo chi phí

Ghi nhận:

- Số mẫu được chọn;
- Số mẫu thực sự được gán nhãn;
- Tỷ lệ từ chối hoặc không xác định;
- Thời gian trung bình mỗi mẫu;
- Số lần cần adjudication;
- Chi phí chuyên gia;
- Metric tăng thêm trên mỗi 100 nhãn.

Một chiến lược có metric cao hơn một chút nhưng yêu cầu nhiều giờ chuyên gia có thể không phù hợp với ngân sách.

### 13.4. Đánh giá theo lớp và nhóm

Một mô hình có macro metric tốt vẫn có thể thất bại ở một lớp rủi ro hoặc một nhóm dữ liệu mới. Theo dõi metric theo lớp, nguồn dữ liệu, thời gian, nhóm khách hàng và các phân đoạn nghiệp vụ quan trọng.

### 13.5. Độ ổn định của chiến lược chọn mẫu

Chạy nhiều seed hoặc nhiều lần chia dữ liệu. So sánh số nhãn cần thiết để đạt một mức metric mục tiêu và độ lệch kết quả. Nếu chiến lược chỉ tốt ở một seed, lợi ích có thể không ổn định.
## 14. Điều kiện dừng và quản trị vòng lặp

Không nên tiếp tục thu thập nhãn chỉ vì pool chưa nhãn còn mẫu. Vòng lặp cần có điều kiện dừng dựa trên chất lượng, ngân sách và giá trị biên của nhãn mới.

### 14.1. Dừng theo ngân sách

Dừng khi:

- Đã dùng hết ngân sách nhãn;
- Đã đạt số lượng mẫu hoặc giờ chuyên gia tối đa;
- Chi phí gán nhãn vượt ngưỡng;
- Batch tiếp theo không thể hoàn tất trong thời hạn dự án.

Đây là điều kiện rõ ràng, dễ kiểm toán. Cần ghi số mẫu đã chọn, số nhãn hợp lệ và số mẫu bị từ chối.

### 14.2. Dừng theo hiệu quả biên

Theo dõi mức cải thiện validation giữa các vòng:

\[
\Delta_t = score_t-score_{t-1}.
\]

Nếu mức cải thiện nhỏ hơn ngưỡng trong nhiều vòng liên tiếp, có thể dừng hoặc đổi chiến lược. Không nên dừng chỉ dựa trên một lần metric giảm nhẹ do nhiễu lấy mẫu.

### 14.3. Dừng theo độ bất định còn lại

Nếu phần lớn pool đã có độ bất định thấp, mô hình có thể đã học được ranh giới tương đối ổn định theo score hiện tại. Tuy nhiên, confidence thấp không đồng nghĩa dữ liệu không còn giá trị: có thể còn lớp hiếm hoặc vùng ngoài phân phối mà mô hình chưa hiểu.

Cần kết hợp uncertainty với kiểm tra coverage, drift và phân tích nhóm.

### 14.4. Dừng khi chất lượng nhãn không đạt

Nếu tỷ lệ bất đồng cao, nhiều mẫu bị từ chối hoặc nhãn thay đổi liên tục, cần tạm dừng để cải thiện taxonomy và hướng dẫn. Tiếp tục huấn luyện trên nhãn không nhất quán có thể làm mô hình kém hơn.

### 14.5. Dừng và khởi động lại khi phân phối thay đổi

Nếu dữ liệu mới khác đáng kể với dữ liệu đã dùng để huấn luyện, chiến lược query cũ có thể không còn phù hợp. Theo dõi drift của đặc trưng, embedding, tỷ lệ lớp và chất lượng dự đoán. Khi phát hiện thay đổi, có thể cần lấy mẫu khám phá mới, cập nhật hướng dẫn gán nhãn hoặc xây dựng lại seed set.

## 15. Ví dụ Python: vòng lặp active learning có người gán nhãn

Ví dụ sau mô phỏng bài toán phân loại ba lớp. Ta bắt đầu với một tập nhãn nhỏ, dùng entropy để ưu tiên mẫu bất định, dành một phần nhỏ batch cho lấy mẫu ngẫu nhiên, rồi cập nhật mô hình sau khi nhận nhãn.

Để có thể chạy ví dụ mà không cần hệ thống gán nhãn bên ngoài, dữ liệu tổng hợp giữ sẵn nhãn thật trong biến mô phỏng oracle. **Trong ứng dụng thực tế, thuật toán chọn mẫu không được truy cập nhãn pool; thay phần oracle bằng giao diện hoặc dịch vụ gán nhãn của chuyên gia.**

```python
import numpy as np

from sklearn.datasets import make_classification
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = make_classification(
    n_samples=2400,
    n_features=20,
    n_informative=9,
    n_redundant=4,
    n_classes=3,
    n_clusters_per_class=1,
    weights=[0.55, 0.30, 0.15],
    class_sep=1.0,
    random_state=42,
)

# Giữ test riêng để đánh giá cuối cùng.
X_development, X_test, y_development, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    stratify=y,
    random_state=7,
)

# Validation không được đưa vào pool hỏi nhãn.
X_pool_source, X_valid, y_pool_source, y_valid = train_test_split(
    X_development,
    y_development,
    test_size=0.20,
    stratify=y_development,
    random_state=9,
)

# Chỉ một phần nhỏ của nguồn phát triển có nhãn ban đầu.
X_labeled, X_pool, y_labeled, y_oracle_pool = train_test_split(
    X_pool_source,
    y_pool_source,
    test_size=0.85,
    stratify=y_pool_source,
    random_state=13,
)

rng = np.random.default_rng(23)
history = []

for round_id in range(8):
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(
            max_iter=2000,
            class_weight="balanced",
            random_state=42,
        ),
    )
    model.fit(X_labeled, y_labeled)

    valid_prediction = model.predict(X_valid)
    valid_macro_f1 = f1_score(
        y_valid,
        valid_prediction,
        average="macro",
    )

    history.append({
        "round": round_id,
        "labeled_count": len(X_labeled),
        "validation_macro_f1": valid_macro_f1,
    })
    print(history[-1])

    if len(X_pool) == 0 or round_id == 7:
        break

    # Tính entropy từ xác suất dự đoán trên pool chưa nhãn.
    probabilities = model.predict_proba(X_pool)
    entropy = -np.sum(
        probabilities * np.log(probabilities + 1e-12),
        axis=1,
    )

    batch_size = min(60, len(X_pool))
    exploration_size = min(
        batch_size,
        max(1, int(0.15 * batch_size)),
    )
    uncertainty_size = batch_size - exploration_size

    # Chọn phần lớn batch từ các mẫu có entropy cao.
    if uncertainty_size > 0:
        uncertain_indices = np.argsort(entropy)[-uncertainty_size:]
    else:
        uncertain_indices = np.array([], dtype=int)

    # Dành một phần batch cho khám phá ngẫu nhiên.
    remaining_indices = np.setdiff1d(
        np.arange(len(X_pool)),
        uncertain_indices,
        assume_unique=False,
    )
    if exploration_size > 0:
        random_indices = rng.choice(
            remaining_indices,
            size=exploration_size,
            replace=False,
        )
    else:
        random_indices = np.array([], dtype=int)

    selected_indices = np.concatenate([
        uncertain_indices,
        random_indices,
    ])
    rng.shuffle(selected_indices)

    X_selected = X_pool[selected_indices]

    # Mô phỏng chuyên gia trả nhãn.
    # Trong production, thay bằng kết quả đã được người gán nhãn xác nhận.
    y_selected = y_oracle_pool[selected_indices]

    X_labeled = np.concatenate([X_labeled, X_selected], axis=0)
    y_labeled = np.concatenate([y_labeled, y_selected], axis=0)

    # Loại các mẫu vừa được hỏi khỏi pool chưa nhãn.
    X_pool = np.delete(X_pool, selected_indices, axis=0)
    y_oracle_pool = np.delete(y_oracle_pool, selected_indices, axis=0)

# Huấn luyện mô hình cuối trên toàn bộ nhãn đã thu thập.
final_model = make_pipeline(
    StandardScaler(),
    LogisticRegression(
        max_iter=2000,
        class_weight="balanced",
        random_state=42,
    ),
)
final_model.fit(X_labeled, y_labeled)

# Chỉ đánh giá test sau khi đã khóa quy trình.
test_prediction = final_model.predict(X_test)
print("Final test macro F1:", f1_score(
    y_test,
    test_prediction,
    average="macro",
))
print(classification_report(y_test, test_prediction))
```

### 15.1. Đọc kết quả mô phỏng

- Mỗi vòng huấn luyện lại mô hình trên tập nhãn đã tích lũy;
- Entropy cao được dùng làm tín hiệu uncertainty;
- 15% batch được dành cho khám phá ngẫu nhiên;
- Nhãn của pool chỉ được truy cập sau khi mẫu đã được chọn, nhằm mô phỏng kết quả từ chuyên gia;
- Validation theo dõi tiến bộ nhưng không được thêm vào train;
- Test chỉ được dùng một lần ở bước đánh giá cuối.

Đây là ví dụ active learning có người gán nhãn trong bối cảnh có pool chưa nhãn. Nó chưa triển khai pseudo-labeling hoặc consistency regularization. Có thể thay estimator bằng một phương pháp bán giám sát, nhưng phải giữ nguyên nguyên tắc tách nguồn nhãn và kiểm soát test.

### 15.2. Đoạn chọn batch riêng

Nếu đã có mô hình và ma trận xác suất, có thể tách logic chọn batch thành hàm để kiểm thử:

```python
def select_entropy_batch(probabilities, batch_size, rng, explore_fraction=0.15):
    probabilities = np.asarray(probabilities)
    if probabilities.ndim != 2:
        raise ValueError("probabilities phải là ma trận n_samples x n_classes")

    n_samples = len(probabilities)
    if n_samples == 0 or batch_size <= 0:
        return np.array([], dtype=int)

    batch_size = min(batch_size, n_samples)
    entropy = -np.sum(
        probabilities * np.log(probabilities + 1e-12),
        axis=1,
    )

    n_random = min(
        batch_size,
        max(1, int(batch_size * explore_fraction)),
    )
    n_uncertain = batch_size - n_random

    uncertain = (
        np.argsort(entropy)[-n_uncertain:]
        if n_uncertain > 0
        else np.array([], dtype=int)
    )

    remaining = np.setdiff1d(
        np.arange(n_samples),
        uncertain,
        assume_unique=False,
    )
    random_part = (
        rng.choice(remaining, size=n_random, replace=False)
        if n_random > 0
        else np.array([], dtype=int)
    )

    selected = np.concatenate([uncertain, random_part])
    rng.shuffle(selected)
    return selected
```

Hàm nhận xác suất dự đoán và trả về chỉ số tương đối trong pool hiện tại. Trong hệ thống thực, cần lưu ID mẫu gốc cùng chỉ số để gửi đúng bản ghi cho người gán nhãn. Không dùng vị trí mảng làm định danh lâu dài vì thứ tự pool thay đổi sau mỗi vòng.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Gọi active learning là pseudo-labeling | Nhầm mẫu được hỏi với mẫu do mô hình tự gán | Lưu riêng nguồn nhãn và vai trò từng bước |
| Chỉ chọn mẫu có uncertainty cao nhất | Batch trùng lặp hoặc chứa nhiều outlier | Kết hợp diversity, representativeness và random exploration |
| Dùng xác suất chưa calibration như độ tin cậy tuyệt đối | Xếp hạng query có thể sai | Kiểm tra calibration và so sánh nhiều tiêu chí |
| Không có tập seed đủ bao phủ lớp | Mô hình ban đầu không học được lớp hiếm | Thiết kế seed có chủ đích và kiểm tra coverage |
| Người gán nhãn không có hướng dẫn thống nhất | Nhãn nhiễu và bất đồng cao | Viết guideline, gold examples và adjudication |
| Không lưu nguồn gốc nhãn | Không truy vết được lỗi hoặc thay đổi | Lưu annotator, thời điểm, guideline và trạng thái |
| Hỏi lại mẫu đã gán nhãn | Lãng phí ngân sách | Quản lý trạng thái pool và ID duy nhất |
| Dùng test để chọn query hoặc dừng | Test bị rò rỉ vào quá trình phát triển | Giữ test ngoài vòng lặp |
| Chỉ báo cáo metric cuối | Không biết chiến lược có tiết kiệm nhãn hay không | Vẽ learning curve theo số nhãn và chi phí |
| Cập nhật incremental không kiểm soát | Mô hình phụ thuộc thứ tự batch | Lưu checkpoint, thứ tự và baseline retrain |
| Thêm pseudo-label như nhãn thật | Lỗi tự củng cố qua vòng lặp | Tách provenance, dùng threshold và trọng số |
| Không dành ngân sách khám phá | Bỏ sót vùng dữ liệu mới hoặc lớp hiếm | Kết hợp quota hoặc random sampling |
| Không có điều kiện dừng | Chi phí tăng mà hiệu quả không cải thiện | Dùng ngân sách, hiệu quả biên và chất lượng nhãn |

## 17. Bài tập tự luyện

### Bài 1 – Tổ chức vòng lặp

Một nhóm có 600 mẫu đã gán nhãn và 40.000 mẫu chưa nhãn. Mỗi tuần, hai chuyên gia có thể xử lý tối đa 250 mẫu.

1. Xác định các tập seed, pool, validation và test.
2. Đề xuất kích thước batch và lịch cập nhật mô hình.
3. Nêu trạng thái cần lưu cho mỗi mẫu được gửi gán nhãn.
4. Đề xuất điều kiện dừng theo ngân sách và chất lượng.

### Bài 2 – Chọn mẫu theo uncertainty

Một mô hình dự đoán ba lớp cho ba mẫu:

\[
p(x_1)=(0.90,0.06,0.04),
\]
\[
p(x_2)=(0.48,0.47,0.05),
\]
\[
p(x_3)=(0.34,0.33,0.33).
\]

1. Mẫu nào có least confidence lớn nhất?
2. Mẫu nào có margin nhỏ nhất?
3. Mẫu nào có entropy lớn nhất?
4. Vì sao ba tiêu chí có thể xếp hạng khác nhau?
5. Có nên chọn cả ba nếu batch size bằng ba không?

### Bài 3 – Diversity và batch

Một batch có 30 mẫu nhưng 24 mẫu đến từ cùng một nhóm câu hỏi gần như giống nhau.

1. Vì sao uncertainty sampling có thể tạo batch như vậy?
2. Đề xuất cách kết hợp clustering hoặc diversity.
3. Vì sao chỉ chọn mẫu xa nhau nhất cũng chưa đủ?
4. Thiết kế tỷ lệ giữa query chủ động và khám phá ngẫu nhiên.

### Bài 4 – Kiểm soát chất lượng nhãn

Hai chuyên gia bất đồng trên 18% mẫu được gán nhãn kép.

1. Cần kiểm tra những nguyên nhân nào?
2. Khi nào nên dùng adjudication?
3. Chỉ số đồng thuận nào có thể được báo cáo?
4. Vì sao không nên tự động lấy nhãn đa số trong mọi trường hợp?
5. Nên lưu những trường nào để kiểm toán nhãn?

### Bài 5 – Active learning kết hợp pseudo-labeling

Một mô hình phân loại văn bản có 2.000 nhãn thật và 100.000 văn bản chưa nhãn. Mô hình có thể dự đoán xác suất nhưng calibration chưa tốt.

1. Đề xuất cách chọn mẫu để chuyên gia gán nhãn.
2. Nêu điều kiện cần kiểm tra trước khi thêm pseudo-label.
3. Làm thế nào tách nhãn thật và nhãn giả trong dữ liệu?
4. Thiết kế validation/test để đánh giá cả active learning và pseudo-labeling.
5. Nêu rủi ro khi mô hình tự tin sai trên một nhóm văn bản mới.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** Chia một phần dữ liệu có nhãn làm validation và test trước khi bắt đầu vòng lặp; phần seed còn lại dùng để fit ban đầu, còn 40.000 mẫu là pool. Với ngân sách 250 mẫu/tuần, có thể bắt đầu batch 100–250 tùy thời gian huấn luyện và phản hồi. Lưu ID, batch, thời điểm, annotator, nhãn, guideline version và trạng thái review. Dừng khi hết ngân sách, metric không cải thiện qua nhiều vòng hoặc chất lượng nhãn giảm.

**Bài 2.** \(x_3\) có least confidence lớn nhất vì xác suất lớp cao nhất chỉ là 0,34. Margin của \(x_2\) và \(x_3\) cùng bằng 0,01 nên hai mẫu đồng hạng theo tiêu chí này. \(x_3\) có entropy lớn nhất vì phân phối gần đều. \(x_1\) có least confidence thấp nhất do xác suất lớp cao nhất là 0,90. Không nhất thiết chọn cả ba nếu chúng trùng vùng, ngoài phạm vi hoặc có chi phí gán nhãn cao.

**Bài 3.** Các mẫu tương tự có thể cùng nằm ở vùng ranh giới và đều có uncertainty cao. Có thể lấy tập ứng viên uncertainty cao rồi chọn đại diện từ các cụm hoặc dùng farthest-first. Chỉ chọn điểm xa nhau có thể ưu tiên outlier hoặc mẫu dễ. Nên giữ phần lớn batch cho uncertainty/diversity và một phần cho random exploration, rồi so sánh bằng validation.

**Bài 4.** Kiểm tra định nghĩa lớp, ví dụ biên, chất lượng dữ liệu, thiếu ngữ cảnh và khác biệt chuyên môn. Dùng adjudication khi nhãn có tác động cao hoặc bất đồng không giải quyết được bằng guideline. Có thể báo cáo tỷ lệ đồng thuận, Cohen's kappa cho hai người và ma trận nhầm lẫn annotator. Đa số có thể sai nếu các annotator cùng thiếu thông tin hoặc có mức chuyên môn khác nhau. Lưu mẫu, nhãn từng annotator, nhãn cuối, thời gian, guideline version và lý do phân xử.

**Bài 5.** Chọn mẫu bằng entropy/margin kết hợp diversity và một phần random exploration; kiểm tra calibration, coverage lớp và OOD trước pseudo-labeling. Chỉ thêm mẫu đạt ngưỡng được chọn trên validation, có thể dùng threshold theo lớp và trọng số nhỏ hơn nhãn thật. Lưu source_label, confidence, model_version và timestamp. Dùng validation để chọn threshold/chiến lược, test độc lập chỉ đánh giá cuối. Nhóm văn bản mới có thể khiến mô hình tự tin sai; cần OOD detection, human review và random audit.

</details>

## 18. Mẫu đặc tả vòng lặp chọn mẫu và gán nhãn

| Thành phần | Nội dung cần ghi |
|---|---|
| Mục tiêu | Bài toán, lớp, đơn vị mẫu và metric mục tiêu |
| Nguồn dữ liệu | Snapshot, thời gian, nhóm và phạm vi pool |
| Tập dữ liệu | Seed/train, unlabeled pool, validation và test |
| Khởi tạo | Số mẫu seed, cách lấy và coverage lớp |
| Mô hình | Estimator, preprocessing, phiên bản và cấu hình |
| Query strategy | Least confidence, margin, entropy, committee hoặc hybrid |
| Diversity | Embedding, metric, clustering hoặc quy tắc đại diện |
| Batch | Kích thước, quota và tỷ lệ random exploration |
| Annotation | Guideline, annotator, gold examples và adjudication |
| Trạng thái nhãn | Pending, labeled, rejected, disputed, pseudo-labeled |
| Provenance | Sample ID, nguồn nhãn, người gán, thời điểm và phiên bản |
| Cập nhật | Retrain, partial fit, fine-tune hoặc phương pháp bán giám sát |
| Pseudo-label | Threshold, confidence, weight và điều kiện loại bỏ |
| Đánh giá | Metric theo vòng, lớp, nhóm và số nhãn |
| Chi phí | Giờ chuyên gia, chi phí mỗi nhãn và độ trễ |
| Dừng | Ngân sách, hiệu quả biên, chất lượng nhãn và drift |
| Tái lập | Seed, snapshot, code, model artifact và audit log |

**Nguyên tắc cốt lõi:** Một vòng lặp chọn mẫu chỉ hiệu quả khi mô hình chọn được mẫu đáng hỏi, con người trả về nhãn có chất lượng và dữ liệu được cập nhật có thể truy vết. Uncertainty giúp tìm vùng mô hình còn phân vân; diversity và random exploration giúp tránh batch trùng lặp hoặc bỏ sót vùng dữ liệu. Hãy tách nhãn thật khỏi pseudo-label, giữ validation và test ngoài vòng lặp, đo chất lượng theo ngân sách nhãn và chỉ tiếp tục khi giá trị của batch mới còn đủ lớn.
