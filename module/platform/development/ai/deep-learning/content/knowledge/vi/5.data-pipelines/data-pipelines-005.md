# Kiểm tra nhãn sai, bản ghi trùng và chất lượng dữ liệu đầu vào

> **Chương:** Dữ liệu và pipeline  
> **Phạm vi:** `AI_DEEP_LEARNING` — thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, khả năng học biểu diễn và phương pháp tối ưu bằng kết quả thực nghiệm. Bài này tập trung vào việc bảo đảm **dữ liệu đầu vào đủ tin cậy** trước khi đưa ra bất kỳ kết luận nào từ kết quả huấn luyện.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **nhãn sai**, **nhãn mơ hồ**, **thiếu nhãn**, **bản ghi trùng** và **dữ liệu đầu vào kém chất lượng**; giải thích tác động của chúng lên loss và metric.
2. Thiết kế bước kiểm tra dữ liệu có thể lặp lại, phát hiện trùng chính xác và gần trùng theo từng loại dữ liệu.
3. Tạo danh sách mẫu nghi ngờ gán nhãn sai để **chuyên gia xác minh**, thay vì tự động coi dự đoán của mô hình là chân lý.
4. Phát hiện và ngăn rò rỉ dữ liệu giữa các tập train/validation/test do bản ghi trùng, cùng thực thể hoặc quan hệ thời gian.
5. Theo dõi tỷ lệ dữ liệu lỗi, tác động của biện pháp làm sạch và phiên bản dữ liệu, đồng thời giữ dấu vết các quyết định sửa/loại bỏ.

## 1. Vì sao chất lượng dữ liệu quan trọng với học sâu?

Một mạng nơ-ron có thể học cực kỳ tốt những tương quan **không đúng với mục tiêu** nếu dữ liệu huấn luyện có vấn đề. Ví dụ:

- Ảnh lỗi sản phẩm chỉ được chụp ở một camera, còn ảnh bình thường ở camera khác: mô hình học nguồn ảnh thay vì loại lỗi.
- Bản ghi văn bản bị gán nhãn sai: mô hình bị thưởng khi dự đoán điều sai.
- Những bản sao của một âm thanh xuất hiện cả ở train và test: metric tăng giả tạo vì mô hình đã gặp tín hiệu gần như y hệt.
- Chuỗi thời gian dự báo nhu cầu sử dụng chỉ số được tính từ **tương lai**: kết quả kiểm thử đẹp nhưng không thể triển khai.
- Các nút đồ thị trong train/test có quan hệ hoặc thuộc tính được thu thập sau thời điểm dự đoán: mô hình hưởng lợi từ thông tin chưa được phép có.

Các lỗi này có thể che khuất khác biệt thật sự giữa CNN, Transformer, RNN/LSTM, GNN hoặc phương pháp tối ưu khác. Vì vậy, trong một thí nghiệm so sánh kiến trúc, **quy trình kiểm tra dữ liệu và cách chia tập phải được coi là phần của thiết kế thí nghiệm**.

### 1.1. Các loại lỗi cần phân biệt

| Loại vấn đề | Dấu hiệu | Tác động có thể xảy ra |
|---|---|---|
| **Nhãn sai** (incorrect label) | Mẫu thực tế thuộc lớp A nhưng được gán lớp B | Gradient hướng mô hình về mục tiêu sai; giảm khả năng khái quát |
| **Nhãn mơ hồ** (ambiguous label) | Quy tắc phân lớp chưa đủ rõ hoặc nhiều chuyên gia bất đồng hợp lý | Trần độ tin cậy của nhãn thấp; metric không phản ánh một chân lý nhất quán |
| **Thiếu nhãn** | Không có nhãn, nhãn `null` hoặc chưa xác minh | Không thể dùng trực tiếp cho một số tác vụ có giám sát |
| **Trùng chính xác** | Nhiều bản ghi có cùng nội dung byte hoặc cùng định danh sự kiện | Tăng trọng số ngầm, có nguy cơ rò rỉ giữa các tập |
| **Gần trùng** | Ảnh được crop/resize; câu được diễn đạt lại; đoạn âm thanh được cắt; cửa sổ chuỗi chồng lấn | Metric có thể bị lạc quan do mức tương đồng cao |
| **Đầu vào hỏng/không hợp lệ** | Không đọc được tệp, sai định dạng, chứa `NaN`/`inf`, timestamp lỗi | Lỗi pipeline hoặc tín hiệu đầu vào sai |
| **Đầu vào hợp lệ nhưng kém chất lượng** | Ảnh mờ, âm thanh nhiều nhiễu, văn bản mất ký tự, cảm biến lệch | Suy giảm tín hiệu, tăng sai số theo nhóm |
| **Rò rỉ dữ liệu** (data leakage) | Thông tin tương lai hoặc thông tin từ tập đánh giá xuất hiện trong train | Đánh giá vượt xa khả năng triển khai thực tế |
| **Lệch phân phối** (distribution shift) | Dữ liệu mới khác nguồn, thiết bị, thời kỳ hoặc người dùng so với train | Hiệu năng thực tế thay đổi dù metric cũ cao |

**Không đồng nhất các loại vấn đề.** Một ảnh trùng có thể là bằng chứng hợp lệ rằng cùng sự kiện đã được nhiều người tải lên; một ảnh mờ có thể phản ánh đúng điều kiện triển khai; một nhãn bất đồng có thể biểu thị bài toán vốn không xác định duy nhất. Quyết định loại bỏ cần dựa trên mục tiêu thu thập dữ liệu và trường hợp sử dụng.

### 1.2. Mẫu dữ liệu không nhất thiết là đơn vị quan sát độc lập

Trong học sâu, một hàng dữ liệu có thể là ảnh, đoạn âm thanh, câu, cửa sổ chuỗi thời gian hoặc một nút đồ thị. Nhưng **đơn vị cần độc lập giữa train/test** có thể là:

- Một người, bệnh nhân, khách hàng, thiết bị hoặc sản phẩm được chụp nhiều ảnh.
- Một cuộc gọi dài được cắt thành nhiều đoạn âm thanh.
- Một tài liệu được chia thành nhiều câu hoặc đoạn.
- Một cảm biến với nhiều cửa sổ thời gian chồng nhau.
- Một sự kiện hoặc một đồ thị gốc sinh nhiều nút/mẫu con.

Chia ngẫu nhiên theo hàng có thể đưa cùng một thực thể vào cả train và test. Cần quyết định sớm **đơn vị nhóm** và **thời điểm dự đoán** để chọn phương pháp phân hoạch phù hợp.

## 2. Xây dựng hợp đồng dữ liệu (data contract) trước khi kiểm tra

Để kiểm tra có thể tự động hóa, mỗi mẫu cần ít nhất một số metadata đã được định nghĩa rõ. Một schema cho tác vụ phân loại ảnh có thể như sau:

| Trường | Kiểu gợi ý | Ý nghĩa kiểm tra |
|---|---|---|
| `sample_id` | Chuỗi duy nhất | Truy vết mẫu và sửa lỗi |
| `asset_path` | Đường dẫn/tài nguyên | Đọc được tệp thực tế, xác minh tồn tại |
| `entity_id` | Chuỗi | Gom ảnh của cùng sản phẩm/đối tượng để tránh rò rỉ |
| `label` | Nhãn trong taxonomy | Kiểm tra nhãn ngoài miền giá trị và nhãn rỗng |
| `captured_at` | Thời điểm có múi giờ | Chia tập theo thời gian, phát hiện sự kiện tương lai |
| `source` | Thiết bị/địa điểm/đơn vị | Phân tích thiên lệch theo nguồn |
| `split` | `train`, `val`, `test` | Kiểm tra trùng nội dung hoặc nhóm qua các tập |
| `annotation_version` | Chuỗi/phiên bản | Xác định nhãn được tạo theo quy tắc nào |

