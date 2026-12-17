# One-hot encoding, ordinal encoding và xử lý danh mục mới

Trong mô-đun **AI_MACHINE_LEARNING**, dữ liệu thực tế thường chứa các thuộc tính dạng danh mục như khu vực, kênh bán hàng, loại sản phẩm, mức độ hài lòng hoặc trạng thái thiết bị. Nhiều thuật toán học máy cổ điển cần đầu vào số, vì vậy ta phải chuyển các giá trị danh mục thành biểu diễn mà mô hình có thể sử dụng.

Hai kỹ thuật phổ biến là **one-hot encoding** và **ordinal encoding**. Chúng có ý nghĩa khác nhau: one-hot biểu diễn mỗi danh mục bằng một chỉ báo riêng, còn ordinal gán mã số theo một thứ tự. Chọn sai có thể khiến mô hình hiểu nhầm quan hệ giữa các giá trị. Một vấn đề nữa xuất hiện khi mô hình gặp **danh mục chưa từng có trong dữ liệu train**: bộ mã hóa phải có chính sách xử lý để pipeline không lỗi hoặc tạo ra ý nghĩa sai.

Bài thuộc chương **Tiền xử lý dữ liệu**, tập trung vào cách phân loại biến, chọn phương pháp mã hóa, quản lý giá trị thiếu và danh mục mới, đặt encoder trong pipeline và theo dõi thay đổi danh mục sau khi triển khai.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt biến danh mục định danh (nominal), biến thứ bậc (ordinal), biến số và biến nhiều nhãn.
2. Giải thích cách one-hot tạo các cột chỉ báo và cách ordinal chuyển danh mục thành mã số có thứ tự.
3. Nhận diện rủi ro khi mã hóa danh mục định danh bằng số thứ tự tùy tiện.
4. Chọn chính sách xử lý danh mục hiếm, danh mục mới, giá trị thiếu và giá trị không hợp lệ.
5. Fit encoder chỉ trên dữ liệu train và giữ nguyên schema khi transform validation, test và dữ liệu vận hành.
6. Xây dựng pipeline với scikit-learn, kiểm tra đầu ra, đánh giá tác động của encoding và giám sát category drift.

## 2. Xác định đúng loại biến trước khi mã hóa

Không phải mọi cột chứa chữ đều có cùng bản chất. Trước khi chọn encoder, cần xác định ý nghĩa của các giá trị.

| Loại biến | Ví dụ | Có thứ tự tự nhiên? | Biểu diễn thường cân nhắc |
|---|---|---|---|
| **Nominal – định danh** | Màu sắc, thành phố, kênh mua hàng, loại thiết bị | Không | One-hot, grouping, hashing hoặc phương pháp phù hợp cardinality |
| **Ordinal – thứ bậc** | Thấp/vừa/cao, mức hài lòng 1–5, cấp độ rủi ro | Có | Ordinal encoding theo thứ tự đã xác định; đôi khi one-hot |
| **Numeric – số lượng/đo lường** | Tuổi, doanh thu, nhiệt độ | Có ý nghĩa số học | Giữ dạng số, kiểm tra thang đo và phân phối |
| **Multi-label – nhiều nhãn trên một mẫu** | Một sản phẩm có nhiều tag, một bài viết có nhiều chủ đề | Không nhất thiết | Multi-hot hoặc biểu diễn tập hợp |

### 2.1. Danh mục định danh (nominal)

Một biến nominal chỉ cho biết mẫu thuộc nhóm nào. Ví dụ màu sắc có thể là đỏ, xanh hoặc vàng. Không có lý do để nói đỏ nhỏ hơn xanh hoặc vàng lớn hơn đỏ.

Nếu mã hóa đỏ thành 0, xanh thành 1, vàng thành 2, một số mô hình có thể hiểu rằng vàng cách xanh một đơn vị và cách đỏ hai đơn vị. Đó là thông tin **do cách mã hóa tự tạo ra**, không có trong ý nghĩa biến.

### 2.2. Danh mục có thứ bậc (ordinal)

Một biến ordinal có thứ tự được xác định từ nghiệp vụ, chẳng hạn:

\[
\text{thấp}<\text{trung bình}<\text{cao}.
\]

Mã hóa thấp = 0, trung bình = 1, cao = 2 giữ được thứ tự. Tuy nhiên, mã số vẫn không tự chứng minh khoảng cách giữa thấp và trung bình bằng khoảng cách giữa trung bình và cao. Với mô hình tuyến tính, dùng mã số trực tiếp thường giả định hiệu ứng tăng theo một bước số học cố định, trừ khi mô hình được thiết kế linh hoạt hơn.

### 2.3. Danh mục có nhiều giá trị trên cùng một mẫu

Nếu một sản phẩm có đồng thời các tag chống nước, nhẹ, ngoài trời, đây không phải biến nominal đơn trị. Ta cần **multi-hot**: mỗi tag có một cột, nhiều cột có thể cùng bằng 1.

### 2.4. Từ điển dữ liệu cần có

Trước khi mã hóa, lập từ điển cho mỗi cột:

