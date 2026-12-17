# Thiết lập giới hạn đầu vào và xử lý giá trị chưa từng quan sát

## 1. Vì sao cần giới hạn đầu vào khi triển khai mô hình?

Mô hình thường được huấn luyện trên một tập dữ liệu có cấu trúc, kiểu dữ liệu và phạm vi giá trị tương đối ổn định. Khi đưa vào môi trường thật, đầu vào có thể đến từ nhiều nguồn, phiên bản ứng dụng hoặc quy trình nhập liệu khác nhau. Một cột vốn là số có thể nhận chuỗi; một danh mục có thể xuất hiện giá trị mới; một số đo hợp lệ theo kiểu dữ liệu vẫn có thể vượt xa miền mà mô hình từng thấy.

Nếu không kiểm tra đầu vào, hệ thống có thể:

- Báo lỗi khi gọi mô hình do sai kiểu hoặc thiếu trường.
- Tạo dự đoán vô nghĩa vì sai đơn vị hoặc sai quy ước mã hóa.
- Đưa ra dự đoán thiếu tin cậy với giá trị ngoài miền huấn luyện.
- Âm thầm biến giá trị lạ thành missing hoặc thành một vector toàn số 0.
- Bị khai thác qua payload quá lớn, chuỗi bất thường hoặc dữ liệu không hữu hạn.
- Suy giảm chất lượng mà không có cảnh báo vì phân phối đầu vào đã thay đổi.

**Thiết lập giới hạn đầu vào và xử lý giá trị chưa từng quan sát** là thiết kế hợp đồng dữ liệu và chính sách phản hồi để hệ thống nhận biết đầu vào hợp lệ, đầu vào lạ nhưng có thể xử lý, và đầu vào không an toàn hoặc chưa đủ bằng chứng để dự đoán.

Trong mô-đun **AI_MACHINE_LEARNING**, việc này nối quá trình chuẩn bị dữ liệu và đánh giá mô hình với triển khai thực tế. Mục tiêu là bảo vệ tính nhất quán giữa train và serving, giảm lỗi vận hành, phát hiện thay đổi phân phối và quyết định khi nào mô hình nên dự đoán, cảnh báo hoặc từ chối.

Sau bài học, bạn có thể:

- Phân biệt giới hạn nghiệp vụ, miền quan sát trong train và ngưỡng phát hiện bất thường.
- Thiết kế input contract cho API hoặc batch inference.
- Kiểm tra kiểu, miền số, giá trị hữu hạn, danh mục, missing và kích thước payload.
- Phân biệt category mới với giá trị hiếm hoặc chưa xuất hiện trong train.
- Chọn cách xử lý unknown category mà không giả định mô hình đã học được ý nghĩa của nó.
- Cân nhắc clipping, imputation, mapping, fallback, abstention và từ chối request.
- Nhận diện out-of-distribution (OOD) và giới hạn của các bộ phát hiện OOD.
- Đặt kiểm tra trong pipeline và theo dõi tỷ lệ đầu vào lạ sau triển khai.
- Quản lý phiên bản schema, chính sách tương thích và kiểm thử hồi quy.

## 2. Ba loại giới hạn cần tách biệt

Không nên dùng một ngưỡng duy nhất cho mọi mục đích. Cần phân biệt giới hạn theo ý nghĩa nghiệp vụ, phạm vi dữ liệu huấn luyện và cảnh báo thống kê.

| Loại giới hạn | Cơ sở | Ví dụ | Hành động thường gặp |
| --- | --- | --- | --- |
| Hard domain limit | Định nghĩa vật lý, nghiệp vụ hoặc hợp đồng | Số lượng âm khi biểu diễn số sản phẩm; tuổi ngoài miền được phép theo quy tắc nghiệp vụ | Từ chối hoặc cách ly bản ghi |
| Training support range | Miền giá trị đã quan sát trong dữ liệu train | Thu nhập train nằm chủ yếu trong một khoảng nhất định | Cảnh báo, kiểm tra OOD, đánh giá độ tin cậy |
| Statistical alert threshold | Phân phối tham chiếu và ngưỡng giám sát | Giá trị vượt percentile hoặc z-score cao | Ghi nhận, điều tra hoặc chuyển kiểm tra bổ sung |

### 2.1. Miền train không phải miền hợp lệ tuyệt đối

Giá trị chưa từng xuất hiện trong train không nhất thiết sai. Nếu mô hình được huấn luyện trên khách hàng từ 18 đến 65 tuổi, một khách hàng 67 tuổi có thể hoàn toàn hợp lệ theo nghiệp vụ nhưng nằm ngoài phạm vi dữ liệu đã đánh giá.

Ngược lại, một giá trị nằm trong min/max train vẫn có thể sai ngữ nghĩa. Ví dụ, `amount=500` có thể nằm trong miền train nhưng nguồn inference gửi đơn vị nghìn đồng trong khi train dùng đồng.

Vì vậy:

- Dùng hard domain limits để quyết định dữ liệu có hợp lệ theo định nghĩa hay không.
- Dùng training support để nhận biết mức độ quen thuộc của mô hình với đầu vào.
- Dùng statistical thresholds để phát hiện thay đổi và ưu tiên điều tra, không tự động kết luận dữ liệu sai.

### 2.2. Không đặt giới hạn chỉ từ min/max quan sát

Min/max của train phụ thuộc cỡ mẫu và có thể bị ảnh hưởng bởi ngoại lệ. Nếu dùng chúng làm hard limit, hệ thống sẽ từ chối mọi giá trị hợp lệ nằm ngoài mẫu đã thu thập. Hãy xác định miền cứng từ quy tắc nghiệp vụ; percentile, IQR hoặc khoảng train chỉ nên là tín hiệu cảnh báo trừ khi có lý do đã được xác nhận.

## 3. Thiết kế input contract

Input contract là cam kết giữa nguồn gửi dữ liệu và hệ thống inference về cấu trúc, ý nghĩa và giới hạn đầu vào.

Một hợp đồng tối thiểu nên ghi:

- Tên và phiên bản schema.
- Các trường bắt buộc và tùy chọn.
- Kiểu dữ liệu, định dạng và đơn vị.
- Miền giá trị cứng và danh mục được phép.
- Quy tắc xử lý missing, null, unknown và giá trị mới.
- Quy tắc timestamp và timezone.
- Kích thước tối đa của batch, payload, văn bản hoặc tệp.
- Cách xử lý trường thừa và trường chưa được hỗ trợ.
- Quy tắc tương thích giữa phiên bản client và model.
- Mã lỗi và hành động khi request không hợp lệ.