Một số bài toán có thể cần nhiều nhãn, vùng bounding box, mask phân đoạn, khoảng thời gian sự kiện hoặc cạnh đồ thị thay vì một giá trị `label`. Schema phải phản ánh **bài toán thực tế**.

Mỗi trường nên có **quy tắc** và **xử lý khi vi phạm**. Ví dụ:

~~~yaml
# Minh họa hợp đồng, không phải cấu hình bắt buộc cho mọi dự án.
sample_id:
  required: true
  unique: true
label:
  required_for_supervised_training: true
  allowed_values: ["normal", "defect"]
captured_at:
  required: true
  timezone: "UTC"
asset_path:
  must_exist: true
  must_be_readable: true
split:
  allowed_values: ["train", "val", "test"]
~~~

Quy tắc thời gian cần làm rõ: `captured_at` là khi dữ liệu được **tạo/ghi nhận**, không phải khi nhãn được cập nhật hoặc khi tệp được đưa vào hệ thống. Với dự báo chuỗi thời gian, đây có thể là thời điểm đo của từng quan sát.

### 2.1. Ba tầng kiểm tra dữ liệu

1. **Tầng cấu trúc:** đủ cột, kiểu đúng, khóa không rỗng, định dạng đọc được, kích thước trong giới hạn đã định.
2. **Tầng ngữ nghĩa:** nhãn thuộc taxonomy, đơn vị đo hợp lệ, thời gian có nghĩa, quan hệ giữa các trường nhất quán.
3. **Tầng thực nghiệm:** mẫu độc lập theo đúng mục tiêu đánh giá, không rò rỉ thông tin, không lệch nghiêm trọng giữa train/test mà không được ghi nhận.

Một tệp JPEG đọc được hoàn toàn có thể **không phù hợp** nếu nội dung ảnh thuộc sản phẩm khác; một hàng CSV có đầy đủ cột vẫn có thể chứa nhãn sai.

### 2.2. Tiêu chí chất lượng phải gắn với mục đích sử dụng

Ví dụ, yêu cầu ảnh không bị mờ có thể đúng cho hệ thống kiểm định linh kiện; nhưng với hệ thống nhận diện ảnh do khách hàng chụp trong thực tế, việc xóa hết ảnh mờ có thể làm tập train quá “sạch” và giảm khả năng khái quát.

Nên phân tách:

- **Lỗi cần cách ly ngay:** tệp hỏng, sai schema, nhãn ngoài miền, dữ liệu thiếu quyền sử dụng, thông tin rò rỉ rõ ràng.
- **Mẫu cần xem xét:** nhãn nghi ngờ, bản ghi gần trùng, ảnh mờ nhưng vẫn có tín hiệu, nguồn dữ liệu bất thường.
- **Mẫu hợp lệ nhưng khó:** dữ liệu hiếm, đuôi phân phối, tiếng ồn hiện diện cả trong triển khai. Chúng có thể cần được **giữ lại** có chủ đích.

## 3. Kiểm tra nhãn sai và tính nhất quán khi gán nhãn

### 3.1. Những nguyên nhân phổ biến làm nhãn sai

- **Quy định gán nhãn mơ hồ:** các chuyên gia hiểu khác nhau về ranh giới “lỗi nhẹ” và “lỗi nặng”.
- **Lỗi thao tác:** click sai lớp, copy nhãn từ mẫu trước, nhập dữ liệu lệch hàng.
- **Lỗi đồng bộ:** ảnh/thành phần đầu vào bị thay đổi nhưng nhãn giữ nguyên.
- **Tự động gán nhãn kém tin cậy:** dùng nhãn dự đoán của một mô hình cũ mà không kiểm tra.
- **Nhãn lỗi thời:** chính sách hoặc chuẩn định nghĩa lớp đã đổi.
- **Dữ liệu không đủ thông tin:** nhiều lớp không thể phân biệt chỉ từ đầu vào hiện có.
- **Thiên lệch nguồn gán nhãn:** một nhóm chuyên gia hoặc nhà cung cấp có xu hướng đánh giá khác nhóm còn lại.

Phải phân biệt **lỗi thao tác rõ ràng** với **bất đồng học thuật hợp lý**. Hai người gán nhãn khác nhau chưa chắc một người sai; có thể cần định nghĩa lớp rõ hơn hoặc chuyển bài toán sang nhãn nhiều mức.

### 3.2. Kiểm tra cơ bản không cần mô hình

Trước khi sử dụng AI để phát hiện nhãn sai, nên kiểm tra:

1. Nhãn rỗng, nhãn ngoài taxonomy, viết hoa/viết thường không thống nhất và alias chưa quy đổi.
2. Bản ghi có cùng nội dung nhưng nhãn xung đột.
3. Cặp nhãn và trường dữ liệu mâu thuẫn với quy tắc rõ ràng đã được xác nhận.
4. Tần suất lớp bất thường theo nguồn, thiết bị, thời điểm hoặc người gán nhãn.
5. Metadata gán nhãn: ai gán, thời điểm nào, hướng dẫn nào và được kiểm duyệt hay chưa.
6. Bất đồng giữa những người gán độc lập trên cùng một mẫu.

Ví dụ: cùng một ảnh có SHA-256 giống hệt nhưng một hàng gán `normal`, hàng khác gán `defect`. Đây là **cờ đỏ cần xem xét**, không phải chỉ thị tự động giữ nhãn của hàng xuất hiện nhiều hơn.

### 3.3. Đo bất đồng và xác minh nhãn

Với một bộ mẫu được hai người gán nhãn độc lập, có thể tính tỷ lệ đồng thuận:

\[
A=\frac{\text{số mẫu được gán cùng nhãn}}{\text{tổng số mẫu cùng được đánh giá}}.
\]

Ví dụ, 180 trong 200 mẫu được gán cùng nhãn thì tỷ lệ đồng thuận là \(90\%\). Tuy nhiên, trong bài toán lớp `normal` chiếm 95%, hai người cùng chọn `normal` thường xuyên có thể tạo đồng thuận cao mà chưa chắc đánh giá tốt các mẫu hiếm. Có thể xem thêm Cohen's \(\kappa\) hoặc thước đo phù hợp loại nhãn, đồng thời báo cáo bất đồng **theo từng lớp**.

Khi phát hiện bất đồng:

- Xem lại định nghĩa lớp và ví dụ biên trong hướng dẫn gán nhãn.
- Đánh giá lại từ đầu vào gốc, tránh để người kiểm duyệt chỉ nhìn dự đoán mô hình.
- Có cơ chế phân xử bằng chuyên gia thứ ba hoặc phiên thảo luận có ghi lý do.
- Lưu bản gốc và phiên bản nhãn sau kiểm duyệt để truy vết.

Nếu nhãn theo sự kiện có thời gian, nên kiểm tra căn chỉnh khoảng thời gian (onset/offset); việc nhãn đúng nhưng đặt sai mốc có thể gây hại cho mô hình âm thanh và chuỗi thời gian.