- Tên cột và ý nghĩa nghiệp vụ;
- Loại biến nominal/ordinal/numeric/multi-label;
- Danh sách giá trị hợp lệ hoặc thứ tự hợp lệ;
- Quy tắc chuẩn hóa chữ hoa/thường, khoảng trắng, dấu và từ đồng nghĩa;
- Cách biểu diễn giá trị thiếu;
- Cách xử lý danh mục hiếm và danh mục chưa biết;
- Phiên bản từ điển và thời điểm có hiệu lực.

Từ điển giúp phân biệt lỗi dữ liệu như "HCM ", "hcm" và "Hồ Chí Minh" với các danh mục thực sự khác nhau. Chỉ gộp các giá trị khi quy tắc nghiệp vụ xác nhận chúng đồng nghĩa.

## 3. One-hot encoding cho biến nominal

Với một biến danh mục \(C\) có \(K\) giá trị được bộ mã hóa nhận diện, one-hot tạo \(K\) biến chỉ báo:

\[
\operatorname{onehot}(C=c_j)
=(0,\ldots,0,\underbrace{1}_{j},0,\ldots,0).
\]

Mỗi mẫu thuộc đúng một danh mục thì có đúng một vị trí bằng 1 trong nhóm cột đó.

### 3.1. Ví dụ

Giả sử biến channel có ba giá trị trong train: web, store, partner.

| channel | channel_partner | channel_store | channel_web |
|---|---:|---:|---:|
| web | 0 | 0 | 1 |
| store | 0 | 1 | 0 |
| partner | 1 | 0 | 0 |

Mô hình nhận được các cột số và không phải hiểu rằng partner lớn hơn store hoặc web.

Với \(K\) danh mục, một biến nominal đơn trị thường tạo \(K\) cột nếu giữ đầy đủ các danh mục. Nếu có nhiều biến nominal, số cột sau mã hóa là tổng số danh mục của từng biến (có thể ít hơn khi gộp danh mục hiếm hoặc bỏ một mức tham chiếu).

### 3.2. Giữ tất cả cột hay bỏ một cột?

Nếu dùng mô hình tuyến tính có intercept, tổng các cột one-hot của một biến đơn trị luôn bằng 1. Điều này tạo phụ thuộc tuyến tính hoàn hảo giữa các cột chỉ báo và intercept. Một số mô hình tuyến tính không regularization có thể gặp vấn đề ma trận thiết kế không đủ hạng.

Có hai lựa chọn:

- **Giữ đủ các cột:** dễ diễn giải từng hệ số theo cách mã hóa; mô hình có regularization thường xử lý được sự dư thừa trong nhiều trường hợp.
- **Bỏ một mức tham chiếu** (drop first hoặc một mức được chọn): các hệ số của mức còn lại có thể được hiểu là chênh lệch so với mức tham chiếu trong mô hình tuyến tính tương ứng.

Việc bỏ một cột có một hệ quả quan trọng: mẫu thuộc mức tham chiếu được biểu diễn bằng **toàn số 0**. Nếu một danh mục mới cũng được xử lý bằng cách bỏ qua toàn bộ cột one-hot, nó cũng thành vector toàn số 0 và có thể bị hiểu nhầm là mức tham chiếu. Vì vậy, khi cần xử lý danh mục mới, phải cân nhắc drop cùng handle_unknown, không chỉ bật một tùy chọn riêng lẻ.

### 3.3. Ma trận thưa (sparse matrix)

Với cột có hàng trăm hoặc hàng nghìn danh mục, mỗi mẫu chỉ có rất ít giá trị 1. Ma trận one-hot thường **rất thưa**. Lưu ở dạng sparse giúp tiết kiệm bộ nhớ và thời gian tính toán.

Không nên chuyển ma trận one-hot cardinality cao sang dense một cách không cần thiết. Ví dụ, 100.000 mẫu với 20.000 cột sẽ cần tới 2 tỷ ô nếu lưu dense; phần lớn ô có giá trị 0.

## 4. Ordinal encoding cho biến có thứ bậc

Ordinal encoding ánh xạ danh mục sang số nguyên hoặc mã số theo một thứ tự được khai báo.

Ví dụ:

| satisfaction | Mã |
|---|---:|
| rất thấp | 0 |
| thấp | 1 |
| trung bình | 2 |
| cao | 3 |
| rất cao | 4 |

Với một quan sát cao, encoder trả về 3.

**Thứ tự phải đến từ định nghĩa nghiệp vụ hoặc thiết kế đo lường**, không nên sắp xếp theo bảng chữ cái hay theo thứ tự xuất hiện trong file. Nếu dữ liệu ghi cao, thấp, trung bình, việc gán mã theo thứ tự xuất hiện sẽ tạo kết quả không ổn định giữa các lần thu thập.

### 4.1. Mã số có thể áp đặt giả định gì?