### 3.1. Ví dụ hợp đồng đầu vào

| Trường | Kiểu | Bắt buộc | Giới hạn / chính sách |
| --- | --- | --- | --- |
| `customer_id` | string | Có | Không rỗng; giới hạn độ dài; không dùng làm feature nếu chỉ là định danh |
| `age` | integer | Có | Miền nghiệp vụ phải được xác nhận; ngoài miền cứng thì từ chối |
| `monthly_income` | number | Có | Không âm; đơn vị VND; giá trị rất lớn cần cảnh báo |
| `channel` | category | Có | Danh mục theo schema; category mới được đánh dấu unknown |
| `region` | category | Không | Missing được phân biệt với category chưa từng thấy |
| `account_age_days` | integer | Có | Không âm; kiểm tra quan hệ với ngày tạo tài khoản |
| `prediction_time` | timestamp | Có | ISO 8601 có timezone; chuẩn hóa về UTC |

### 3.2. Trường thừa và trường thiếu

Trường bắt buộc bị thiếu thường là lỗi hợp đồng. Hệ thống nên từ chối request hoặc dùng một fallback đã được phê duyệt; không tự điền 0 nếu 0 mang ý nghĩa thật.

Trường thừa có thể là một thay đổi upstream. Tùy hợp đồng, hệ thống có thể bỏ qua trường không dùng nhưng cần ghi nhận phiên bản và cảnh báo. Nếu trường thừa làm thay đổi ý nghĩa của một trường hiện có, cần coi đó là thay đổi không tương thích.

### 3.3. Kiểu dữ liệu phải bao gồm ngữ nghĩa

`number` chưa đủ mô tả một trường. Cần biết đó là số nguyên hay số thực, đơn vị gì, có được âm không, độ chính xác bao nhiêu và thời điểm nào giá trị khả dụng. Cùng kiểu dữ liệu nhưng khác đơn vị hoặc khác thời điểm tạo có thể làm mô hình dự đoán sai.

## 4. Kiểm tra kiểu và giá trị hữu hạn

Trước khi đưa dữ liệu vào pipeline, kiểm tra:

- Trường bắt buộc có tồn tại không?
- Kiểu dữ liệu có đúng hoặc chuyển đổi được theo quy tắc rõ ràng không?
- Giá trị số có phải `NaN`, `+inf` hoặc `-inf` không?
- Chuỗi có đúng encoding và giới hạn độ dài không?
- Timestamp có timezone và định dạng hợp lệ không?
- Mảng có đúng số chiều và kích thước không?
- Payload có vượt giới hạn tài nguyên không?

### 4.1. Không âm thầm ép kiểu

Ép kiểu tiện lợi có thể che giấu lỗi. Ví dụ, chuyển chuỗi không hợp lệ thành `NaN` rồi đưa vào imputer có thể biến lỗi upstream thành một dự đoán bình thường.

Nên phân biệt:

- Giá trị missing có chủ đích và được cho phép.
- Chuỗi sai định dạng không thể chuyển đổi.
- Giá trị số không hữu hạn.
- Giá trị hợp lệ nhưng ngoài miền đã quan sát.

Mỗi trường hợp có thể cần mã lỗi và cách xử lý khác nhau.

### 4.2. NaN và vô cực

Một số thuật toán không chấp nhận `NaN` hoặc infinity. Ngay cả khi pipeline có imputer, `+inf` không phải missing thông thường và có thể làm hỏng scaling hoặc tạo giá trị không hữu hạn ở đầu ra.

Không nên thay infinity bằng một số rất lớn mà không có quy tắc. Hãy từ chối hoặc chuyển về missing chỉ khi định nghĩa nghiệp vụ xác nhận đó là cách biểu diễn lỗi nguồn.

## 5. Giới hạn giá trị số

### 5.1. Hard bounds

Hard bounds xuất phát từ quy tắc chắc chắn của miền. Ví dụ, số lượng không thể âm hoặc tỷ lệ được định nghĩa trong `[0, 1]` không thể lớn hơn 1. Khi vi phạm, hệ thống nên từ chối, cách ly hoặc yêu cầu sửa nguồn.

### 5.2. Soft bounds

Soft bounds mô tả vùng thường gặp, chẳng hạn percentile 0,5 đến 99,5 của dữ liệu train. Giá trị nằm ngoài vùng có thể là hiếm nhưng vẫn hợp lệ. Hành động phù hợp thường là cảnh báo, ghi log hoặc chạy kiểm tra bổ sung.

### 5.3. Clipping / winsorization

Clipping thay giá trị vượt ngưỡng bằng giới hạn gần nhất:

\[
x_{clip}=\min(\max(x,L),U).
\]

Clipping có thể giảm ảnh hưởng của ngoại lệ, nhưng làm mất thông tin về độ lớn thật. Nếu dùng, cần:

- Chọn ngưỡng từ nghiệp vụ hoặc chỉ fit trên training data.
- Dùng cùng quy tắc ở train và inference.
- Ghi lại tỷ lệ và mức độ giá trị bị clip.
- Kiểm tra tác động lên metric và calibration.
- Cân nhắc thêm cờ `was_clipped` để mô hình hoặc hệ thống giám sát biết có biến đổi.

Không clip một giá trị vi phạm hard domain limit để biến request sai thành hợp lệ. Ví dụ, nếu trường số lượng âm là lỗi hợp đồng, biến nó thành 0 sẽ che giấu lỗi nguồn.

### 5.4. Robust scaling không thay thế kiểm tra miền

RobustScaler hoặc StandardScaler có thể giúp thuật toán ít nhạy với thang đo, nhưng không xác minh dữ liệu đúng đơn vị hay hợp lệ. Một giá trị sai đơn vị vẫn có thể đi qua scaler và tạo dự đoán sai.

## 6. Xử lý category chưa từng quan sát

Một category mới có thể xuất hiện khi sản phẩm mở rộng, nguồn dữ liệu thêm mã hoặc một giá trị cũ được viết theo cách khác. Cần phân biệt ít nhất ba tình huống:

1. **Known category:** thuộc danh mục và đã xuất hiện đủ trong train.
2. **Allowed but unseen category:** được schema cho phép nhưng không xuất hiện trong train hoặc chỉ có rất ít mẫu.
3. **Unknown to schema:** không nằm trong danh mục được hợp đồng cho phép.

Ba trường hợp không nên được xử lý giống nhau.

### 6.1. Unknown category không đồng nghĩa missing