### 3.4. Dùng mô hình để ưu tiên kiểm duyệt nhãn

Một mô hình đã học có thể giúp xếp hạng mẫu nghi ngờ:

- Mô hình dự đoán mạnh lớp B trong khi nhãn đang là A.
- Mẫu có loss huấn luyện cao bất thường qua nhiều epoch.
- Nhiều mô hình độc lập cùng bất đồng với nhãn.
- Điểm embedding gần một nhóm mẫu có nhãn khác.
- Xác suất out-of-fold cho lớp được gán thấp.

Ví dụ, với nhãn hiện tại \(y_i\) và xác suất dự đoán \(\hat{p}_i\), có thể dùng:

\[
s_i=1-\hat{p}_i(y_i)
\]

làm **điểm nghi ngờ**: càng lớn thì mô hình càng ít ủng hộ nhãn đang có. Đây là điểm ưu tiên rà soát, **không phải xác suất nhãn sai**. Nếu mô hình chưa được hiệu chuẩn, thiên lệch theo lớp hoặc chưa học được mẫu hiếm, các điểm này dễ gây hiểu nhầm.

**Out-of-fold (OOF)** giúp tránh dùng chính các mẫu đã được mô hình học để chấm điểm nghi ngờ. Với \(K\) fold, mỗi mẫu được dự đoán bởi mô hình chỉ huấn luyện trên \(K-1\) fold còn lại. Cần chia fold theo nhóm hoặc thời gian nếu đó là đơn vị độc lập của bài toán.

Khi chọn mẫu để kiểm duyệt nhãn:

- Chọn một phần ngẫu nhiên để **ước lượng tỷ lệ lỗi không thiên lệch**.
- Chọn thêm các mẫu có điểm nghi ngờ cao để **tìm lỗi hiệu quả**.
- Tách hai nhóm khi báo cáo: tỷ lệ lỗi của nhóm được mô hình ưu tiên không đại diện cho toàn bộ dữ liệu.
- Không để mô hình hoặc người kiểm duyệt xem nhãn test trước khi hoàn thiện quy tắc đánh giá, nếu việc đó có thể dẫn tới điều chỉnh theo kết quả test.

**Quy tắc:** không tự động đổi nhãn chỉ vì mô hình dự đoán ngược nhãn gốc. Mô hình có thể sai, đặc biệt ở trường hợp hiếm, nhóm thiểu số hoặc dữ liệu khác miền huấn luyện.

### 3.5. Ước lượng tỷ lệ lỗi nhãn

Nếu trong một mẫu kiểm định ngẫu nhiên gồm \(n\) bản ghi, chuyên gia xác định \(k\) bản ghi gán sai, ước lượng đơn giản là:

\[
\widehat{r}_{\text{label error}}=\frac{k}{n}.
\]

Ví dụ, xác nhận 18 nhãn sai trong 300 mẫu thì ước lượng là \(6\%\). Cần báo cáo kích thước mẫu, phương pháp chọn mẫu và khoảng tin cậy phù hợp; kết quả chỉ áp dụng cho phân phối đã lấy mẫu. Nếu tỷ lệ lớp mất cân bằng, hãy phân tầng theo lớp/nguồn và tính trọng số khi tổng hợp. Không dùng tỷ lệ của danh sách “100 mẫu đáng nghi nhất” như ước lượng của toàn bộ dữ liệu.

## 4. Phát hiện bản ghi trùng và gần trùng

### 4.1. Trùng theo định danh, theo nội dung và theo ngữ nghĩa

Không phải mọi bản ghi trùng đều giống nhau.

| Dạng trùng | Ví dụ | Cách phát hiện |
|---|---|---|
| Trùng `sample_id` | Hai hàng có cùng khóa mẫu | Kiểm tra khóa duy nhất |
| Trùng **byte** | Hai tệp có nội dung nhị phân giống nhau | Băm SHA-256 sau khi đọc đầy đủ dữ liệu |
| Trùng **đã chuẩn hóa** | Văn bản khác khoảng trắng/Unicode nhưng cùng nội dung | Chuẩn hóa được định nghĩa rõ rồi so sánh chuỗi/băm |
| Trùng **gần** | Hai ảnh cùng sản phẩm, khác resize/crop; đoạn ghi âm cùng sự kiện | Perceptual hash, embedding, fingerprint và kiểm tra thủ công |
| Trùng **thực thể/sự kiện** | Nhiều ảnh của cùng bệnh nhân, nhiều đoạn của cùng cuộc gọi | `entity_id`, `event_id`, nhóm theo nguồn/thời gian |
| Trùng **cửa sổ thời gian** | Hai cửa sổ 60 giây lệch nhau 5 giây | So sánh khoảng thời gian hoặc group theo chuỗi gốc |

**SHA-256** dùng tốt cho trùng nội dung byte, nhưng ảnh cùng nội dung thị giác đã lưu lại với độ nén khác nhau có thể tạo hash hoàn toàn khác. Ngược lại, chỉ dựa vào tên tệp giống nhau có thể nhận nhầm tệp có nội dung khác.

### 4.2. Gần trùng cần phương pháp riêng theo loại dữ liệu

- **Ảnh:** perceptual hashing (`pHash`, `dHash`), embedding từ encoder thị giác, SSIM hoặc đặc trưng cục bộ. Nhạy cảm với crop mạnh, xoay và hình ảnh có chữ; cần kiểm tra trên mẫu thật.
- **Âm thanh:** fingerprint, embedding âm thanh, độ tương đồng phổ, đối chiếu theo nguồn/đoạn thời gian; chú ý nhiễu, thay đổi tốc độ và những đoạn im lặng dễ tạo dương tính giả.
- **Văn bản:** chuỗi chuẩn hóa, n-gram, MinHash/LSH, embedding ngữ nghĩa. Hai câu có từ tương tự nhưng **phủ định ngược nhau** không được tự coi là cùng nhãn.
- **Chuỗi thời gian:** khoảng thời gian trùng/chồng lấn, tương quan theo lag hoặc DTW nếu thích hợp; cần phân biệt mùa vụ giống nhau với cùng một sự kiện được copy.
- **Đồ thị:** định danh thực thể/nút, đồ thị gốc, cấu trúc cạnh, embedding đồ thị; bài toán kiểm tra đẳng cấu đồ thị có thể tốn kém, và hai mạng có cấu trúc giống nhau chưa chắc là cùng đối tượng.

Mọi ngưỡng tương đồng phải được **hiệu chỉnh bằng một tập cặp đã được xác minh**. Không có ngưỡng cosine hoặc khoảng cách Hamming phổ quát bảo đảm “gần trùng” trong mọi miền dữ liệu.

### 4.3. Tại sao bản ghi trùng ảnh hưởng huấn luyện?

Giả sử hàm mất mát trung bình là:

\[
\mathcal{L}(\theta)=\frac{1}{N}\sum_{i=1}^{N}\ell(f_\theta(x_i),y_i).
\]

Nếu một cặp \((x_a,y_a)\) xuất hiện \(m\) lần, đóng góp của nó vào tổng loss tăng \(m\) lần so với mẫu chỉ có một bản. Trong trường hợp không có chủ đích, điều này tạo **trọng số mẫu ngầm**, làm méo phân phối mục tiêu.