- Với mô hình tuyến tính, mã 0–4 thường được xem như biến số có khoảng cách bằng nhau giữa các bậc.
- Với cây quyết định, phép chia như satisfaction <= 2 tận dụng thứ tự nhưng không nhất thiết giả định hiệu ứng tuyến tính.
- Với mô hình khoảng cách, mã số làm cho các bậc có khoảng cách số học; điều này cần được cân nhắc vì khoảng cách nghiệp vụ có thể không đều.

Nếu chỉ biết thứ tự mà không biết khoảng cách, hãy thử so sánh ordinal encoding với one-hot hoặc các cách mã hóa ordinal linh hoạt hơn trên validation.

### 4.2. Khi nào không nên dùng ordinal encoding?

Không dùng ordinal encoding cho biến nominal chỉ vì nó tiện. Ví dụ mã hóa thành phố Hà Nội/Đà Nẵng/TP.HCM thành 0/1/2 sẽ đưa thứ tự giả vào mô hình.

Cũng cần cẩn thận khi một biến có thứ tự nhưng ý nghĩa của thứ tự không nhất quán theo ngữ cảnh. Ví dụ P1, P2, P3 có thể là mã loại sản phẩm chứ không phải mức độ ưu tiên. Cần hiểu từ điển dữ liệu trước khi suy ra thứ bậc từ chuỗi ký tự.

## 5. Danh mục mới (unseen/unknown category)

Encoder thường xây dựng danh sách danh mục khi **fit trên train**. Khi transform validation, test hoặc dữ liệu vận hành, có thể gặp giá trị chưa từng xuất hiện trong danh sách đó.

Ví dụ, train chỉ có web, store, partner, nhưng dữ liệu mới xuất hiện mobile_app. Đây là **unknown category** đối với encoder hiện tại.

Danh mục mới có thể xuất hiện do:

- Một kênh bán hàng mới được mở;
- Một loại thiết bị mới được đưa vào sử dụng;
- Hệ thống nguồn thay đổi cách ghi tên;
- Dữ liệu train quá ít nên một danh mục hợp lệ chưa được quan sát;
- Sai chính tả hoặc giá trị không hợp lệ.

Không nên mặc định mọi unknown đều là lỗi. Một danh mục mới có thể hợp lệ về nghiệp vụ; cũng có thể là lỗi chất lượng dữ liệu cần cảnh báo.

### 5.1. Các chính sách xử lý unknown

| Chính sách | Cách hoạt động | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|---|
| **Error / reject** | Báo lỗi khi gặp danh mục ngoài schema | Phát hiện thay đổi hoặc lỗi nguồn sớm | Pipeline không xử lý tiếp nếu không có quy trình dự phòng |
| **Ignore** | Bỏ qua danh mục mới trong one-hot; hàng mã hóa thường toàn 0 | Pipeline không dừng | Unknown có thể bị nhập nhằng với mức tham chiếu nếu dùng drop |
| **Infrequent bucket** | Gộp danh mục hiếm; unknown được đưa vào nhóm hiếm nếu nhóm đó tồn tại | Hạn chế số cột, có đại diện cho giá trị hiếm | Nếu train không tạo được nhóm hiếm, unknown vẫn có thể thành toàn 0 |
| **Reserved unknown token** | Chuẩn hóa giá trị chưa biết thành token như __UNKNOWN__ | Có thể theo dõi rõ unknown trong pipeline | Nếu train không có mẫu được gán token này, mô hình không học được tác động riêng của nó |
| **Fallback theo nghiệp vụ** | Ánh xạ sang nhóm mặc định đã định nghĩa | Có thể duy trì xử lý khi nhóm mặc định có ý nghĩa | Dễ che khuất thay đổi nếu ánh xạ không được giám sát |

Chính sách cần chọn trước khi triển khai và ghi vào từ điển dữ liệu.

### 5.2. handle_unknown="ignore" của OneHotEncoder

Với encoder đã học các danh mục web, store, partner, nếu giá trị mới là mobile_app và dùng handle_unknown="ignore", encoder không tạo thêm cột. Vector của mẫu đó có tất cả các cột thuộc biến channel bằng 0.

Điều này giúp pipeline chạy được, nhưng **toàn số 0 không có nghĩa là unknown đã được mô hình hiểu đúng**. Nếu mô hình đã học hệ số cho ba danh mục cũ, nó không có hệ số riêng cho mobile_app; dự đoán sẽ phụ thuộc phần intercept, numeric features và các biến khác.

Nếu kết hợp drop first, mức tham chiếu cũng là toàn số 0. Khi đó unknown có thể bị hiểu như mức tham chiếu. Nếu dùng ignore, cần cân nhắc giữ đủ cột hoặc thêm tín hiệu unknown rõ ràng.

### 5.3. handle_unknown="infrequent_if_exist"

Trong scikit-learn, OneHotEncoder hỗ trợ gom các danh mục có tần suất thấp bằng min_frequency hoặc giới hạn số cột bằng max_categories. Với handle_unknown="infrequent_if_exist", danh mục mới được đưa vào cột infrequent nếu encoder đã tạo cột đó từ dữ liệu train.