Missing nghĩa là không có giá trị. Unknown nghĩa là có giá trị nhưng hệ thống chưa biết hoặc chưa hỗ trợ. Nếu gộp cả hai vào cùng một sentinel, nhóm phát triển sẽ mất khả năng phân biệt lỗi thu thập với thay đổi danh mục.

Nên giữ cờ riêng, ví dụ:

- `channel_is_missing`
- `channel_is_unseen`
- `channel_is_invalid`

### 6.2. One-hot encoding và `handle_unknown`

Với scikit-learn `OneHotEncoder`:

- `handle_unknown="error"` làm pipeline báo lỗi khi gặp category không có trong lúc fit.
- `handle_unknown="ignore"` mã hóa category chưa biết thành vector toàn số 0 cho trường đó.
- `handle_unknown="infrequent_if_exist"` có thể ánh xạ category lạ vào nhóm infrequent nếu encoder đã tạo nhóm này theo cấu hình phù hợp.

`handle_unknown="ignore"` giúp tránh exception nhưng không có nghĩa mô hình đã học ý nghĩa của category mới. Nếu vector toàn số 0 chưa từng xuất hiện trong train, dự đoán tương ứng không có bằng chứng rằng nó đáng tin.

### 6.3. Nhóm `__OTHER__` hoặc infrequent category

Có thể gom các category hiếm trong train thành nhóm `__OTHER__` nếu chúng có ý nghĩa tương đối tương đồng và có đủ ví dụ để mô hình học. Khi inference xuất hiện category mới, có thể ánh xạ vào nhóm này nếu chính sách đã được kiểm chứng.

Nếu nhóm `__OTHER__` không có mẫu hoặc không đại diện cho category mới, ánh xạ vào đó chỉ thay đổi định dạng đầu vào chứ không tạo ra kiến thức. Khi đó nên cảnh báo, abstain hoặc chuyển kiểm tra thủ công.

### 6.4. Category được schema cho phép nhưng chưa có trong train

Một category có thể hợp lệ về nghiệp vụ nhưng chưa từng xuất hiện trong train. Không nên tự động từ chối nó như dữ liệu sai; cũng không nên dự đoán như thể mô hình đã được đánh giá trên category đó.

Chính sách có thể là:

- Cho phép qua bước schema nhưng đánh dấu `unseen_in_training`.
- Chuyển request sang fallback hoặc human review.
- Thu thập dữ liệu có kiểm soát và đánh giá lại.
- Chỉ bật dự đoán sau khi có đủ bằng chứng về hiệu năng.

## 7. Xử lý giá trị số ngoài phạm vi train

Giá trị số ngoài min/max train không tự động là invalid. Hãy xét:

- Giá trị có vi phạm định nghĩa nghiệp vụ không?
- Đơn vị và nguồn có đúng không?
- Giá trị có hợp lý trong quần thể mục tiêu không?
- Mô hình có đủ dữ liệu ở vùng lân cận không?
- Dự đoán có ổn định với những thay đổi nhỏ không?

Ví dụ, nếu train có độ tuổi từ 18 đến 65 nhưng hệ thống được phép phục vụ người 66 tuổi, đó là đầu vào hợp lệ theo nghiệp vụ nhưng ngoài vùng train. Hệ thống có thể đưa cảnh báo và chuyển đánh giá bổ sung thay vì tự clip tuổi về 65.

### 7.1. Phân biệt extrapolation và interpolation

- **Interpolation:** dự đoán trong vùng dữ liệu có hỗ trợ tương đối tốt.
- **Extrapolation:** dự đoán ngoài vùng đã quan sát hoặc ngoài quan hệ mà mô hình học được.

Mô hình tuyến tính có thể tạo số dự đoán ngoài miền mà vẫn hợp lệ về mặt toán học. Mô hình cây thường cho dự đoán gần các vùng lá cuối, nhưng điều đó không bảo đảm đáng tin ngoài miền train. Không có thuật toán phổ quát tự biết khi nào extrapolation an toàn.

### 7.2. Cảnh báo theo percentile hoặc IQR

Có thể dùng percentile, IQR hoặc z-score để đánh dấu giá trị hiếm. Các ngưỡng này phải được fit từ train/reference set và lưu cùng phiên bản. Chúng là tín hiệu thống kê, không phải quy tắc nghiệp vụ.

Nếu phân phối lệch mạnh hoặc có nhiều nhóm, z-score toàn cục có thể không phù hợp. Có thể cần ngưỡng theo nhóm hoặc phương pháp robust, nhưng phải tránh tạo quá nhiều nhóm nhỏ thiếu ổn định.

## 8. Missing, null và sentinel values

Missing cần có chính sách riêng theo trường:

- Trường bắt buộc: từ chối hoặc fallback nếu thiếu.
- Trường tùy chọn: dùng imputer đã fit và có thể thêm missing indicator.
- Trường có ý nghĩa “không áp dụng”: dùng trạng thái riêng nếu khác với missing.
- Trường bị ẩn theo quyền riêng tư: không giả định giá trị bằng 0.

Sentinel như `-1`, `9999`, `"unknown"` có thể va chạm với giá trị hợp lệ. Nếu cần sentinel, nên dùng một trạng thái được dành riêng và kiểm tra nó không thể xuất hiện như giá trị thật.

Không nên thay tất cả missing bằng 0. Với số tiền, 0 có thể có nghĩa không phát sinh; với số lần sự kiện, 0 là một quan sát hợp lệ. Việc gộp missing với zero làm thay đổi ý nghĩa feature.

## 9. Phát hiện đầu vào ngoài phân phối (OOD)

OOD là tình huống đầu vào khác đáng kể so với phân phối dữ liệu mà mô hình được huấn luyện hoặc đánh giá. Một request có thể vượt hard limit, nhưng OOD cũng có thể xuất hiện dù từng trường riêng lẻ nằm trong miền hợp lệ.

Ví dụ, từng giá trị thu nhập, tuổi và tỷ lệ nợ đều hợp lệ, nhưng tổ hợp của chúng hiếm hoặc không xuất hiện trong dữ liệu tham chiếu.

### 9.1. Các mức khác nhau

- **Univariate outlier:** một feature có giá trị hiếm.
- **Multivariate outlier:** tổ hợp nhiều feature khác thường.
- **Covariate shift:** phân phối đầu vào thay đổi.
- **Label shift:** tỷ lệ lớp thay đổi.
- **Concept drift:** quan hệ giữa đầu vào và nhãn thay đổi.
- **Schema drift:** cấu trúc hoặc định nghĩa trường thay đổi.

Không phải mọi OOD đều làm dự đoán sai, và không phải mọi dự đoán sai đều do OOD. Phát hiện OOD là một tín hiệu để điều tra và điều phối hành động.