Nhưng nếu đơn vị nghiệp vụ là **số lần sự kiện xảy ra**, lặp lại nhiều lần có thể chính là phân phối đúng cần mô hình học. Hãy quyết định rõ mục tiêu: dự đoán cho **mỗi thực thể độc lập** hay **mỗi lần xuất hiện của sự kiện**. Không được xóa trùng một cách máy móc.

### 4.4. Trùng giữa các tập là nguy cơ lớn hơn

Trùng trong train có thể làm mô hình học lệch trọng số, nhưng trùng giữa train và test làm mất tính độc lập của đánh giá.

Ví dụ:

- Train chứa ảnh A; test chứa bản resize của A.
- Train chứa 8 giây đầu cuộc gọi; test chứa đoạn 4–12 giây cùng cuộc gọi.
- Train chứa bài đăng gốc; test chứa bản sao đã xóa dấu câu.
- Train chứa cửa sổ 0–60 phút; test chứa cửa sổ 5–65 phút cùng cảm biến.

Nếu triển khai thực tế phải dự đoán trên **thực thể mới**, các chia tập trên sẽ đo khả năng nhớ hoặc tận dụng thông tin quen thuộc, chứ chưa đo đúng khả năng khái quát. Cần nhóm toàn bộ bản sao và các mẫu phụ thuộc trước khi phân bổ tập.

### 4.5. Quản lý cụm trùng

Một quy trình thực tế:

1. Sinh khóa hoặc fingerprint và nhóm các mẫu trùng chính xác.
2. Với gần trùng, sinh các **cặp ứng viên** bằng kỹ thuật tìm kiếm hiệu quả (không phải so mọi cặp khi dữ liệu lớn).
3. Xác minh một tập cặp và chọn ngưỡng phù hợp với loại dữ liệu.
4. Xây dựng cụm gần trùng, nhưng kiểm tra rủi ro **bắc cầu**: A gần B và B gần C chưa chắc A gần C.
5. Gán từng cụm vào một split hoặc cách ly để phân xử nếu có xung đột nhãn.
6. Ghi rõ hành động: giữ mẫu đại diện, loại bản copy, gộp nhãn hay giữ tất cả nhưng gắn trọng số/nhóm.

Lưu `duplicate_cluster_id`, thuật toán phát hiện, phiên bản embedding, ngưỡng và thời điểm xử lý. Khi thay đổi quy tắc, phải tái tạo cluster và đánh giá lại tác động.

## 5. Kiểm tra chất lượng đầu vào theo từng phương thức

### 5.1. Quy tắc chung trước khi đưa dữ liệu vào mô hình

Cần kiểm tra các điểm sau theo ngưỡng đã được thiết kế cho bài toán:

- **Tính khả dụng:** tệp tồn tại, mở được, không bị hỏng, có quyền sử dụng.
- **Tính hoàn chỉnh:** các trường bắt buộc có giá trị, nhãn và metadata liên kết đúng mẫu.
- **Tính hợp lệ:** kiểu dữ liệu, miền giá trị, đơn vị, chiều tensor, schema và mốc thời gian đúng.
- **Tính nhất quán:** nhãn, ID, nguồn và quan hệ giữa các trường không mâu thuẫn.
- **Phân phối:** tỷ lệ từng lớp/nguồn, đặc trưng giá trị, độ dài đầu vào và số mẫu hiếm.
- **Tính đại diện:** dữ liệu phản ánh điều kiện suy luận thực, bao gồm những trường hợp khó thường xảy ra.

Với dữ liệu số, kiểm tra tỷ lệ giá trị thiếu và giá trị không hữu hạn:

\[
r_{\text{missing}}=
\frac{\text{số giá trị thiếu}}{\text{tổng số giá trị kỳ vọng}},\qquad
r_{\text{nonfinite}}=
\frac{\#\{x:\neg\operatorname{isfinite}(x)\}}{\text{số giá trị được đo}}.
\]

Cần định nghĩa rõ **mẫu số** khi tính: số hàng, số ô, số tệp hay số điểm đo. Tỷ lệ thiếu 2% của một trường quan trọng có thể nghiêm trọng hơn thiếu 20% của trường không được sử dụng.

### 5.2. Kiểm tra chuyên biệt

| Dữ liệu | Kiểm tra cấu trúc và chất lượng | Rủi ro cần nhớ |
|---|---|---|
| **Ảnh** | Mở/giải mã, kích thước, kênh màu, EXIF orientation, độ mờ, ánh sáng, tỷ lệ vùng quan tâm | Watermark, nền ảnh, camera hoặc lớp bị chụp không cân bằng; bbox/mask lệch ảnh |
| **Âm thanh** | Giải mã, sampling rate, số kênh, clipping, đoạn im lặng, độ dài, SNR ước tính | Nhãn thời gian lệch, nhiều đoạn từ một bản ghi gốc, giọng nói/thiết bị làm lộ nhóm |
| **Văn bản** | Encoding, Unicode, ngôn ngữ, ký tự lỗi, độ dài/token, trường rỗng, tách câu | Chuẩn hóa làm mất phủ định, dấu hoặc danh tính thực thể; trùng do sao chép |
| **Chuỗi thời gian** | Timestamp, múi giờ, tần suất lấy mẫu, trễ dữ liệu, missing segment, outlier, `NaN`/`inf` | Nội suy/chuẩn hóa bằng dữ liệu tương lai, cửa sổ chồng lấn train/test |
| **Đồ thị** | Tính duy nhất của node/edge ID, đầu mút cạnh có tồn tại, thuộc tính thiếu, self-loop và multiedge theo quy ước | Sử dụng cạnh tương lai, cấu trúc đồ thị không sẵn ở thời điểm dự đoán, lộ nhãn qua láng giềng |

Một số quy tắc thường gặp:

**Ảnh:** file “mở được” chưa đủ; ảnh có thể bị xoay sai do EXIF, cắt mất vật thể cần tìm hoặc có mask phân đoạn không khớp kích thước. Nên kiểm tra cả ảnh và annotation được ghép.

**Âm thanh:** khi resample, phải đồng bộ lại tọa độ thời gian của nhãn nếu nhãn được biểu diễn bằng index mẫu. Cần bảo đảm xử lý im lặng không xóa mất sự kiện quan trọng.

**Văn bản:** Unicode normalization hữu ích cho so khớp, nhưng không nên xóa dấu tiếng Việt hoặc dấu phủ định chỉ để tăng tỷ lệ trùng mà không kiểm tra tác động tới ý nghĩa.

**Chuỗi thời gian:** giá trị thiếu liên tục 10 giờ có ý nghĩa khác với 10 điểm thiếu rải rác. Cần ghi độ dài khoảng mất tín hiệu và khả năng sử dụng dữ liệu tại thời điểm dự đoán.

**Đồ thị:** một cạnh \((u,v)\) hợp lệ cần tham chiếu tới hai node có thật nếu schema yêu cầu; đồ thị động còn cần `edge_timestamp` để xác định cạnh đã tồn tại vào thời điểm mô hình dự đoán hay chưa.

### 5.3. Chuẩn hóa, biến đổi và xử lý lỗi nên đặt ở đâu?

- Kiểm tra cấu trúc và phát hiện trùng **trước** khi xây pipeline học, để có cơ sở phân hoạch dữ liệu.
- Chia train/validation/test theo thực thể/thời gian **trước khi học** bất kỳ thống kê tiền xử lý nào.
- Fit scaler, imputer, tokenizer học từ corpus, từ điển đặc trưng, PCA hoặc bộ chọn đặc trưng trên **train**; áp dụng nguyên trạng lên validation/test.
- Nếu dùng mô hình tiền huấn luyện hoặc tokenizer có sẵn, ghi phiên bản và nguồn; không vô tình train lại bằng nội dung test trong một thực nghiệm yêu cầu test độc lập.
- Augmentation áp dụng trong huấn luyện phải được liên kết với **mẫu gốc**, không phân bổ ảnh đã augment sang các split khác nhau.

**Ngoại lệ cần diễn giải:** các phép chuẩn hóa hoàn toàn xác định trên *từng mẫu* và không học thống kê từ tập dữ liệu (ví dụ chuyển ảnh sang RGB theo quy tắc cố định) có thể thực hiện trước chia tập. Quy tắc chính là tránh để **thông tin thống kê hoặc nhãn của tập đánh giá** chảy ngược vào train.

## 6. Rò rỉ dữ liệu: phát hiện và ngăn chặn có hệ thống

Data leakage có thể xảy ra dù hai tập không chứa tệp byte giống hệt nhau.

### 6.1. Các cơ chế rò rỉ phổ biến

1. **Trùng nội dung:** bản sao hoặc phiên bản gần trùng xuất hiện ở nhiều split.
2. **Trùng thực thể:** nhiều lần đo của cùng người/thiết bị/sự kiện được chia sang nhiều split trong khi mục tiêu là khái quát sang thực thể mới.
3. **Thông tin tương lai:** đặc trưng chỉ có sau thời điểm dự báo hoặc nhãn bị suy ra từ kết quả xử lý sau này.
4. **Tiền xử lý toàn dữ liệu:** fit scaler, chọn đặc trưng, impute hoặc oversampling trước khi chia tập.
5. **Tối ưu lặp theo test:** liên tục xem metric test để đổi siêu tham số/kiến trúc; tập test dần trở thành validation.
6. **Thông tin từ đồ thị/nhóm:** cạnh, láng giềng hoặc đặc trưng nhóm có chứa dữ liệu/nhãn chưa được phép thấy.
7. **Tài nguyên tiền huấn luyện trùng benchmark:** mô hình đã được huấn luyện trên phần hoặc toàn bộ dữ liệu đánh giá; phải ghi và đánh giá nguy cơ ô nhiễm benchmark.

### 6.2. Chọn chiến lược chia tập theo câu hỏi đánh giá

| Câu hỏi triển khai | Chia tập phù hợp |
|---|---|
| Phân loại các mẫu mới, độc lập cùng phân phối | Chia ngẫu nhiên có phân tầng nếu giả định độc lập hợp lệ |
| Dự đoán với **khách hàng/thiết bị/bệnh nhân mới** | Chia theo `entity_id` hoặc group, các mẫu cùng thực thể không vượt split |
| Dự báo **thời điểm tương lai** | Chia theo thời gian và walk-forward; đặc trưng không dùng dữ liệu tương lai |
| Dự đoán ảnh từ **camera/cơ sở mới** | Tập kiểm thử giữ lại camera hoặc cơ sở chưa xuất hiện trong train |
| Dự đoán trên **đồ thị động** | Chia theo thời điểm nút/cạnh xuất hiện, áp dụng quy ước truy cập láng giềng |
| Học trên nhiều đoạn của **một tài liệu/cuộc gọi** | Chia theo ID tài liệu/cuộc gọi gốc, không theo đoạn |

Bài toán đồ thị còn cần phân biệt **transductive** (biết một phần cấu trúc của các nút đánh giá nhưng không dùng nhãn của chúng) và **inductive** (khái quát sang nút/đồ thị mới). Không thể kết luận một kiểu chia là đúng cho mọi GNN; phải công bố rõ giả định.

### 6.3. Vì sao phải rà soát trùng trước và sau khi chia?

Trước chia tập, cần xác định nhóm/cụm trùng để tránh chúng bị tách sang nhiều tập. Sau chia tập, **tiếp tục quét xuyên split** để phát hiện bất kỳ bản ghi/cặp gần trùng nào lọt qua, kể cả do quy trình ingest thêm dữ liệu.

Nếu tìm thấy rò rỉ xuyên split, không nên xóa tùy tiện một vài mẫu test cho tới khi metric đẹp hơn. Nên chỉnh quy tắc phân hoạch hoặc tái chia từ phiên bản dữ liệu sạch có kiểm soát, rồi đánh giá lại bằng tập test chưa bị dùng để chọn mô hình.

## 7. Quy trình audit có lưu vết và giới hạn tác động

Một pipeline kiểm tra phù hợp cho dự án nghiên cứu/triển khai gồm:

~~~mermaid
flowchart TD
    A["Dữ liệu thô + metadata + phiên bản"] --> B["Kiểm tra schema và quyền sử dụng"]
    B --> C["Kiểm tra file, thời gian, miền giá trị, nhãn"]
    C --> D["Băm nội dung và tạo ứng viên gần trùng"]
    D --> E["Phát hiện xung đột nhãn, nhóm thực thể"]
    E --> F["Tạo hàng đợi cần chuyên gia xác minh"]
    F --> G["Phân xử: sửa nhãn / giữ / cách ly / loại theo chính sách"]
    G --> H["Tạo phiên bản dữ liệu đã xác minh"]
    H --> I["Chia tập theo nhóm / thời gian"]
    I --> J["Quét trùng/rò rỉ xuyên split"]
    J --> K["Đóng băng manifest, tạo báo cáo QA"]
    K --> L["Huấn luyện và đánh giá mô hình"]
~~~

Các hành động đối với mẫu nên tách bạch:

- **Giữ:** mẫu hợp lệ, kể cả trường hợp khó và hiếm.
- **Sửa metadata/nhãn có kiểm chứng:** lưu giá trị cũ, mới, người phê duyệt, lý do và phiên bản hướng dẫn.
- **Cách ly (quarantine):** chưa đủ chứng cứ để loại hoặc sửa; tránh đi vào train cho đến khi được phân xử.
- **Loại bản sao:** theo chính sách rõ ràng về đơn vị độc lập, không xóa mọi trường hợp lặp.
- **Đánh dấu trọng số hoặc nhóm:** khi cần giữ phân phối sự kiện nhưng tránh ảnh hưởng không mong muốn trong đánh giá.

### 7.1. Các chỉ số nên báo cáo

| Chỉ số | Cách tính gợi ý | Ý nghĩa |
|---|---|---|
| Tỷ lệ tệp không đọc được | Số tệp lỗi / số tệp kiểm tra | Chất lượng nguồn dữ liệu |
| Tỷ lệ nhãn thiếu hoặc ngoài taxonomy | Số mẫu vi phạm / số mẫu có yêu cầu nhãn | Khả năng dùng cho huấn luyện giám sát |
| Tỷ lệ bản ghi trùng chính xác | Số bản ghi thừa theo chính sách / tổng bản ghi | Mức độ lặp nội dung |
| Tỷ lệ gần trùng đã xác minh | Cặp/cụm xác nhận gần trùng / tập cặp/cụm được kiểm tra | Tránh đánh đồng ứng viên máy phát hiện với trùng thật |
| Tỷ lệ nhãn sai ước lượng | Số nhãn sai / mẫu kiểm duyệt ngẫu nhiên | Ước lượng độ tin cậy nhãn, kèm khoảng tin cậy |
| Số cụm trùng xuyên split | Số cụm chứa từ 2 split trở lên | Chỉ báo rò rỉ đánh giá |
| Hiệu năng theo nguồn/nhóm | Metric riêng cho camera, thời kỳ, địa điểm... | Phát hiện điểm yếu phân phối |
| Tỷ lệ mẫu bị cách ly | Số mẫu chờ phân xử / tổng mẫu | Khối lượng cần review thủ công |

Các ngưỡng “đạt/không đạt” nên được định trước theo mục tiêu, mức độ rủi ro và nguồn lực của dự án. Không có ngưỡng chung như “dưới 5% nhãn sai luôn chấp nhận được”.

### 7.2. Tránh thiên lệch do chỉ kiểm tra mẫu dễ

Nếu chỉ kiểm tra mẫu có confidence thấp, những lỗi hiếm nhưng được mô hình dự đoán rất tự tin có thể không được phát hiện. Để đánh giá chất lượng một bộ dữ liệu, nên kết hợp **lấy mẫu ngẫu nhiên** (đo tỷ lệ lỗi) với **lấy mẫu có chủ đích** (tìm lỗi nguy hiểm). Ghi rõ tỷ lệ chọn mẫu, các lớp/nguồn đã được bao phủ và độ nhất quán giữa người kiểm duyệt.

### 7.3. Tính riêng tư và khả năng truy vết

Dữ liệu huấn luyện có thể chứa ảnh người, giọng nói, văn bản riêng tư hoặc chuỗi vị trí. Hệ thống QA nên:

- Hạn chế quyền truy cập dữ liệu gốc và danh sách kiểm duyệt.
- Không đưa đường dẫn chứa thông tin nhạy cảm, nội dung thô hoặc token truy cập vào log chia sẻ.
- Lưu audit trail theo ID thay vì sao chép dữ liệu nhạy cảm không cần thiết.
- Xóa hoặc ẩn thông tin theo chính sách trước khi tạo bộ dữ liệu phục vụ huấn luyện.
- Ghi rõ phiên bản và quyền sử dụng dữ liệu; bảo đảm mẫu bị yêu cầu xóa không còn trong bộ huấn luyện mới.

## 8. Minh họa bằng Python: audit metadata, SHA-256 và split

Ví dụ sau sử dụng **metadata ảnh** ở dạng `records.csv`, nhưng phần kiểm tra ID, nhãn, đường dẫn, thời gian, SHA-256 và split có thể tái sử dụng cho tệp âm thanh, văn bản hoặc chuỗi thời gian. Mỗi hàng có các trường:

`sample_id,asset_path,entity_id,label,captured_at,source,split`

Giả định:
- `asset_path` là đường dẫn tương đối dưới thư mục `assets/`.
- `label` nhận một trong hai giá trị `normal`, `defect`; bài toán khác cần thay taxonomy.
- `split` đã được gán để kiểm tra rò rỉ. Nếu chưa chia tập, cần tạo nhóm/cụm trùng trước khi gán.
- Có thể cài `pandas` trong môi trường Python riêng; mã **đọc, kiểm tra và in báo cáo**, không tự xóa hay thay đổi nhãn.
- Dữ liệu minh họa không chứa thông tin riêng tư trong đường dẫn hoặc nhãn.

~~~python
from pathlib import Path
import hashlib

import pandas as pd

DATA_FILE = Path("records.csv")
ASSET_ROOT = Path("assets").resolve()
REQUIRED = {
    "sample_id", "asset_path", "entity_id",
    "label", "captured_at", "source", "split",
}
ALLOWED_LABELS = {"normal", "defect"}
ALLOWED_SPLITS = {"train", "val", "test"}

df = pd.read_csv(DATA_FILE, dtype="string")
missing_columns = REQUIRED - set(df.columns)
if missing_columns:
    raise ValueError(f"Thiếu cột bắt buộc: {sorted(missing_columns)}")

# Giữ nhãn gốc để người kiểm duyệt biết dữ liệu ban đầu.
df["label_normalized"] = df["label"].str.strip().str.casefold()
df["split_normalized"] = df["split"].str.strip().str.casefold()
df["captured_at_parsed"] = pd.to_datetime(
    df["captured_at"], utc=True, errors="coerce"
)

def blank(series):
    return series.isna() | series.str.strip().eq("").fillna(True)

# Cờ chất lượng cấu trúc, không âm thầm sửa dữ liệu.
df["invalid_sample_id"] = blank(df["sample_id"])
df["invalid_entity_id"] = blank(df["entity_id"])
df["invalid_asset_path"] = blank(df["asset_path"])
df["invalid_label"] = ~df["label_normalized"].isin(ALLOWED_LABELS)
df["invalid_split"] = ~df["split_normalized"].isin(ALLOWED_SPLITS)
df["invalid_time"] = df["captured_at_parsed"].isna()
df["duplicate_sample_id"] = (
    df["sample_id"].duplicated(keep=False)
    & ~df["invalid_sample_id"]
)

def sha256_asset(relative_path):
    if pd.isna(relative_path) or not str(relative_path).strip():
        return None
    p = (ASSET_ROOT / str(relative_path)).resolve()
    # Chỉ đọc dữ liệu nằm trong thư mục assets đã định.
    if not p.is_relative_to(ASSET_ROOT):
        raise ValueError(f"Đường dẫn ngoài ASSET_ROOT: {relative_path}")
    if not p.is_file():
        return None
    h = hashlib.sha256()
    with p.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

# SHA-256 kiểm tra byte trùng, KHÔNG bắt ảnh gần trùng.
df["sha256"] = df["asset_path"].map(sha256_asset)
df["missing_asset"] = df["sha256"].isna()

# Nhóm trùng byte. Chỉ dùng hash hợp lệ.
sizes = df["sha256"].value_counts(dropna=True)
df["exact_duplicate_count"] = (
    df["sha256"].map(sizes).fillna(0).astype(int)
)
df["exact_duplicate"] = df["exact_duplicate_count"] > 1

known = df[df["sha256"].notna()]
label_counts = known.groupby("sha256")[
    "label_normalized"
].nunique(dropna=True)
df["conflicting_label_for_same_file"] = (
    df["sha256"].map(label_counts).fillna(0).gt(1)
)

# Rò rỉ do cùng nội dung hoặc cùng thực thể qua nhiều split.
split_count_per_hash = known.groupby("sha256")[
    "split_normalized"
].nunique(dropna=True)
df["hash_cross_split"] = (
    df["sha256"].map(split_count_per_hash).fillna(0).gt(1)
)
split_count_per_entity = (
    df.loc[~df["invalid_entity_id"]]
    .groupby("entity_id")["split_normalized"]
    .nunique(dropna=True)
)
df["entity_cross_split"] = (
    df["entity_id"].map(split_count_per_entity).fillna(0).gt(1)
)

flags = [
    "invalid_sample_id", "invalid_entity_id",
    "invalid_asset_path", "invalid_label", "invalid_split",
    "invalid_time", "duplicate_sample_id", "missing_asset",
    "exact_duplicate", "conflicting_label_for_same_file",
    "hash_cross_split", "entity_cross_split",
]

print("Tổng số hàng:", len(df))
print("Số mẫu gắn từng cờ:")
print(df[flags].sum().sort_values(ascending=False))
print("Phân phối nhãn theo split:")
print(pd.crosstab(df["split_normalized"], df["label_normalized"]))
print("Cần kiểm tra thủ công:")
print(df.loc[df[flags].any(axis=1), [
    "sample_id", "entity_id", "label", "split", *flags,
]].head(30).to_string(index=False))
~~~

**Giới hạn của đoạn mã:**

1. Mã chỉ so sánh **nội dung byte** bằng SHA-256; không phát hiện resize/crop, biến đổi âm thanh hay đoạn văn diễn đạt lại. Để tìm gần trùng, cần thêm một bước riêng phù hợp phương thức.
2. Cờ `entity_cross_split` chỉ là lỗi nếu mục tiêu đánh giá yêu cầu độc lập thực thể. Nếu thiết kế dự báo trong cùng một thực thể ở **tương lai**, có thể cho phép thực thể xuất hiện cả train/test nhưng vẫn phải kiểm soát rò rỉ thời gian.
3. Nếu có lỗi quyền truy cập, lỗi I/O hoặc đường dẫn vượt thư mục gốc, mã không âm thầm bỏ qua mọi lỗi; cần xem xét và xử lý tại nguồn.
4. Không coi `label_normalized` đã được chuẩn hóa chữ hoa/thường là nhãn chính thức mới; các phép đổi tên taxonomy phải có quy tắc và kiểm duyệt.
5. Không tự xóa mẫu được gắn cờ. Một tệp byte giống nhau có thể được thu thập hợp lệ nhiều lần hoặc một entity xuất hiện nhiều lần theo thiết kế.
6. Các phép kiểm tra chỉ tập trung metadata và byte hash. Với ảnh, âm thanh và các tensor số, cần thêm bộ giải mã và kiểm tra kích thước, kênh màu, sample rate, `NaN`, `inf`, thời gian và annotation tương ứng.

### 8.1. Hình dung bộ dữ liệu có vấn đề

Giả sử metadata cho một bài toán kiểm tra lỗi bề mặt gồm các hàng sau. Các chuỗi `h1`, `h2`... chỉ là **ký hiệu băm giả định**, không phải giá trị SHA-256 thực:

| `sample_id` | Byte hash | `entity_id` | Nhãn | Split | Ghi chú |
|---|---|---|---|---|---|
| A01 | h1 | P01 | defect | train | Ảnh gốc |
| A02 | h1 | P01 | defect | train | Bản sao byte |
| A03 | h1 | P01 | normal | test | Cùng ảnh nhưng nhãn khác |
| B01 | h2 | P02 | normal | train | Ảnh mờ, vẫn mở được |
| C01 | h3 | P03 | defect | val | Ảnh của sản phẩm P03 |
| C02 | h4 | P03 | defect | test | Góc chụp khác của P03 |
| D01 | *(trống)* | P04 | defect | test | Tệp thiếu |

Từ dữ liệu này:

- `A01`, `A02`, `A03` thuộc cùng nhóm trùng **chính xác** theo nội dung. `A03` vừa xung đột nhãn, vừa tạo rò rỉ giữa train và test.
- `C01` và `C02` không trùng byte nhưng thuộc cùng thực thể P03. Nếu mục tiêu là dự đoán cho sản phẩm mới, đây là rò rỉ theo thực thể giữa validation và test.
- `B01` mờ **chưa đủ lý do** để loại; cần so với điều kiện chụp thực và khả năng gán nhãn.
- `D01` không thể dùng để huấn luyện hoặc đánh giá ảnh đến khi tệp được khôi phục hoặc tình trạng được xử lý.

Một phương án xử lý là xác minh nhãn của A03 từ ảnh gốc; sau đó gán tất cả mẫu của P01 vào một split duy nhất hoặc loại bản copy thừa theo chính sách. Tương tự, cân nhắc chia lại P03; không xóa thủ công chỉ để cải thiện metric. Sau mọi thay đổi, sinh **phiên bản dữ liệu mới** và chạy lại audit.

## 9. Kiểm định việc làm sạch bằng thực nghiệm có kiểm soát

Làm sạch dữ liệu **không tự động** giúp mô hình tốt hơn. Việc loại nhầm các mẫu khó có thể khiến metric trên test thuận lợi nhưng làm sản phẩm kém hữu dụng.

### 9.1. Thiết kế trước và sau làm sạch

Giả sử có hai phiên bản:

- \(D_0\): dữ liệu ban đầu, sau khi loại các tệp không thể đọc và các lỗi schema tối thiểu bắt buộc.
- \(D_1\): cùng nguồn nhưng nhãn nghi ngờ đã được kiểm duyệt, cụm trùng được xử lý theo quy tắc định sẵn.

Để so sánh hai phiên bản:

1. Giữ một tập test độc lập, đã được kiểm duyệt, **không dùng để quyết định cách làm sạch hay chọn mô hình**.
2. Giữ kiến trúc, optimizer, ngân sách huấn luyện và tiêu chí chọn checkpoint tương đương; ghi lại sự thay đổi về số lượng mẫu.
3. Huấn luyện nhiều seed nếu kết quả dao động; so sánh metric tổng thể **và theo nhóm**, đặc biệt nhóm hiếm.
4. Đánh giá thêm trên dữ liệu gần điều kiện triển khai, nơi có ảnh mờ, nhiễu, biến thể từ ngữ hoặc phân phối mới.
5. Báo cáo cả mặt trái: mất bao nhiêu mẫu, lớp nào bị ảnh hưởng, thời gian kiểm duyệt và chi phí tạo dữ liệu.

Nếu thay đổi đồng thời split, kích thước mạng và cách làm sạch, khó biết nguyên nhân làm metric tăng. Cần thiết kế ablation hợp lý hoặc ghi các thay đổi để không đưa ra kết luận nhân quả vượt quá dữ liệu.

### 9.2. Ví dụ minh họa kết quả, không phải benchmark

Bảng sau là số liệu **giả định** để luyện cách đọc thực nghiệm, không phản ánh hiệu năng thật của CNN hoặc Transformer:

| Phiên bản | Top-1 accuracy trên test độc lập | Recall lớp lỗi hiếm | Số mẫu huấn luyện | Ý nghĩa cần điều tra |
|---|---:|---:|---:|---|
| \(D_0\) | 91,0% | 73,0% | 20.000 | Baseline dữ liệu |
| \(D_1\) | 92,2% | 79,0% | 18.600 | Có dấu hiệu cải thiện nhờ xử lý nhãn và trùng |
| \(D_1\), loại thêm mọi ảnh mờ | 92,8% | 65,0% | 15.200 | Accuracy tăng nhưng bỏ sót nhiều lỗi hiếm |

Trong ví dụ này, phiên bản cuối **không chắc là tốt hơn**: mục tiêu nghiệp vụ có thể đặt nặng recall của lớp lỗi. Phải xét confidence interval, kích thước test, phân phối theo camera và chỉ số chi phí lỗi trước khi quyết định.

### 9.3. Xem dữ liệu là hiện vật có phiên bản

Một báo cáo audit có ích nên ghi:

- ID và phiên bản dataset, ngày thu thập, phạm vi dữ liệu đã kiểm tra.
- Schema và phiên bản taxonomy/annotation guideline.
- Quy tắc fingerprint, thuật toán gần trùng, threshold, phiên bản embedding.
- Số mẫu trước/sau, tỷ lệ bị gắn cờ, số mẫu được xác minh và kết quả phân xử.
- Danh sách mẫu đã sửa/loại/cách ly theo ID với lý do (theo quyền truy cập phù hợp).
- Chiến lược chia tập và các kiểm tra rò rỉ đã chạy.
- Mã/phiên bản công cụ, phiên bản mô hình phát hiện nhãn nghi ngờ, seed.
- Bộ chỉ số thực nghiệm sau làm sạch; giới hạn và nhóm dữ liệu chưa được kiểm tra.

Để tái tạo thí nghiệm, chỉ lưu danh sách package là chưa đủ; **manifest dữ liệu và lịch sử xử lý dữ liệu** quan trọng tương đương phiên bản mô hình.

## 10. Bài tập tự kiểm tra

### Bài 1 — Tìm nguyên nhân metric “quá đẹp”

Một hệ thống nhận diện sự cố âm thanh có 400 cuộc gọi. Mỗi cuộc gọi được cắt thành 20 đoạn chồng lấn và người xây dựng dữ liệu chia ngẫu nhiên 8.000 đoạn vào train/val/test. Mô hình đạt 99% accuracy trên test.

**Câu hỏi:** Vì sao accuracy này có thể đánh giá lạc quan? Bạn sẽ chia tập và phát hiện trùng như thế nào?

### Bài 2 — Phân biệt nhãn sai với nhãn khó

Với một bộ ảnh kiểm tra lỗi, mô hình đánh giá 500 ảnh và chọn ra 50 ảnh có xác suất thấp nhất đối với nhãn đang được gán. Chuyên gia tìm được 18 nhãn sai trong 50 ảnh đó.

**Câu hỏi:** Có thể kết luận tỷ lệ nhãn sai của toàn bộ 500 ảnh bằng \(18/50=36\%\) không? Nêu quy trình ước lượng phù hợp hơn.

### Bài 3 — Giữ hay xóa dữ liệu kém chất lượng?

Hai camera thu ảnh sản phẩm: camera A ảnh rõ, camera B thường bị lóa. Tập train có 90% ảnh A, nhưng môi trường triển khai có khoảng 50% ảnh B.

**Câu hỏi:** Có nên loại toàn bộ ảnh lóa của camera B? Cần kiểm tra những phân phối và thước đo nào?

### Bài 4 — Kiểm tra theo thời gian

Một mô hình dự báo sự cố máy móc trong 24 giờ tới sử dụng các biến:

- Nhiệt độ và độ rung đo đến thời điểm \(t\).
- Tổng thời gian máy ngừng hoạt động trong khoảng \(t\) đến \(t+24\mathrm{h}\).
- Số lần bảo trì trong 30 ngày trước \(t\).

**Câu hỏi:** Biến nào có nguy cơ rò rỉ thông tin và tại sao? Nếu chia cửa sổ dữ liệu theo thời gian, cần lưu ý điều gì về cửa sổ chồng lấn?

### Hướng dẫn đối chiếu

**Bài 1.** Các đoạn trong cùng cuộc gọi có chung giọng, thiết bị, nhiễu nền và nhiều mẫu âm thanh chồng lấn. Chia ngẫu nhiên theo đoạn làm train/test phụ thuộc nhau. Nên chia theo `call_id` (hoặc người nói/thiết bị khi mục tiêu đòi hỏi), sau đó phát hiện fingerprint/overlap giữa split và đo lại kết quả trên cuộc gọi độc lập.

**Bài 2.** Không. 50 ảnh được chọn theo điểm nghi ngờ nên là mẫu **thiên lệch có chủ đích**. Tỷ lệ 36% chỉ mô tả nhóm được ưu tiên kiểm duyệt. Để ước lượng tỷ lệ lỗi trên 500 ảnh, chọn mẫu ngẫu nhiên hoặc phân tầng theo lớp/nguồn, kiểm duyệt độc lập, tính tỷ lệ có trọng số nếu lấy mẫu phân tầng không tương ứng tỷ trọng, kèm khoảng tin cậy.

**Bài 3.** Không nên tự động loại tất cả. Nếu camera B đại diện cho 50% dữ liệu suy luận, loại hết ảnh khó có thể khiến mô hình hoạt động kém trên môi trường thật. Cần phân tích tỷ lệ lỗi nhãn, phân phối camera, mức độ lóa, lớp sản phẩm, metric riêng cho từng camera và mức độ ảnh hưởng tới các trường hợp quan trọng. Có thể bổ sung thu thập/gán nhãn và augmentation phù hợp thay vì xóa.

**Bài 4.** Tổng thời gian ngừng hoạt động trong \([t,t+24\mathrm h]\) chỉ được biết **sau** thời điểm dự báo, nên không thể dùng làm đặc trưng đầu vào. Các biến đo đến \(t\) và 30 ngày trước \(t\) hợp lệ nếu dữ liệu thực sự đã khả dụng đúng lúc. Cần chia theo thời gian, bảo đảm cửa sổ train/test không dùng thông tin tương lai, và cân nhắc khoảng cách (purge/embargo) khi nhãn/horizon kéo dài qua ranh giới split.

## 11. Checklist áp dụng vào một dự án học sâu

- [ ] Định nghĩa nhãn, taxonomy, hướng dẫn phân xử và đơn vị độc lập của dữ liệu.
- [ ] Có schema, nguồn, thời điểm thu thập, `sample_id` và `entity_id` thích hợp.
- [ ] Phát hiện tệp không đọc được, nhãn thiếu/ngoài miền, `NaN`, `inf`, trường hoặc đơn vị không hợp lệ.
- [ ] Kiểm tra trùng chính xác; bổ sung phương pháp gần trùng phù hợp cho ảnh, âm thanh, văn bản, chuỗi hoặc đồ thị.
- [ ] Có hàng đợi kiểm duyệt nhãn nghi ngờ; mô hình chỉ đề xuất, không tự quyết định nhãn đúng.
- [ ] Đánh giá chất lượng nhãn bằng mẫu ngẫu nhiên đại diện và theo từng lớp/nguồn.
- [ ] Chia train/validation/test theo thực thể và thời gian phù hợp; kiểm tra lại rò rỉ xuyên split.
- [ ] Fit mọi bước tiền xử lý có học thống kê chỉ trên train.
- [ ] Lưu phiên bản dữ liệu, lịch sử sửa/loại/cách ly và điều kiện audit.
- [ ] So sánh trước/sau làm sạch bằng cùng mục tiêu, metric, ngân sách và tập test độc lập.
- [ ] Theo dõi thêm dữ liệu mới sau triển khai và xây cơ chế kiểm duyệt khi phát hiện drift.

## Kết luận

Kiểm tra nhãn sai, bản ghi trùng và chất lượng dữ liệu đầu vào là công việc **cần có trước và trong suốt vòng đời mô hình học sâu**. Nhãn nhiễu có thể dạy mạng nơ-ron học điều sai; trùng nội dung và cùng thực thể có thể làm sai lệch đánh giá; chất lượng đầu vào kém hoặc khác điều kiện triển khai có thể khiến mô hình thất bại dù metric nội bộ cao.

Một pipeline đáng tin cậy phải phát hiện vấn đề theo quy tắc rõ ràng, **ưu tiên chuyên gia xác minh các trường hợp mơ hồ**, lưu dấu vết quyết định và kiểm tra rò rỉ trước khi dùng tập đánh giá. Nhờ đó, khi so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trên ảnh, âm thanh, văn bản, chuỗi thời gian hoặc đồ thị, người học có thể tin rằng chênh lệch kết quả phản ánh đúng thí nghiệm hơn là lỗi âm thầm trong dữ liệu.