Nếu không có nhóm infrequent trong train, hành vi fallback tương tự ignore: unknown được mã hóa thành toàn số 0. Vì thế, tùy chọn này không tự bảo đảm rằng mọi danh mục mới đều có một biểu diễn được học riêng.

### 5.4. Reserved token và từ điển có sẵn

Nếu doanh nghiệp đã có danh sách danh mục hợp lệ được quản lý độc lập với tập dữ liệu (ví dụ taxonomy sản phẩm được phê duyệt trước), có thể khai báo schema đó trước khi fit. Một token dành riêng cho unknown hoặc missing có thể được thêm vào từ điển.

Tuy nhiên, nếu token __UNKNOWN__ không xuất hiện trong train, cột one-hot tương ứng không có ví dụ để mô hình ước lượng hệ số. Để mô hình học phản ứng với nhóm unknown, cần có dữ liệu huấn luyện đại diện cho các trường hợp được gộp vào nhóm này, hoặc chọn chính sách fallback dựa trên kiến thức nghiệp vụ và đánh giá rõ giới hạn.

Không lấy danh sách danh mục xuất hiện trong test để mở rộng encoder sau khi đã fit rồi coi đó là quy trình độc lập. Nếu taxonomy có sẵn từ nguồn nghiệp vụ trước khi xây dựng mô hình, có thể dùng nó như schema đã biết; cần ghi nguồn và thời điểm phiên bản.

## 6. Danh mục hiếm và cardinality cao

**Rare category** là danh mục có ít quan sát trong train. **High cardinality** là biến có rất nhiều giá trị khác nhau.

Ví dụ, cột city có 30 thành phố có thể phù hợp one-hot. Cột postal_code có hàng chục nghìn mã, hoặc customer_id có một giá trị gần như riêng cho mỗi mẫu, có thể tạo ma trận rất lớn và khiến mô hình học thuộc các định danh.

### 6.1. Gom nhóm hiếm

Có thể gom các danh mục có tần suất thấp vào nhóm __INFREQUENT__:

- Giảm số cột;
- Giảm độ thưa của một số danh mục ít gặp;
- Cho phép một số giá trị mới được xử lý cùng nhóm hiếm nếu chính sách encoder hỗ trợ;
- Giảm nguy cơ mô hình học hệ số quá đặc thù từ vài mẫu.

Ngưỡng gom nhóm phải được xác định trong quy trình train hoặc lựa chọn trên validation. Nếu một danh mục hiếm có ý nghĩa rủi ro cao (ví dụ loại sự cố nghiêm trọng), không nên gộp chỉ dựa vào tần suất mà không xét mục tiêu nghiệp vụ.

### 6.2. Cardinality cao không phải lúc nào cũng nên one-hot

Với định danh khách hàng, mã đơn hàng hoặc ID phiên, one-hot có thể làm mô hình ghi nhớ thay vì học quy luật có khả năng khái quát hóa. Trước khi mã hóa, hỏi:

- Giá trị có ý nghĩa dự báo thực sự hay chỉ là khóa định danh?
- Giá trị có lặp lại trong tương lai không?
- Mục tiêu là dự đoán cho thực thể đã biết hay thực thể mới?
- Có thể thay bằng thống kê lịch sử được tính đúng thời điểm không?
- Có thể gom theo nhóm nghiệp vụ ổn định không?

Các lựa chọn khác gồm frequency encoding, hashing, target encoding có cross-fitting hoặc embedding trong mô hình phù hợp. Những phương pháp này có rủi ro riêng; đặc biệt target encoding phải được tính out-of-fold trên train để tránh nhãn của chính mẫu ảnh hưởng lên đặc trưng của nó.

## 7. Giá trị thiếu khác với danh mục mới

Hai trường hợp cần phân biệt:

- **Missing:** không có giá trị được ghi nhận, ví dụ trường channel rỗng.
- **Unknown:** có một giá trị nhưng encoder chưa từng thấy, ví dụ mobile_app.
- **Invalid:** giá trị vi phạm schema, ví dụ channel = -999 trong cột chỉ nhận tên kênh.

Một quy trình có thể:

1. Chuẩn hóa khoảng trắng, chữ hoa/thường và alias hợp lệ;
2. Phát hiện missing theo quy tắc rõ ràng;
3. Kiểm tra giá trị ngoài schema;
4. Giữ missing thành một nhóm riêng, điền giá trị phổ biến hoặc loại mẫu theo chính sách;
5. Ánh xạ unknown theo chính sách đã chọn;
6. Ghi log số lượng từng loại.

Nếu điền missing bằng mode, ta đã làm mất tín hiệu rằng giá trị ban đầu bị thiếu. Có thể bổ sung cờ is_missing để mô hình biết thông tin đó. Nếu missing mang ý nghĩa nghiệp vụ, ví dụ khách hàng không cung cấp thu nhập, không nên tự động coi nó giống một danh mục phổ biến.

Nếu dùng token đặc biệt, cần bảo đảm token không xung đột với giá trị hợp lệ. Nên dành riêng namespace, chẳng hạn __MISSING__, __UNKNOWN__, __INFREQUENT__, và kiểm tra chúng trong bước chuẩn hóa.