### 9.2. Cách phát hiện

Một số cách thường dùng:

- Kiểm tra domain/range và category.
- So sánh histogram, quantile, PSI hoặc Jensen-Shannon divergence.
- Khoảng cách tới láng giềng gần nhất trong không gian feature đã chuẩn hóa.
- Isolation Forest hoặc Local Outlier Factor.
- Mật độ hoặc likelihood từ mô hình phù hợp.
- Ensemble disagreement hoặc độ bất định dự đoán.
- Bộ phát hiện OOD chuyên biệt cho mô hình ảnh/văn bản.

Mỗi phương pháp có giới hạn. Confidence cao không bảo đảm đầu vào in-distribution; một số mô hình vẫn tự tin trên dữ liệu lạ. Ngược lại, một mẫu hiếm nhưng hợp lệ có thể bị đánh dấu OOD.

### 9.3. Đánh giá bộ phát hiện OOD

Không chỉ chọn threshold theo dữ liệu train. Cần xây dựng tập kiểm tra gồm:

- Mẫu in-distribution đại diện.
- Các kiểu shift hoặc OOD có ý nghĩa.
- Trường hợp hợp lệ nhưng hiếm.
- Trường hợp sai schema hoặc hard-domain violation.

Đo false alarm rate, detection rate, tỷ lệ abstain và tác động đến metric trên mẫu bình thường. Nếu detector chặn quá nhiều mẫu hợp lệ, hệ thống có thể gây gián đoạn dịch vụ hoặc bất lợi cho nhóm ít được đại diện.

## 10. Chọn hành động: sửa, clip, map, fallback hay từ chối

Không có một hành động phù hợp cho mọi vi phạm. Chính sách cần dựa trên mức độ nghiêm trọng và bằng chứng.

| Tình huống | Hành động có thể phù hợp | Điều kiện / lưu ý |
| --- | --- | --- |
| Thiếu trường bắt buộc | Reject hoặc fallback | Không tự điền giá trị giả |
| Sai kiểu nhưng có quy tắc chuyển đổi rõ | Parse và ghi nhận | Kiểm tra tỷ lệ parse lỗi, đơn vị và timezone |
| Vi phạm hard domain | Reject/quarantine | Không clip để che giấu lỗi nghiệp vụ |
| Ngoài soft range nhưng hợp lệ | Warn, monitor, có thể dự đoán có điều kiện | Đánh giá support và độ tin cậy |
| Category mới ngoài schema | Reject hoặc quarantine | Cập nhật schema sau khi xác minh |
| Category hợp lệ nhưng chưa thấy trong train | Abstain, fallback hoặc human review | Chưa có bằng chứng mô hình xử lý tốt |
| Category hiếm đã gom thành `__OTHER__` có dữ liệu đại diện | Map vào nhóm infrequent | Đánh giá nhóm này và theo dõi unknown rate |
| Feature tùy chọn bị thiếu | Impute theo pipeline đã fit | Theo dõi missingness và missing indicator |
| Feature quá cũ | Refresh, fallback hoặc abstain | Dùng TTL đã định nghĩa |
| Payload quá lớn hoặc định dạng không hỗ trợ | Reject | Giới hạn tài nguyên và bảo vệ endpoint |
| OOD đa biến | Cảnh báo, abstain hoặc review | Xác minh detector và false alarm |

### 10.1. Reject

Reject phù hợp khi request vi phạm hợp đồng hoặc không thể xử lý an toàn. Response nên có mã lỗi ổn định, thông báo không chứa dữ liệu nhạy cảm và hướng khắc phục nếu có thể.

### 10.2. Clip

Clip chỉ phù hợp khi giới hạn đã được xác định, hành động có ý nghĩa và đã được đánh giá. Ghi lại giá trị bị clip và tỷ lệ clipping. Không dùng clipping để biến giá trị sai đơn vị hoặc hard-domain violation thành đầu vào hợp lệ.

### 10.3. Map unknown

Mapping category mới vào `__OTHER__` chỉ nên làm khi nhóm đó được đại diện trong train và đã đánh giá. Nếu không, mapping không khiến mô hình hiểu category mới.

### 10.4. Fallback và abstention

Fallback có thể là quy trình thủ công, mô hình dự phòng đã đánh giá hoặc câu trả lời “chưa đủ điều kiện dự đoán”. Abstention là lựa chọn có chủ đích khi mô hình hoặc hệ thống không có đủ bằng chứng để đưa ra dự đoán đáng tin.

Fallback phải có chủ sở hữu, SLA, giới hạn tải và cách ghi nhận. Không chuyển tất cả đầu vào lạ sang con người nếu đội vận hành không có năng lực xử lý tương ứng.

## 11. Xử lý unknown theo từng loại dữ liệu

### 11.1. Numeric features

- Kiểm tra kiểu, finite, hard range và unit.
- Ghi nhận giá trị ngoài training support.
- Chỉ clip theo ngưỡng đã xác nhận.
- Cân nhắc cờ out-of-range để giám sát.
- Nếu tổ hợp nhiều feature lạ, dùng OOD check bổ sung.

### 11.2. Categorical features

- Chuẩn hóa khoảng trắng, chữ hoa/thường và alias theo quy tắc đã công bố.
- Phân biệt missing, category mới và lỗi chính tả.
- Ghi nhận category unseen trong train.
- Chỉ map vào `__OTHER__` nếu đã có dữ liệu đại diện.
- Cập nhật schema và retrain/evaluate khi danh mục mới có ý nghĩa.

### 11.3. Text features

- Kiểm tra encoding, độ dài, ngôn ngữ và ký tự điều khiển.
- Đặt giới hạn số ký tự/token và kích thước request.
- Xử lý văn bản rỗng khác với văn bản chưa biết ngôn ngữ.
- Theo dõi ngôn ngữ hoặc kiểu nội dung ngoài phạm vi.
- Không giả định tokenizer/model hiểu tốt nội dung chỉ vì nó tạo được token ID.

### 11.4. Image/audio/file inputs

- Kiểm tra MIME type, định dạng thực, kích thước và số chiều.
- Giới hạn độ phân giải, thời lượng và số frame.
- Kiểm tra file hỏng, metadata bất thường và dữ liệu rỗng.
- Đặt giới hạn tài nguyên giải mã để tránh request gây cạn kiệt tài nguyên.
- Theo dõi thiết bị, điều kiện ánh sáng/âm thanh và miền dữ liệu chưa đánh giá.

## 12. Giới hạn tài nguyên và an toàn endpoint

Giới hạn đầu vào không chỉ liên quan đến chất lượng dự đoán. Một request hợp lệ về nghiệp vụ vẫn có thể gây quá tải nếu payload quá lớn hoặc yêu cầu xử lý quá nhiều.

Các giới hạn thường cần thiết:

- Kích thước request tối đa.
- Số bản ghi tối đa trong một batch.
- Độ dài tối đa của từng chuỗi và tổng token.
- Kích thước file, độ phân giải ảnh hoặc thời lượng audio.
- Số chiều và shape của tensor.
- Timeout, rate limit và concurrency limit.
- Số lần retry và giới hạn queue.
- Kiểm tra kiểu file thực tế thay vì chỉ tin phần mở rộng.

Các giới hạn phải phù hợp với SLA và tài nguyên đã kiểm thử. Request vượt giới hạn nên nhận lỗi có cấu trúc; không được âm thầm cắt dữ liệu nếu việc cắt làm thay đổi ý nghĩa.

## 13. Đặt input guard trong pipeline inference

Kiểm tra đầu vào nên chạy trước bước tiền xử lý và dự đoán. Một pipeline phục vụ mô hình có thể gồm:

```mermaid
flowchart TD
    A[Request] --> B[Kiểm tra kích thước và định dạng]
    B --> C{Schema hợp lệ?}
    C -- Không --> R[Reject / sửa nguồn]
    C -- Có --> D[Domain và unit checks]
    D --> E{Hard limit vi phạm?}
    E -- Có --> R
    E -- Không --> F[Unknown / missing / freshness checks]
    F --> G{Có đủ điều kiện dự đoán?}
    G -- Không --> H[Fallback / abstain / human review]
    G -- Có --> I[Preprocessing đã fit]
    I --> J[Model inference]
    J --> K[Post-processing và kiểm tra output]
    K --> L[Response + monitoring log]
```

### 13.1. Thứ tự kiểm tra

Một thứ tự thực dụng:

1. Xác thực request size, content type và cấu trúc JSON.
2. Kiểm tra schema version và trường bắt buộc.
3. Parse kiểu dữ liệu theo quy tắc tường minh.
4. Kiểm tra finite, hard range, đơn vị và quan hệ liên trường.
5. Đánh dấu missing, unknown category và giá trị ngoài training support.
6. Kiểm tra freshness và thời điểm khả dụng.
7. Áp dụng chính sách reject, transform, fallback hoặc abstain.
8. Chạy preprocessing và mô hình đúng phiên bản.
9. Kiểm tra đầu ra hữu hạn, đúng shape và trong miền kỳ vọng.
10. Ghi log tối thiểu cần thiết để giám sát và điều tra.

### 13.2. Không nhân bản logic train và serving

Nếu train dùng một quy tắc chuẩn hóa category nhưng serving dùng quy tắc khác, mô hình có thể gặp train-serving skew. Nên đóng gói preprocessing cùng model artifact hoặc dùng cùng thư viện/định nghĩa feature cho cả hai môi trường.

Các quy tắc hard validation có thể nằm ở API boundary, nhưng mapping, imputation, scaling và encoding cần được version hóa cùng pipeline. Nếu logic được triển khai ở hai nơi, cần kiểm thử tương đương.

## 14. Ví dụ Python: kiểm tra schema và phân loại giá trị lạ

Ví dụ sau minh họa input guard cho dữ liệu bảng bằng pandas. Các miền và danh mục chỉ là ví dụ; cần thay bằng data contract thực tế. Hàm phân biệt lỗi cứng với category không nằm trong danh mục và category được phép nhưng chưa xuất hiện trong train.

~~~python
import numpy as np
import pandas as pd


NUMERIC_BOUNDS = {
    "age": (0, 120),
    "monthly_income": (0, 500_000_000),
}

ALLOWED_CATEGORIES = {
    "channel": {"web", "mobile", "store"},
    "region": {"north", "central", "south"},
}

# Miền đã quan sát trong train chỉ dùng để cảnh báo, không phải hard limit.
TRAINING_NUMERIC_RANGES = {
    "age": (18, 70),
    "monthly_income": (0, 200_000_000),
}

# Trong thực tế, lấy tập này từ dữ liệu train đã version hóa.
TRAINED_CATEGORIES = {
    "channel": {"web", "mobile"},
    "region": {"north", "central", "south"},
}

REQUIRED_COLUMNS = set(NUMERIC_BOUNDS) | set(ALLOWED_CATEGORIES)


def validate_and_classify_inputs(frame):
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Đầu vào phải là pandas DataFrame")
    if frame.empty:
        raise ValueError("Batch rỗng")

    missing_columns = REQUIRED_COLUMNS.difference(frame.columns)
    extra_columns = set(frame.columns).difference(REQUIRED_COLUMNS)
    if missing_columns:
        raise ValueError(f"Thiếu trường bắt buộc: {sorted(missing_columns)}")
    if extra_columns:
        raise ValueError(f"Trường chưa được hỗ trợ: {sorted(extra_columns)}")

    clean = frame.copy()
    report = {
        "unknown_schema_categories": {},
        "allowed_but_unseen_categories": {},
        "numeric_outside_training_domain": {},
    }

    # Numeric parse: phân biệt missing với chuỗi không chuyển đổi được.
    for column, (lower, upper) in NUMERIC_BOUNDS.items():
        original = clean[column]
        parsed = pd.to_numeric(original, errors="coerce")
        parse_error = original.notna() & parsed.isna()
        if parse_error.any():
            raise ValueError(
                f"{column}: có {int(parse_error.sum())} giá trị không phải số"
            )

        non_missing = parsed.notna()
        finite = pd.Series(True, index=clean.index)
        finite.loc[non_missing] = np.isfinite(parsed.loc[non_missing].astype(float))
        if (~finite).any():
            raise ValueError(f"{column}: có NaN hoặc infinity không hợp lệ")

        hard_invalid = non_missing & ((parsed < lower) | (parsed > upper))
        if hard_invalid.any():
            raise ValueError(
                f"{column}: {int(hard_invalid.sum())} giá trị vi phạm hard domain"
            )

        clean[column] = parsed

        train_lower, train_upper = TRAINING_NUMERIC_RANGES[column]
        outside_training_support = non_missing & (
            (parsed < train_lower) | (parsed > train_upper)
        )
        report["numeric_outside_training_domain"][column] = {
            "count": int(outside_training_support.sum()),
            "examples": parsed.loc[outside_training_support].head(5).tolist(),
        }

    # Category: unknown-to-schema và allowed-but-unseen là hai trạng thái riêng.
    for column, allowed in ALLOWED_CATEGORIES.items():
        values = clean[column].astype("string").str.strip()
        missing = values.isna()
        unknown_schema = values.notna() & ~values.isin(allowed)
        unseen_train = values.notna() & values.isin(allowed) & ~values.isin(
            TRAINED_CATEGORIES[column]
        )

        report["unknown_schema_categories"][column] = sorted(
            values[unknown_schema].dropna().unique().tolist()
        )
        report["allowed_but_unseen_categories"][column] = sorted(
            values[unseen_train].dropna().unique().tolist()
        )
        clean[column] = values

    # Không tự động dự đoán cho category ngoài schema hoặc chưa có trong train.
    blocked = pd.Series(False, index=clean.index)
    for column in ALLOWED_CATEGORIES:
        values = clean[column]
        blocked |= values.notna() & ~values.isin(TRAINED_CATEGORIES[column])

    report["blocked_rows"] = int(blocked.sum())
    report["accepted_rows"] = int((~blocked).sum())
    return clean, ~blocked, report