## 8. Thứ tự tiền xử lý và chống rò rỉ dữ liệu

Encoder phải được **fit trên train**. Khi đã fit, danh sách danh mục, thứ tự cột và quy tắc xử lý unknown được cố định; validation, test và dữ liệu vận hành chỉ được transform bằng encoder đã học.

Quy trình đúng:

1. Chia train/validation/test theo đơn vị, nhóm và thời gian phù hợp.
2. Fit encoder trên train.
3. Transform train, validation và test bằng cùng encoder.
4. Chọn mô hình, chính sách unknown và siêu tham số bằng validation.
5. Khóa pipeline rồi đánh giá test.

Nếu fit encoder trên toàn bộ dữ liệu trước khi chia, ta đã dùng thông tin về các danh mục xuất hiện trong validation/test để thiết kế schema đầu vào. Dù không dùng nhãn, đây vẫn là một bước tiền xử lý đã nhìn thấy dữ liệu đánh giá; trong quy trình đánh giá độc lập, cần tránh.

**Ngoại lệ có kiểm soát:** danh sách giá trị hợp lệ từ một taxonomy hoặc hợp đồng dữ liệu đã được xác định trước khi thu thập dữ liệu có thể được khai báo như schema bên ngoài. Phải phân biệt schema nghiệp vụ đã biết trước với danh mục chỉ được phát hiện bằng cách quét validation/test.

### 8.1. Cross-validation

Nếu chọn encoder hoặc ngưỡng min_frequency qua cross-validation, mỗi fold phải fit encoder riêng trên phần train của fold. Không fit một encoder trên toàn bộ tập train rồi dùng ma trận đã mã hóa để cross-validate; các fold validation nội bộ đã ảnh hưởng tới danh sách danh mục và nhóm hiếm.

Đặt encoder bên trong Pipeline và ColumnTransformer giúp mỗi lần fit mô hình sẽ fit lại encoder trên đúng phần dữ liệu được phép.

## 9. Ví dụ one-hot và ordinal bằng scikit-learn

Ví dụ sau giả định có ba cột:

- channel: nominal, gồm kênh bán hàng;
- satisfaction: ordinal với thứ tự thấp, trung bình, cao;
- age: numeric.

Ta dùng OneHotEncoder cho channel, OrdinalEncoder cho satisfaction, và giữ age trong pipeline số.

```python
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

nominal_columns = ["channel"]
ordinal_columns = ["satisfaction"]
numeric_columns = ["age"]

nominal_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(
        handle_unknown="infrequent_if_exist",
        min_frequency=5,
        sparse_output=True,
    )),
])

ordinal_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OrdinalEncoder(
        categories=[["low", "medium", "high"]],
        handle_unknown="use_encoded_value",
        unknown_value=-1,
    )),
])

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler()),
])

preprocessor = ColumnTransformer([
    ("nominal", nominal_pipeline, nominal_columns),
    ("ordinal", ordinal_pipeline, ordinal_columns),
    ("numeric", numeric_pipeline, numeric_columns),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# df_train va df_valid da duoc chia truoc theo quy tac du an.
X_train = df_train[nominal_columns + ordinal_columns + numeric_columns]
y_train = df_train["label"]
X_valid = df_valid[nominal_columns + ordinal_columns + numeric_columns]

model.fit(X_train, y_train)
valid_probability = model.predict_proba(X_valid)[:, 1]

# Xem ten cot sau khi encoder da fit.
feature_names = model.named_steps["preprocess"].get_feature_names_out()
print(feature_names)
```

Một số điểm cần lưu ý:

- min_frequency=5 là ngưỡng minh họa; cần chọn theo kích thước train và ý nghĩa danh mục.
- handle_unknown="infrequent_if_exist" gom unknown vào nhóm infrequent nếu nhóm đó đã được tạo; nếu không, hành vi fallback là bỏ qua như ignore.
- unknown_value=-1 giúp OrdinalEncoder không lỗi khi gặp mức mới, nhưng mô hình vẫn có thể hiểu -1 là nhỏ hơn low. Không dùng mã này mà không xem xét ý nghĩa và loại mô hình.
- Ví dụ dùng SimpleImputer(strategy="most_frequent"), nên missing được thay bằng giá trị phổ biến. Nếu missing cần được giữ như tín hiệu riêng, hãy thiết kế cờ missing hoặc token riêng và kiểm tra token có mặt trong schema train.
- sparse_output được dùng trong các phiên bản scikit-learn mới; một số phiên bản cũ dùng tham số sparse.
- Nếu dữ liệu có nhãn nhiều lớp, xác suất đầu ra và cách đánh giá cần điều chỉnh tương ứng.

### 9.1. Kiểm tra danh mục encoder đã học

Sau khi fit, có thể xem các danh mục và nhóm hiếm:

```python
fitted_preprocessor = model.named_steps["preprocess"]
fitted_nominal = fitted_preprocessor.named_transformers_["nominal"]
fitted_encoder = fitted_nominal.named_steps["encoder"]

print(fitted_encoder.categories_)
print(fitted_encoder.infrequent_categories_)
```

Khi kiểm tra dữ liệu mới, nên so sánh các giá trị với categories_ đã học và ghi nhận tỷ lệ unknown trước khi hoặc đồng thời transform. Không cập nhật encoder đang chạy một cách âm thầm vì việc thêm danh mục có thể thay đổi số cột và ý nghĩa của các hệ số.

## 10. Ví dụ xử lý danh mục mới và kiểm thử schema

Giả sử encoder đã fit với channel có web, store, partner. Một batch mới có mobile_app.

Với handle_unknown="ignore":

- Pipeline tiếp tục chạy;
- Không có cột channel_mobile_app được tự tạo;
- Các cột đã học giữ nguyên thứ tự;
- Mẫu unknown có vector one-hot toàn 0 ở nhóm channel.

Có thể kiểm tra điều này bằng một ví dụ nhỏ:

```python
from sklearn.preprocessing import OneHotEncoder

train_channel = [["web"], ["store"], ["partner"], ["web"]]
new_channel = [["mobile_app"], ["store"]]

encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
encoder.fit(train_channel)

encoded = encoder.transform(new_channel)
print(encoder.categories_)
print(encoded)
```

Dòng mobile_app sẽ có các giá trị 0 trong tất cả cột đã học; dòng store có 1 ở cột tương ứng. Không có cột mới tự sinh khi transform.

### 10.1. Kiểm thử schema nên có

Trước khi đưa pipeline vào vận hành, tạo các trường hợp kiểm thử riêng:

| Trường hợp | Đầu vào | Kỳ vọng cần xác nhận |
|---|---|---|
| Danh mục đã biết | web | Mã hóa đúng cột đã học |
| Danh mục mới | mobile_app | Áp dụng đúng chính sách unknown, không đổi schema |
| Danh mục hiếm | Một giá trị được gom vào infrequent | Được mã hóa theo nhóm hiếm nếu nhóm đã tồn tại |
| Giá trị thiếu | None/NaN | Theo chính sách missing đã định |
| Sai chính tả | weeb | Chuẩn hóa nếu alias hợp lệ, nếu không thì cảnh báo/unknown |
| Khác chữ hoa/thường | WEB | Xử lý theo quy tắc chuẩn hóa đã chốt |
| Chuỗi rỗng/khoảng trắng | "", "   " | Được phân loại thành missing hay invalid theo hợp đồng dữ liệu |
| Tên có ký tự đặc biệt | Giá trị Unicode | Không lỗi mã hóa, không tự gộp hai danh mục khác nghĩa |

Kiểm thử phải kiểm tra cả **giá trị mã hóa** lẫn **schema đầu ra**: số cột, tên cột, thứ tự cột và kiểu dữ liệu. Một pipeline chạy không lỗi nhưng đổi thứ tự cột hoặc thay ý nghĩa cột vẫn có thể tạo dự đoán sai.

## 11. Giám sát danh mục mới sau triển khai

Khi dữ liệu vận hành thay đổi, unknown rate có thể tăng dần. Một mô hình được huấn luyện với kênh web, store, partner có thể gặp nhiều mẫu mobile_app sau khi doanh nghiệp mở ứng dụng mới.

Nên theo dõi theo từng cột:

- Tỷ lệ giá trị không thuộc vocabulary đã học;
- Tần suất từng danh mục và tỷ lệ danh mục hiếm;
- Tỷ lệ missing và invalid;
- Tần suất token fallback hoặc all-zero one-hot;
- Phân phối nhãn và metric sau khi nhãn thật được xác nhận;
- Chênh lệch unknown rate theo thời gian, khu vực, nguồn hoặc nhóm người dùng.

Một số cảnh báo nên gắn với hành động cụ thể:

1. **Unknown rate tăng đột biến:** kiểm tra thay đổi schema hoặc nguồn dữ liệu.
2. **Unknown tập trung ở một nguồn:** xác minh mapping và phiên bản hệ thống nguồn.
3. **Danh mục mới là thay đổi nghiệp vụ hợp lệ:** cập nhật taxonomy, thu thập đủ ví dụ và đánh giá lại trước khi retrain.
4. **Danh mục mới là lỗi dữ liệu:** sửa upstream hoặc cách chuẩn hóa, không âm thầm đưa vào nhóm mặc định.
5. **Unknown liên quan lớp rủi ro cao:** đánh giá riêng nhóm đó và xem xét quy trình dự phòng.

Không tự động fit lại encoder trên từng batch mới. Khi vocabulary thay đổi, các cột one-hot và hệ số mô hình có thể mất tương thích. Quy trình cập nhật nên tạo phiên bản pipeline mới, huấn luyện/đánh giá lại, rồi triển khai encoder và mô hình như một cặp đồng bộ.

## 12. Chọn encoding theo loại mô hình và mục tiêu