clean_batch, prediction_mask, report = validate_and_classify_inputs(request_batch)
print(report)

# Chỉ dự đoán các hàng đã qua policy; hàng còn lại được chuyển fallback/review.
accepted = clean_batch.loc[prediction_mask]
if not accepted.empty:
    probabilities = model.predict_proba(accepted)
else:
    probabilities = np.empty((0, 2))
~~~

### 14.1. Diễn giải ví dụ

- Giá trị số ngoài hard domain bị từ chối, không bị clip âm thầm.
- Category không nằm trong schema được ghi riêng.
- Category được schema cho phép nhưng không xuất hiện trong train cũng được đánh dấu.
- Missing category được giữ là missing; chính sách imputation cần được thực hiện trong pipeline đã fit.
- Các hàng có category chưa được hỗ trợ không được gửi vào mô hình trong ví dụ này; chúng cần fallback hoặc đánh giá bổ sung.

Ví dụ chỉ minh họa logic. Hệ thống thật cần xử lý batch một cách nguyên tử hoặc trả trạng thái từng hàng theo hợp đồng API, ghi log an toàn và giới hạn kích thước request. Cần bổ sung kiểm tra kiểu timestamp, đơn vị, freshness và quan hệ liên trường nếu schema yêu cầu.

## 15. Ví dụ pipeline với OneHotEncoder và unknown policy

`OneHotEncoder(handle_unknown="ignore")` có thể ngăn lỗi kỹ thuật khi category lạ xuất hiện, nhưng không tự bảo đảm dự đoán đáng tin. Một chính sách an toàn là kiểm tra category trước, chỉ cho mô hình xử lý category đã có bằng chứng; category mới được chuyển review.

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


numeric_columns = ["age", "monthly_income"]
categorical_columns = ["channel", "region"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_columns),
    ("categorical", categorical_pipeline, categorical_columns),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])

# X_train đã qua schema/domain validation; không resample validation/test.
model.fit(X_train, y_train)

# Khi serving: chạy input guard trước.
clean_batch, prediction_mask, report = validate_and_classify_inputs(request_batch)
accepted = clean_batch.loc[prediction_mask]
if len(accepted):
    scores = model.predict_proba(accepted)
~~~

### 15.1. Giới hạn của `handle_unknown="ignore"`

Encoder sẽ tạo vector toàn số 0 cho category chưa biết trong cột tương ứng. Điều này tránh exception nhưng không tạo hệ số đã học cho category đó. Trong ví dụ, input guard chặn category chưa thấy trong train trước khi gọi model, vì vậy `ignore` chỉ là lớp bảo vệ bổ sung chứ không phải chính sách unknown chính.

Nếu muốn dùng nhóm `__OTHER__`, cần gom các category hiếm trong train thành nhóm đó, bảo đảm nhóm có đủ mẫu và đánh giá hiệu năng của nhóm. Không chỉ thêm tên `__OTHER__` vào encoder rồi cho rằng mô hình đã hiểu mọi category mới.

## 16. Monitoring giá trị lạ sau triển khai

Đầu vào lạ cần được đo và theo dõi theo thời gian. Những chỉ số hữu ích gồm:

- Tỷ lệ request vi phạm schema.
- Tỷ lệ hard-domain rejection theo feature.
- Tỷ lệ giá trị ngoài training support.
- Tỷ lệ category mới, category unseen trong train và missing.
- Tỷ lệ clipping hoặc mapping vào `__OTHER__`.
- Tỷ lệ OOD alert, abstention, fallback và human review.
- Phân phối feature theo nguồn, nhóm và thời gian.
- Tỷ lệ lỗi API, latency và batch size.
- Metric thực tế khi nhãn được xác nhận.

### 16.1. Phân biệt cảnh báo với sự cố

Một category mới xuất hiện một lần không nhất thiết là sự cố. Nếu tỷ lệ category mới tăng đột ngột, tập trung ở một nguồn hoặc trùng thời điểm deploy upstream, đó có thể là schema drift cần điều tra.

Ngưỡng cảnh báo nên dựa trên baseline, volume và mức rủi ro. Có thể đặt ngưỡng tuyệt đối cho hard violations và ngưỡng thống kê cho drift. Mỗi cảnh báo cần có chủ sở hữu và quy trình phản hồi.

### 16.2. Không log dữ liệu nhạy cảm không cần thiết

Log nên lưu mã lỗi, tên feature, schema version, nguồn và thống kê tổng hợp. Chỉ lưu raw input khi có mục đích, quyền truy cập, thời hạn lưu và biện pháp bảo vệ phù hợp. Tránh ghi toàn bộ payload hoặc thông tin cá nhân vào log ứng dụng mặc định.

## 17. Cập nhật schema và mô hình khi category mới trở nên phổ biến

Khi category mới được xác nhận hợp lệ và xuất hiện đủ nhiều, nhóm có thể:

1. Cập nhật schema và data dictionary.
2. Thu thập dữ liệu đại diện có nhãn cho category mới.
3. Quyết định giữ category riêng hay gom vào nhóm chung.
4. Cập nhật preprocessing và huấn luyện lại nếu cần.
5. Đánh giá trên tập test hoặc thời gian holdout có category mới.
6. Kiểm tra hiệu năng tổng thể và theo category.
7. Phát hành schema/model version tương thích và có rollback.

Không cập nhật danh mục ngay chỉ vì một chuỗi lạ xuất hiện. Cần xác minh đó là category hợp lệ, lỗi chính tả, mã cũ hay hành vi bất thường.

## 18. Versioning và tương thích