| Mô hình/tình huống | Encoding thường cân nhắc | Lý do và lưu ý |
|---|---|---|
| Logistic regression với nominal | One-hot + regularization | Tránh thứ tự giả; số cột tăng theo cardinality |
| Linear regression với ordinal | Ordinal nếu chấp nhận giả định khoảng cách; one-hot nếu không | Mã số có thể áp đặt hiệu ứng tuyến tính |
| Decision tree với ordinal | Ordinal theo thứ tự nghiệp vụ | Có thể chia theo ngưỡng thứ bậc |
| Decision tree với nominal | One-hot hoặc mô hình có hỗ trợ categorical trực tiếp | Tránh ánh xạ số tùy tiện thành thứ tự |
| Mô hình khoảng cách (k-NN, clustering) | One-hot hoặc metric chuyên biệt cho categorical | Khoảng cách Hamming/Euclidean sau mã hóa cần được diễn giải |
| High-cardinality category | Grouping, hashing, frequency/target encoding có kiểm soát | One-hot có thể quá lớn; target encoding phải chống leakage |
| Multi-label | Multi-hot | Một mẫu có thể bật nhiều cột cùng lúc |

Không có encoding nào tốt nhất cho mọi mô hình. Hãy xem encoding là một phần của **pipeline cần được lựa chọn trên validation**. Khi so sánh, giữ nguyên cách chia dữ liệu và metric để đảm bảo so sánh công bằng.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Ordinal encode danh mục nominal bằng thứ tự tùy ý | Tạo khoảng cách và thứ tự giả | One-hot hoặc cách biểu diễn categorical phù hợp |
| Sắp xếp category theo thứ tự xuất hiện | Mã thay đổi theo batch/dataset | Khai báo thứ tự hoặc vocabulary rõ ràng |
| Fit encoder trên toàn bộ dữ liệu | Rò rỉ schema từ validation/test | Fit trên train/fold |
| Unknown dùng toàn số 0 nhưng không theo dõi | Mô hình tiếp tục chạy nhưng mất tín hiệu danh mục mới | Đo unknown rate, có fallback và cảnh báo |
| drop first cùng unknown ignore | Unknown có thể trùng biểu diễn mức tham chiếu | Giữ đủ cột hoặc thêm unknown indicator rõ ràng |
| Gộp mọi danh mục hiếm | Có thể xóa tín hiệu của nhóm quan trọng | Xem tần suất cùng rủi ro nghiệp vụ |
| One-hot ID gần như duy nhất | Số chiều lớn và mô hình ghi nhớ | Loại ID hoặc tạo đặc trưng lịch sử hợp lệ |
| Thay encoder nhưng không thay mô hình | Schema đầu vào và hệ số không khớp | Version encoder + model cùng nhau |
| Dùng LabelEncoder cho feature nominal | Tạo mã thứ tự giả; công cụ thường dành cho target | Dùng OneHotEncoder/OrdinalEncoder theo đúng loại biến |

## 14. Bài tập tự luyện

### Bài 1 – Chọn encoder

Một bảng khách hàng có các cột:

- city: Hà Nội, Đà Nẵng, TP.HCM;
- membership: đồng, bạc, vàng, bạch kim;
- payment_method: tiền mặt, thẻ, chuyển khoản;
- product_tags: nhiều tag trên cùng sản phẩm.

1. Phân loại từng cột là nominal, ordinal hay multi-label.
2. Chọn encoding cho mỗi cột và giải thích.
3. Với membership, nêu giả định nào xuất hiện nếu mã hóa thành 0, 1, 2, 3.
4. Nếu khoảng cách giữa các hạng không đồng đều, bạn sẽ đánh giá lựa chọn nào trên validation?

### Bài 2 – Xử lý danh mục mới

Train có channel = web, store, partner. Dữ liệu vận hành xuất hiện mobile_app, agent và giá trị rỗng.

1. Nếu dùng OneHotEncoder(handle_unknown="ignore"), hai danh mục mới được mã hóa thế nào?
2. Nếu drop first và mức tham chiếu là partner, tại sao cần cẩn thận với vector toàn 0?
3. Nêu khác biệt giữa ignore và infrequent_if_exist.
4. Đề xuất chính sách riêng cho missing, unknown hợp lệ và giá trị invalid.

### Bài 3 – Tần suất và nhóm hiếm

Train có 10.000 mẫu: web 6.000, store 3.000, partner 900, kiosk 90, other 10.

1. Nếu min_frequency=100, nhóm nào có thể bị gộp?
2. Tác động của việc gộp other vào nhóm infrequent là gì?
3. Nếu kiosk là kênh mới có tỷ lệ lỗi rất cao, vì sao không nên quyết định gộp chỉ theo tần suất?
4. Bạn sẽ kiểm tra metric và số lượng mẫu theo nhóm thế nào?

### Bài 4 – Pipeline và leakage

Một nhóm fit OneHotEncoder trên toàn bộ dataset trước khi chia train/test. Test chứa danh mục new_region chưa từng xuất hiện trong train.

1. Vì sao cách làm này không còn phản ánh đúng quy trình encoder được học từ train?
2. Viết thứ tự xử lý đúng khi dùng cross-validation.
3. Encoder phải được fit lại ở đâu trong từng fold?
4. Nếu taxonomy vùng địa lý là schema bên ngoài đã được ban hành trước khi thu thập dữ liệu, khác biệt nằm ở đâu?

### Bài 5 – Thiết kế vận hành

Một ứng dụng có cột device_type. Sau khi triển khai, tỷ lệ unknown tăng từ 0% lên 18% trong hai tuần.

1. Nêu ba nguyên nhân có thể.
2. Đề xuất các log/metric cần theo dõi để phân biệt lỗi nguồn với thiết bị mới hợp lệ.
3. Vì sao không nên fit lại encoder ngay trên batch mới?
4. Xây dựng quy trình cập nhật vocabulary và mô hình có thể tái lập.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** city và payment_method là nominal, dùng one-hot; membership là ordinal nếu thứ tự hạng được nghiệp vụ xác nhận, có thể dùng ordinal encoding hoặc one-hot nếu không muốn áp đặt khoảng cách; product_tags là multi-label, dùng multi-hot. Mã 0–3 giữ thứ tự nhưng mô hình tuyến tính có thể giả định mỗi bước tăng cùng tác động. Nếu khoảng cách không đều hoặc quan hệ không tuyến tính, so sánh one-hot và ordinal/flexible encoding trên validation.

**Bài 2.** Với ignore, unknown thường thành vector toàn 0 trên các cột đã học. Khi bỏ mức tham chiếu, mức tham chiếu cũng là toàn 0 nên unknown có thể bị đồng nhất biểu diễn. infrequent_if_exist đưa unknown vào nhóm infrequent nếu nhóm đó đã hình thành từ train; nếu không, fallback tương tự ignore. Missing nên được nhận diện riêng; unknown hợp lệ có thể theo fallback/nhóm unknown; invalid nên cảnh báo hoặc reject theo hợp đồng dữ liệu.

**Bài 3.** Với ngưỡng 100 mẫu, kiosk và other nằm dưới ngưỡng, có thể gộp vào infrequent. Điều này giảm số cột nhưng có thể làm mất tín hiệu riêng. Nếu kiosk liên quan rủi ro cao, cần xem chi phí sai sót và số lượng lỗi, không chỉ số mẫu. Báo cáo confusion matrix, precision/recall, prevalence, số mẫu và khoảng bất định theo nhóm; nhóm ít mẫu cần diễn giải thận trọng.

**Bài 4.** Fit trên toàn dataset làm encoder biết new_region từ test, trong khi quy trình thực tế tại thời điểm train chưa biết danh mục đó. Trong CV, mỗi fold phải fit encoder trên phần train của fold và transform fold validation. Taxonomy được ban hành độc lập trước khi thu thập là schema ngoại sinh có thể khai báo trước; cần lưu nguồn và phiên bản, không nhầm với việc quét danh mục từ test.

**Bài 5.** Nguyên nhân có thể là thiết bị mới, nguồn gửi đổi cách viết/mã, hoặc lỗi mapping/chuẩn hóa. Theo dõi unknown theo nguồn, phiên bản app, thời gian, tần suất từng giá trị, missing/invalid và nhãn sau xác nhận. Fit lại encoder ngay sẽ đổi schema và có thể không tương thích với hệ số mô hình. Quy trình đúng: xác minh danh mục, cập nhật taxonomy, thu thập đại diện, tạo phiên bản dữ liệu mới, fit encoder và mô hình đồng bộ, đánh giá trên validation/test thích hợp rồi triển khai phiên bản mới.

</details>

## 15. Mẫu đặc tả encoding cho dự án

| Thành phần | Nội dung cần ghi |
|---|---|
| Tên cột | Tên kỹ thuật và định nghĩa nghiệp vụ |
| Loại biến | Nominal / ordinal / numeric / multi-label |
| Vocabulary | Danh sách danh mục hoặc nguồn taxonomy |
| Thứ tự | Thứ tự ordinal và người/nguồn xác nhận |
| Chuẩn hóa | Trim, case folding, alias và Unicode |
| Missing | Cách nhận diện và xử lý |
| Rare categories | Ngưỡng tần suất hoặc quy tắc nhóm |
| Unknown | Error, ignore, infrequent bucket, reserved token hay fallback |
| Encoder | Loại encoder, tham số, phiên bản thư viện |
| Fit scope | Train/fold nào được phép học vocabulary và thống kê |
| Output schema | Tên cột, thứ tự, kiểu dữ liệu, sparse/dense |
| Monitoring | Unknown rate, missing rate, rare rate, drift và hành động cảnh báo |

**Nguyên tắc cốt lõi:** One-hot phù hợp với danh mục không có thứ tự; ordinal encoding chỉ nên dùng khi thứ tự có căn cứ và tác động của mã số được xem xét theo loại mô hình. Danh mục mới phải có chính sách rõ ràng, được kiểm thử và giám sát. Hãy fit encoder trong pipeline trên train/fold, giữ schema nhất quán khi transform, và cập nhật encoder cùng mô hình như một phiên bản thống nhất khi dữ liệu nghiệp vụ thay đổi.