Schema version, feature definition và model version cần được liên kết.

| Thay đổi | Tương thích? | Hành động đề xuất |
| --- | --- | --- |
| Thêm trường optional không dùng bởi model | Có thể tương thích | Kiểm thử client cũ và log trường mới |
| Thêm trường required | Thường không tương thích với client cũ | Tăng schema version và rollout có giai đoạn |
| Đổi đơn vị của trường | Không tương thích về ngữ nghĩa | Version mới, chuyển đổi rõ ràng và đánh giá lại |
| Đổi kiểu hoặc encoding | Có thể phá pipeline | Version mới và migration |
| Thêm category hợp lệ | Tương thích schema nhưng có thể chưa tương thích model | Kiểm tra train support, unknown policy và đánh giá |
| Đổi hard bounds | Thay đổi chính sách chấp nhận request | Rà soát tác động, phê duyệt và kiểm thử |
| Đổi preprocessing | Có thể làm thay đổi dự đoán | Tăng model/pipeline version và chạy regression tests |

API nên có cách xác định phiên bản schema hoặc contract. Nếu model chỉ hỗ trợ một schema version, endpoint cần từ chối phiên bản không tương thích thay vì tự đoán mapping.

## 19. Kiểm thử chính sách đầu vào

Trước khi phát hành, cần kiểm thử không chỉ các trường hợp hợp lệ mà cả trường hợp biên và lạ.

| Nhóm test | Ví dụ | Kết quả mong đợi |
| --- | --- | --- |
| Valid input | Đủ trường, kiểu và miền hợp lệ | Dự đoán thành công |
| Missing required | Thiếu `age` | Reject hoặc fallback theo contract |
| Wrong type | `monthly_income="unknown"` | Lỗi parse rõ ràng |
| Non-finite | `monthly_income=inf` | Reject |
| Hard range violation | `age=-4` | Reject/quarantine |
| Soft outlier | Thu nhập cao nhưng hợp lệ | Cảnh báo hoặc policy đã đánh giá |
| Known category | `channel="mobile"` | Dự đoán theo pipeline |
| Allowed but unseen | Category có trong schema nhưng chưa có trong train | Abstain/review nếu chưa đánh giá |
| Unknown to schema | `channel="new_source_x"` | Reject/quarantine hoặc quy trình cập nhật schema |
| Missing optional | Thiếu `region` | Impute theo pipeline và ghi nhận missing |
| Stale feature | Timestamp vượt TTL | Refresh/fallback/abstain |
| Large payload | Batch vượt giới hạn | Reject với mã lỗi ổn định |
| Schema mismatch | Client gửi version không hỗ trợ | Reject hoặc dùng adapter đã kiểm thử |

### 19.1. Regression tests

Khi cập nhật model hoặc preprocessing, lưu một bộ request đại diện gồm:

- Mẫu hợp lệ thông thường.
- Giá trị gần hard boundary.
- Giá trị missing và unknown.
- Giá trị ngoài training support nhưng hợp lệ nghiệp vụ.
- Các tổ hợp feature hiếm.
- Payload có kích thước gần giới hạn.

So sánh hành vi validation, mã lỗi, output shape và dự đoán giữa các phiên bản. Không yêu cầu mọi dự đoán giữ nguyên nếu model thay đổi có chủ đích; cần kiểm tra chênh lệch nằm trong phạm vi được chấp nhận.

## 20. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng min/max train làm hard limit | Từ chối giá trị hợp lệ chưa xuất hiện | Tách domain bounds khỏi training support |
| Clip mọi giá trị vượt ngưỡng | Che giấu sai đơn vị hoặc lỗi nguồn | Reject hard violations; chỉ clip soft outlier theo policy |
| Dùng `handle_unknown="ignore"` rồi coi là đã xử lý unknown | Mô hình có thể nhận vector không có bằng chứng huấn luyện | Theo dõi unseen và abstain/review nếu cần |
| Gộp missing và unknown | Mất thông tin về nguyên nhân | Dùng trạng thái và metric riêng |
| Map category mới vào `__OTHER__` không có mẫu train | Encoder chạy nhưng mô hình chưa học ý nghĩa nhóm | Tạo nhóm infrequent có dữ liệu đại diện hoặc fallback |
| Thay giá trị lỗi bằng 0 | Tạo quan sát giả và thay đổi ý nghĩa feature | Reject hoặc xử lý missing theo contract |
| Chỉ kiểm tra từng feature riêng lẻ | Bỏ sót tổ hợp đa biến bất thường | Bổ sung OOD checks và quan hệ liên trường |
| Dùng confidence cao làm bằng chứng input hợp lệ | Mô hình có thể tự tin trên OOD | Đánh giá detector và theo dõi distribution |
| Tự động cập nhật schema khi thấy category mới | Chấp nhận typo hoặc dữ liệu độc hại | Xác minh nguồn và phê duyệt thay đổi |
| Không giới hạn kích thước payload | Tăng latency hoặc cạn tài nguyên | Đặt request, batch, token và timeout limits |
| Validation khác giữa train và serving | Train-serving skew | Dùng chung preprocessing và version hóa |
| Không đo tỷ lệ abstention/fallback | Không biết hệ thống đang bỏ qua bao nhiêu request | Theo dõi và đặt năng lực xử lý tương ứng |

## 21. Bài tập tự luyện

### Bài 1 — Phân biệt ba loại giới hạn

Một mô hình dự đoán nhu cầu dùng dữ liệu `daily_orders`. Trong train, giá trị quan sát nằm từ 0 đến 8.000. Theo định nghĩa nghiệp vụ, số đơn trong ngày là số nguyên không âm và không có giới hạn trên cố định. Một ngày triển khai có 9.500 đơn.

1. Giá trị 9.500 có vi phạm hard domain limit không?
2. Nó có nằm ngoài training support không?
3. Nên reject, clip hay cảnh báo? Giải thích.
4. Cần kiểm tra thêm điều gì trước khi kết luận đây là dữ liệu hợp lệ?

### Bài 2 — Xử lý category mới

Một mô hình phân loại yêu cầu hỗ trợ được huấn luyện với `channel` gồm `web`, `mobile` và `store`. Sau triển khai xuất hiện `partner_api`, một category hợp lệ theo hệ thống nguồn nhưng chưa có trong train.

1. Category này là unknown-to-schema hay allowed-but-unseen nếu schema đã được cập nhật cho phép?
2. Vì sao `handle_unknown="ignore"` không bảo đảm dự đoán đáng tin?
3. Đề xuất chính sách tạm thời.
4. Cần làm gì trước khi bật dự đoán tự động cho category này?

### Bài 3 — Phân biệt missing và unknown

Trong một batch, `region` có ba trạng thái: null, `"south"` (đã biết) và `"island_x"` (giá trị mới).

1. Vì sao không nên ánh xạ cả null và `island_x` thành cùng một giá trị?
2. Cần theo dõi các tỷ lệ nào?
3. Trường hợp nào có thể dùng imputation?
4. Trường hợp nào cần review hoặc cập nhật schema?

### Bài 4 — Chọn hành động cho giá trị số

Trường `age` có hard domain `[0, 120]`, trong khi train chủ yếu có giá trị `[18, 70]`. Một request có `age=75`, request khác có `age=150`.

1. Trường hợp nào vi phạm hard domain?
2. Vì sao không nên clip cả hai về 70 hoặc 120?
3. Nên xử lý từng trường hợp như thế nào?
4. Cần đánh giá gì nếu muốn mở rộng target population tới nhóm tuổi cao hơn?

### Bài 5 — Thiết kế chính sách OOD

Một request có từng feature nằm trong hard domain nhưng tổ hợp của chúng rất hiếm so với train. Bộ phát hiện OOD đánh dấu request này, trong khi mô hình vẫn trả confidence 0,98.

1. Vì sao confidence cao không đủ để bỏ qua OOD alert?
2. Nêu hai cách đánh giá bộ phát hiện OOD.
3. Hệ thống có thể phản hồi thế nào trong lúc chưa đủ bằng chứng?
4. Cần theo dõi những metric nào để biết chính sách abstention có gây gián đoạn quá mức?

### Đáp án tự đối chiếu

**Bài 1:** 9.500 không vi phạm hard domain vì số đơn không âm và không có giới hạn trên cố định. Nó nằm ngoài training support đã quan sát. Không nên tự động reject hoặc clip chỉ vì vượt max train; nên cảnh báo, kiểm tra nguồn, batch volume, khả năng tăng đột biến thật và đánh giá độ tin cậy/OOD. Nếu là ngày cao điểm hợp lệ, cần đưa dữ liệu đại diện vào đánh giá.

**Bài 2:** Nếu schema đã cho phép `partner_api`, đây là allowed-but-unseen; nếu chưa cập nhật schema thì là unknown-to-schema. `handle_unknown="ignore"` chỉ tránh lỗi encoder, thường tạo vector toàn 0 và không chứng minh mô hình đã học hành vi của kênh mới. Tạm thời đánh dấu và chuyển review/fallback hoặc chỉ dự đoán trong pilot có giám sát. Trước khi tự động hóa, cần thu thập dữ liệu có nhãn, đánh giá metric theo kênh, kiểm tra calibration và phê duyệt schema/model version.

**Bài 3:** Null biểu thị không có giá trị; `island_x` là giá trị có nhưng chưa biết. Gộp chúng làm mất khả năng phát hiện lỗi nguồn và thay đổi danh mục. Theo dõi missing rate, unknown category rate và category unseen-in-training rate. Imputation có thể dùng cho trường tùy chọn theo pipeline đã fit. Category mới cần xác minh nguồn, cập nhật schema và đánh giá; nếu chưa đủ bằng chứng thì review/abstain.

**Bài 4:** `age=150` vi phạm hard domain; `age=75` hợp lệ theo domain nhưng ngoài training support. Không clip cả hai về 70 hoặc 120 vì sẽ làm sai giá trị và che giấu khác biệt. Với 150, reject hoặc cách ly; với 75, cảnh báo và dùng policy OOD/abstention đã đánh giá. Nếu mở rộng target population, thu thập dữ liệu đại diện, đánh giá hiệu năng/calibration theo nhóm tuổi và xác nhận quy trình vận hành.

**Bài 5:** Confidence của mô hình có thể không calibration trên OOD; nhiều mô hình vẫn tự tin với tổ hợp chưa từng thấy. Có thể đánh giá detection rate trên OOD test set và false alarm rate trên mẫu in-distribution hợp lệ; thêm AUROC/AUPR cho OOD detector nếu phù hợp với thiết kế. Tạm thời chuyển review hoặc abstain với thông báo chưa đủ điều kiện dự đoán. Theo dõi OOD alert rate, abstention rate, tỷ lệ fallback, latency, tải human review và metric trên các request được gán nhãn sau đó.

## 22. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Input contract | Hợp đồng về cấu trúc, kiểu, đơn vị, miền và chính sách đầu vào |
| Hard domain limit | Giới hạn cứng theo định nghĩa nghiệp vụ hoặc vật lý |
| Training support | Vùng giá trị/tổ hợp đã được dữ liệu train hỗ trợ |
| Soft bound | Ngưỡng cảnh báo cho giá trị hiếm hoặc khác thường |
| Clipping | Đưa giá trị về ngưỡng; chỉ dùng khi có căn cứ và đã đánh giá |
| Unknown category | Category chưa có trong schema hoặc chưa được mô hình hỗ trợ |
| Allowed but unseen | Hợp lệ theo schema nhưng chưa xuất hiện trong train |
| Infrequent category | Nhóm category hiếm được gom có chủ đích và có dữ liệu huấn luyện |
| OOD | Đầu vào khác đáng kể với phân phối được mô hình đánh giá |
| Abstention | Từ chối dự đoán khi không đủ bằng chứng hoặc điều kiện |
| Fallback | Quy trình thay thế đã được xác định khi model không thể phục vụ |
| Feature drift | Phân phối hoặc ngữ nghĩa feature thay đổi theo thời gian |
| Schema versioning | Quản lý thay đổi hợp đồng đầu vào theo phiên bản |
| Train-serving skew | Khác biệt giữa cách tạo feature lúc train và inference |

**Kết luận:** Giới hạn đầu vào phải dựa trên hợp đồng dữ liệu và định nghĩa nghiệp vụ, đồng thời tách biệt giá trị không hợp lệ với giá trị hợp lệ nhưng chưa từng được mô hình quan sát. Không dùng min/max train làm hard limit, không clip hoặc map unknown một cách âm thầm, và không xem `handle_unknown="ignore"` hay confidence cao là bằng chứng dự đoán đáng tin. Hãy kiểm tra schema, kiểu, đơn vị, hard range, missing, category mới, freshness và OOD; sau đó chọn reject, transform, fallback hoặc abstain theo chính sách đã đánh giá. Theo dõi tỷ lệ đầu vào lạ, version hóa contract và chỉ mở rộng phạm vi dự đoán khi có dữ liệu cùng bằng chứng phù hợp.
