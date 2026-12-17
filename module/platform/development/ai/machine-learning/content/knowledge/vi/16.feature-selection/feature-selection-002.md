# Lọc đặc trưng gần như hằng và đặc trưng trùng lặp

## Mục tiêu học tập

Một bộ dữ liệu có thể chứa hàng trăm cột nhưng không phải cột nào cũng cung cấp thông tin hữu ích. Có cột chỉ chứa một giá trị duy nhất; có cột gần như luôn bằng một giá trị; có hai cột sao chép cùng thông tin hoặc là những phép biến đổi gần như trùng nhau. Giữ các đặc trưng này có thể làm tăng chi phí lưu trữ và huấn luyện, gây khó diễn giải, hoặc làm một số mô hình nhạy với đa cộng tuyến. **Lọc đặc trưng gần như hằng và đặc trưng trùng lặp** là nhóm phương pháp chọn đặc trưng dựa trên đặc tính của chính dữ liệu đầu vào.

Sau bài học, bạn có thể:

1. Phân biệt đặc trưng **hằng**, **gần như hằng**, **trùng lặp chính xác** và **tương quan cao**.
2. Đo mức biến thiên của biến số bằng phương sai, độ lệch chuẩn, miền giá trị và đo mức tập trung của biến phân loại bằng tỷ lệ giá trị phổ biến nhất.
3. Phát hiện cột trùng lặp và cặp đặc trưng có quan hệ gần tuyến tính; giải thích vì sao tương quan cao không tự động đồng nghĩa với thông tin hoàn toàn dư thừa.
4. Dùng bộ lọc như **VarianceThreshold**, thống kê tần suất và ma trận tương quan một cách có kiểm soát.
5. Đặt bước chọn đặc trưng bên trong quy trình train/validation/cross-validation để tránh **data leakage**.
6. Đánh giá tác động của việc lọc lên hiệu năng, độ ổn định, chi phí tính toán và khả năng khái quát hóa của mô hình.

Bài thuộc chương **Chọn đặc trưng** trong module **AI_MACHINE_LEARNING**. Chọn đặc trưng giúp đơn giản hóa biểu diễn dữ liệu trước khi huấn luyện và so sánh mô hình học máy cổ điển. Việc loại bỏ cột cần dựa trên thống kê, ý nghĩa nghiệp vụ và kết quả đánh giá ngoài mẫu; số lượng cột giảm không tự động đồng nghĩa với mô hình tốt hơn.

## 1. Vì sao cần lọc đặc trưng?

Giả sử một hệ thống dự đoán khả năng khách hàng gia hạn dịch vụ có các cột:

| Đặc trưng | Ví dụ giá trị | Nhận xét ban đầu |
| --- | --- | --- |
| customer_id | 10001, 10002, 10003, ... | Mã định danh, nhiều giá trị khác nhau nhưng có thể không mang tín hiệu khái quát |
| country | VN ở 99,8% dòng | Gần như hằng trong tập hiện tại |
| is_active | 1 ở mọi dòng | Hằng trong tập huấn luyện |
| monthly_fee | 100, 200, 300, ... | Biến số có độ biến thiên |
| annual_fee | 1200, 2400, 3600, ... | Có thể là phép biến đổi xác định từ monthly_fee |
| monthly_fee_copy | giống hệt monthly_fee | Cột trùng lặp chính xác |

Các trường hợp trên không giống nhau:

- is_active không phân biệt được các dòng trong dữ liệu train vì mọi giá trị đều bằng 1.
- country gần như không thay đổi; chỉ có một số rất ít dòng mang giá trị khác.
- monthly_fee_copy không bổ sung thông tin mới nếu nó giống hệt monthly_fee.
- annual_fee không trùng giá trị với monthly_fee, nhưng có thể chứa cùng thông tin theo một phép nhân 12.
- customer_id có nhiều giá trị, không phải cột gần như hằng. Tuy nhiên, nó có thể gây học thuộc định danh hoặc tạo rò rỉ nếu mã có cấu trúc liên quan tới nhãn.

Một bộ lọc đơn giản có thể phát hiện các cột đầu và cột trùng lặp, nhưng không thể tự quyết định toàn bộ giá trị nghiệp vụ của chúng. Ví dụ, một quốc gia chỉ chiếm 0,2% dữ liệu có thể là thị trường mới cần đánh giá riêng; xóa cột ngay có thể che khuất khác biệt quan trọng.

### Các mục tiêu thường gặp

- **Giảm số chiều:** bớt các cột không biến thiên hoặc lặp lại.
- **Giảm chi phí:** ít dữ liệu hơn khi lưu, truyền, tiền xử lý và huấn luyện.
- **Tăng khả năng diễn giải:** tránh đưa cùng một tín hiệu vào báo cáo nhiều lần.
- **Giảm một số vấn đề số học:** các biến tuyến tính phụ thuộc chính xác có thể làm ma trận thiết kế suy biến hoặc gây khó cho mô hình tuyến tính.
- **Tăng tính ổn định:** loại bỏ một số đặc trưng vô ích hoặc phụ thuộc vào lỗi thu thập dữ liệu.

Lọc đặc trưng là một bước **filter**: quyết định dựa trên thống kê của đặc trưng hoặc quan hệ giữa các đặc trưng, thường không cần huấn luyện mô hình dự đoán cuối. Nó khác với **wrapper** (thử các tập đặc trưng bằng hiệu năng mô hình) và **embedded selection** (mô hình tự thực hiện chọn/làm thưa đặc trưng như L1).

## 2. Đặc trưng hằng (constant feature)

Một đặc trưng hằng có cùng một giá trị trên tất cả các dòng đang xét:

\[
X_j^{(1)}=X_j^{(2)}=\cdots=X_j^{(n)}=c.
\]

Ví dụ:

| Bản ghi | is_active | region_code |
| --- | ---: | ---: |
| 1 | 1 | 7 |
| 2 | 1 | 7 |
| 3 | 1 | 7 |
| 4 | 1 | 7 |

Trong tập này, cả hai cột đều hằng. Không có cách nào dùng riêng is_active hoặc region_code để phân biệt các bản ghi vì chúng không thay đổi.

### 2.1. Phương sai bằng 0

Với một biến số, phương sai tổng thể trên tập đang xét có thể viết:

\[
\operatorname{Var}(X)=\frac1n\sum_{i=1}^{n}(x_i-\bar x)^2.
\]

Nếu mọi giá trị bằng nhau, mọi sai lệch so với trung bình đều bằng 0, do đó:

\[
\boxed{\operatorname{Var}(X)=0.}
\]

Trong thực hành thống kê, phương sai mẫu dùng mẫu số n-1 khi n>1; điều này không làm thay đổi kết luận rằng cột hằng có phương sai 0.

### 2.2. Vì sao thường có thể loại cột hằng?

Trong một tập train cố định, cột hằng không cung cấp khả năng phân biệt các ví dụ. Với mô hình tuyến tính có intercept, cột hằng còn có thể trùng vai trò với intercept. Loại cột này thường giúp giảm kích thước biểu diễn mà không làm mất thông tin biến thiên trong chính tập train đó.

Tuy nhiên, cần kiểm tra:

- Cột có thực sự hằng do đặc tính nghiệp vụ hay vì pipeline thu thập đang lỗi?
- Giá trị có hằng trong train nhưng có thể thay đổi trong dữ liệu tương lai không?
- Cột có được giữ để kiểm tra chất lượng nguồn dữ liệu, giám sát drift hoặc làm khóa nối không?
- Nếu cột được mã hóa từ biến phân loại, có phải nó chỉ là một dummy không xuất hiện trong train?

Một cột hằng trong train không thể giúp mô hình học tác động của giá trị khác chưa từng xuất hiện. Nhưng việc nó xuất hiện trong dữ liệu tương lai có thể là **tín hiệu thay đổi phân phối hoặc lỗi hệ thống**. Vì thế, có thể loại cột khỏi ma trận đầu vào của mô hình nhưng vẫn theo dõi nó trong hệ thống kiểm tra dữ liệu.

## 3. Đặc trưng gần như hằng (near-constant feature)

Một đặc trưng gần như hằng có một giá trị chiếm tỷ lệ áp đảo, chỉ một tỷ lệ rất nhỏ dòng mang giá trị khác.

Ví dụ:

| Giá trị của country | Số dòng | Tỷ lệ |
| --- | ---: | ---: |
| VN | 9.980 | 99,8% |
| SG | 15 | 0,15% |
| TH | 5 | 0,05% |
| **Tổng** | **10.000** | **100%** |

Đặc trưng này không hằng tuyệt đối nhưng phần lớn thông tin của nó tập trung vào một giá trị.

### 3.1. Tỷ lệ giá trị phổ biến nhất

Với biến phân loại X, gọi n_max là số lần xuất hiện của giá trị phổ biến nhất. Định nghĩa:

\[
\boxed{
D(X)=\frac{n_{\max}}{n_{\mathrm{valid}}}.
}
\]

Trong đó n_valid là số giá trị được quan sát nếu ta tính mức tập trung trên các giá trị không thiếu. Có thể báo cáo riêng tỷ lệ thiếu:

\[
M(X)=\frac{n_{\mathrm{missing}}}{n}.
\]

Nếu muốn xem thiếu như một trạng thái riêng, có thể tính thêm tỷ lệ phổ biến nhất trên **toàn bộ** bản ghi với missing là một nhóm. Hai cách tính trả lời câu hỏi khác nhau; cần ghi rõ cách xử lý missing.

Với ví dụ country, nếu bỏ qua missing:

\[
D(\text{country})=\frac{9980}{10000}=0{,}998=99{,}8\%.
\]

Một quy tắc minh họa có thể đánh dấu near-constant nếu D(X) ≥ 0,995 (giá trị phổ biến nhất chiếm ít nhất 99,5%). Ngưỡng này **không phải chuẩn chung**. Một hệ thống phát hiện gian lận có thể cần giữ một giá trị chỉ xuất hiện 0,1% vì đó chính là dấu hiệu bất thường.

### 3.2. Phương sai của biến nhị phân

Với biến nhị phân X thuộc {0,1} và p=P(X=1), phương sai là:

\[
\boxed{\operatorname{Var}(X)=p(1-p).}
\]

Nếu 99,5% giá trị bằng 1 và 0,5% bằng 0, thì:

\[
\operatorname{Var}(X)=0{,}995\times0{,}005=0{,}004975.
\]

Phương sai nhỏ phản ánh biến ít thay đổi. Nhưng phương sai **phụ thuộc thang đo**: đổi đơn vị từ mét sang milimét sẽ nhân phương sai với một hệ số bình phương. Vì thế, ngưỡng variance cần hiểu theo đơn vị và kiểu biến, không thể áp dụng cùng một số cho mọi cột số.

Với biến số liên tục, có thể xem thêm miền giá trị, độ lệch chuẩn, IQR hoặc khoảng phân vị như Q95−Q05. Nếu các giá trị đo có độ chính xác hữu hạn, một biến gần như hằng có thể chỉ dao động trong một khoảng nhỏ hơn sai số đo hoặc ngưỡng nghiệp vụ. Hệ số biến thiên (độ lệch chuẩn chia cho trị tuyệt đối của trung bình) đôi khi hữu ích để so sánh mức biến thiên tương đối, nhưng không ổn định khi trung bình gần 0 và nhạy với ngoại lệ. Vì vậy, hãy ưu tiên ngưỡng theo đơn vị và độ chính xác đo lường của miền dữ liệu, không áp dụng một ngưỡng chung cho mọi biến.

Với biến phân loại nhiều lớp, tỷ lệ mode thường dễ diễn giải hơn variance. Có thể bổ sung entropy:

\[
H(X)=-\sum_{k=1}^{K}p_k\log p_k.
\]

Entropy thấp cho thấy phân phối tập trung vào ít lớp; entropy chuẩn hóa bằng cách chia cho log K (khi K>1) giúp so sánh tương đối giữa số lớp khác nhau. Tuy nhiên, entropy cũng phụ thuộc cách mã hóa nhóm và cách xử lý missing.

### 3.3. Phân biệt near-constant với biến hiếm nhưng quan trọng

Không nên tự động xóa một biến chỉ vì giá trị phổ biến nhất chiếm 99%:

- Cờ **sự cố nghiêm trọng** có thể chỉ bật ở 0,1% thiết bị nhưng rất quan trọng.
- Một quốc gia mới xuất hiện ít có thể là phân khúc chiến lược.
- Một trạng thái lỗi hiếm có thể giúp phát hiện rủi ro an toàn.
- Một cột gần như hằng có thể cho biết dữ liệu đã được thu thập từ cùng một cấu hình phần cứng; giá trị khác dù ít có thể báo lỗi triển khai.

Hãy đặt ngưỡng theo mục tiêu, chi phí sai và số lượng mẫu ở lớp hiếm. Trước khi xóa, kiểm tra mối liên hệ với target trên **train** và xem xét yêu cầu nghiệp vụ. Việc dùng target để quyết định giữ hay bỏ cột là bước supervised selection; phải thực hiện bên trong quy trình đánh giá, không xem đó là phép lọc unsupervised thuần túy.

## 4. Đặc trưng trùng lặp chính xác

Hai cột trùng lặp chính xác nếu mọi dòng có cùng giá trị ở cả hai cột, kể cả cách biểu diễn missing theo quy ước đã chọn:

\[
\forall i,\quad X_j^{(i)}=X_k^{(i)}.
\]

Ví dụ:

| Bản ghi | monthly_fee | monthly_fee_copy |
| --- | ---: | ---: |
| 1 | 100 | 100 |
| 2 | 250 | 250 |
| 3 | 150 | 150 |
| 4 | 300 | 300 |

Nếu hai cột thực sự giống nhau trên toàn bộ dữ liệu train, chúng không bổ sung thông tin phân biệt cho mô hình. Có thể giữ một cột đại diện và ghi lại cột bị loại cùng lý do.

### 4.1. Cột trùng lặp không giống bản ghi trùng lặp

- **Duplicate feature/column:** hai cột chứa cùng chuỗi giá trị theo từng dòng.
- **Duplicate row:** hai hoặc nhiều dòng có cùng các giá trị trên tập cột được xét.

Loại cột trùng lặp và xử lý bản ghi trùng lặp là hai thao tác khác nhau. Bản ghi trùng có thể là giao dịch lặp do lỗi nhập, nhưng cũng có thể là hai sự kiện thật giống nhau; cần dùng khóa và ngữ cảnh nghiệp vụ để quyết định.

### 4.2. Trùng lặp sau chuẩn hóa

Hai cột có thể khác nhau về mặt ký tự nhưng biểu diễn cùng giá trị sau chuẩn hóa:

- "VN", "vn" và " VN " có thể là cùng mã quốc gia sau chuẩn hóa chữ hoa/thường và khoảng trắng.
- Ngày tháng ở hai định dạng khác nhau có thể biểu diễn cùng một thời điểm.
- Giá trị số được làm tròn hoặc quy đổi đơn vị có thể tạo ra cột gần trùng.

Chỉ so sánh sau khi đã định nghĩa chuẩn hóa hợp lệ. Không tự động chuyển mọi chuỗi về chữ thường hoặc xóa ký tự nếu những khác biệt đó có ý nghĩa trong miền dữ liệu.

### 4.3. Cách phát hiện cột trùng lặp

Với bảng dữ liệu dạng DataFrame, có thể chuyển vị rồi dùng duplicated để phát hiện những hàng giống nhau trong bảng chuyển vị:

```python
import pandas as pd

X_train = pd.DataFrame({
    "monthly_fee": [100, 250, 150, 300],
    "monthly_fee_copy": [100, 250, 150, 300],
    "tenure_months": [2, 12, 5, 24],
})

# Chỉ phát hiện trùng lặp trên dữ liệu train.
duplicate_mask = X_train.T.duplicated(keep="first")
duplicate_columns = X_train.columns[duplicate_mask].tolist()

print("Cột trùng lặp:", duplicate_columns)
X_train_deduplicated = X_train.loc[:, ~duplicate_mask]
print(X_train_deduplicated.columns.tolist())
```

Kết quả:

```text
Cột trùng lặp: ['monthly_fee_copy']
['monthly_fee', 'tenure_months']
```

Trong một pipeline thật, cần áp dụng cùng danh sách cột giữ lại cho validation/test. Nếu có giá trị thiếu, phải xác định hai giá trị missing ở cùng vị trí có được coi là tương đương hay không. Nên kiểm tra cả tên cột, kiểu dữ liệu và quy tắc chuẩn hóa trước khi phát hiện trùng lặp.

## 5. Đặc trưng tương quan cao và thông tin dư thừa

Hai cột không cần giống hệt từng giá trị mới có thể mang thông tin gần trùng. Ví dụ:

- monthly_fee và annual_fee = 12 × monthly_fee.
- Nhiệt độ tính theo Celsius và Fahrenheit.
- Tổng doanh thu và một cột được tạo từ cùng các thành phần doanh thu.
- Hai phép đo cảm biến cùng đo một hiện tượng với sai số nhỏ.

Các cặp này có thể tương quan rất cao. Tuy nhiên, **tương quan cao không đồng nghĩa với trùng lặp chính xác** và không đủ để kết luận phải xóa một cột.

### 5.1. Pearson correlation

Hệ số tương quan Pearson đo mức quan hệ tuyến tính giữa hai biến số:

\[
r_{XY}=
\frac{\sum_i(x_i-\bar x)(y_i-\bar y)}
{\sqrt{\sum_i(x_i-\bar x)^2}\sqrt{\sum_i(y_i-\bar y)^2}}.
\]

Giá trị nằm trong [-1,1]:

- Gần +1: quan hệ tuyến tính dương mạnh.
- Gần -1: quan hệ tuyến tính âm mạnh.
- Gần 0: không có quan hệ tuyến tính rõ; vẫn có thể có quan hệ phi tuyến.

Nếu Y=12X, tương quan Pearson là +1 khi X có phương sai khác 0. Nếu Y=100-X, tương quan là -1. Cả hai có thể chứa cùng một thông tin theo phép biến đổi xác định, nhưng đơn vị và cách diễn giải khác nhau.

### 5.2. Spearman correlation

Spearman tính tương quan Pearson trên **thứ hạng** thay vì giá trị gốc. Nó đo mức liên hệ đơn điệu (monotonic), có thể phát hiện quan hệ tăng/giảm có thứ tự nhưng không tuyến tính. Spearman cũng có thể cao khi hai biến là các phép biến đổi đơn điệu khác nhau.

### 5.3. Vì sao không nên xóa mọi cặp có |r| lớn?

Một cặp có |r|=0,99 có thể:

- Là hai phép đo cùng một đại lượng, một cột có chất lượng cao hơn.
- Là hai biến khác nhau nhưng cùng tăng theo một xu hướng chung.
- Chỉ tương quan cao trong train, nhưng quan hệ thay đổi theo thời gian hoặc phân khúc.
- Cùng dự báo target nhưng có ý nghĩa nghiệp vụ, độ trễ hoặc khả năng sẵn có khác nhau.

Với mô hình tuyến tính, các biến tương quan cao có thể gây **đa cộng tuyến**, khiến hệ số ước lượng nhạy với mẫu, sai số chuẩn lớn hoặc khó diễn giải từng hệ số. Nhưng dự đoán tổng thể có thể vẫn tốt. Với cây quyết định hoặc mô hình regularized, hệ quả khác nhau; một số mô hình có thể chọn một biến bất kỳ trong nhóm tương quan mà hiệu năng không đổi nhiều, nhưng tầm quan trọng đặc trưng có thể bị chia sẻ hoặc không ổn định.

Trước khi loại một cột, hãy xem:

1. Có quan hệ xác định chính xác hay chỉ là tương quan cao?
2. Cột nào đo lường đáng tin cậy hơn, ít thiếu hơn và ít tốn chi phí thu thập hơn?
3. Cột nào có sẵn tại thời điểm dự đoán?
4. Cột nào có ý nghĩa nghiệp vụ, dễ giải thích hoặc cần cho kiểm soát?
5. Hiệu năng và độ ổn định thay đổi thế nào khi bỏ một cột trong validation?

### 5.4. Cặp tương quan không phải là bằng chứng nhân quả

Hai biến có thể tương quan vì cùng chịu tác động của một biến thứ ba, cùng xu hướng thời gian hoặc cùng được tạo từ một nguồn. Không thể kết luận biến này gây ra biến kia chỉ từ ma trận tương quan. Chọn đặc trưng dựa trên tương quan là một quyết định về biểu diễn và dự đoán, không phải phân tích nhân quả.

## 6. Đo sự dư thừa cho biến phân loại và biến hỗn hợp

Ma trận Pearson chỉ áp dụng trực tiếp cho biến số. Khi bảng có biến phân loại hoặc biến hỗn hợp, cần phép đo phù hợp:

| Kiểu cặp biến | Phép đo có thể dùng | Ý nghĩa |
| --- | --- | --- |
| Số – số | Pearson, Spearman | Quan hệ tuyến tính hoặc đơn điệu |
| Danh mục – danh mục | Cramér's V, mutual information | Mức liên hệ giữa hai biến phân loại |
| Số – danh mục | Eta-squared/ANOVA effect size, mutual information | Mức khác biệt phân phối số giữa các nhóm |
| Chuỗi thời gian – chuỗi thời gian | Tương quan theo độ trễ, kiểm tra đồng biến theo thời gian | Quan hệ có thể phụ thuộc độ trễ và tính dừng |

Với bảng chéo r × c, Cramér's V có dạng:

\[
\boxed{
V=\sqrt{\frac{\chi^2}{n\min(r-1,c-1)}}.
}
\]

Trong đó chi-squared là thống kê kiểm định độc lập trên bảng chéo, n là số quan sát và r,c là số hàng/cột có dữ liệu. Giá trị gần 0 biểu thị liên hệ yếu, gần 1 biểu thị liên hệ mạnh theo thước đo này. Với mẫu nhỏ hoặc bảng nhiều mức, cần cân nhắc hiệu chỉnh sai lệch và số lượng quan sát trong từng ô.

**Mutual information (MI)** đo lượng thông tin một biến cung cấp về biến kia. MI bằng 0 khi độc lập theo phân phối, nhưng ước lượng MI từ dữ liệu hữu hạn có thể dương do nhiễu; cần cách ước lượng và kiểm định phù hợp. Cả Cramér's V và MI đều cho biết **liên hệ**, không tự động cho biết một cột có thể thay thế cột kia.

Nếu hai cột phân loại gần như xác định lẫn nhau, chúng có thể dư thừa, nhưng cần kiểm tra:

- Có phải chỉ một nhóm dữ liệu xuất hiện trong train?
- Một cột có nhiều mức hiếm chưa quan sát đủ?
- Mối quan hệ có ổn định trên validation và theo thời gian?
- Hai cột có đại diện cho hai khía cạnh nghiệp vụ khác nhau dù liên hệ mạnh?

## 7. Quy trình lọc đặc trưng có kiểm soát

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. **Kiểm tra dữ liệu đầu vào:** chuẩn hóa kiểu dữ liệu, giá trị thiếu, mã đặc biệt, đơn vị và tên cột.
2. **Tách dữ liệu:** xác định train/validation/test theo thời gian, nhóm hoặc chiến lược phù hợp trước khi học ngưỡng lọc.
3. **Lọc cột hằng:** dùng phương sai bằng 0 hoặc kiểm tra số giá trị duy nhất trên train.
4. **Đánh dấu cột gần hằng:** tính tỷ lệ giá trị phổ biến nhất, tỷ lệ thiếu và số lượng lớp hiếm; tạo danh sách cần xem xét.
5. **Loại cột trùng lặp chính xác:** xác nhận theo dòng trên train, giữ một cột đại diện.
6. **Tìm nhóm tương quan/liên hệ cao:** tính thước đo phù hợp theo loại biến, xem các cặp ứng viên thay vì tự động xóa hàng loạt.
7. **Chọn đại diện:** ưu tiên ý nghĩa, độ tin cậy, tính sẵn có tại thời điểm dự đoán, chi phí và độ ổn định.
8. **Đánh giá bằng validation/cross-validation:** so sánh baseline với các phương án lọc, đo cả chất lượng dự đoán và chi phí.
9. **Khóa danh sách đặc trưng:** ghi phiên bản, cột bị loại, lý do, ngưỡng và thống kê; áp dụng cùng quyết định lên dữ liệu mới.
10. **Theo dõi drift:** giám sát các cột từng hằng/gần hằng để phát hiện khi nguồn dữ liệu thay đổi.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Tập đặc trưng train"] --> B{"Phương sai = 0?"}
    B -->|"Có"| C["Đưa vào danh sách cột hằng"]
    B -->|"Không"| D{"Tỷ lệ mode vượt ngưỡng?"}
    D -->|"Có"| E["Đánh dấu near-constant, xem lớp hiếm và nghiệp vụ"]
    D -->|"Không"| F["Giữ để kiểm tra tiếp"]
    C --> G["Kiểm tra trùng lặp chính xác"]
    E --> G
    F --> G
    G --> H{"Có cột giống hệt?"}
    H -->|"Có"| I["Giữ một cột đại diện, ghi lý do"]
    H -->|"Không"| J["Phân tích tương quan/liên hệ"]
    I --> J
    J --> K["Đánh giá trên validation/CV"]
    K --> L["Khóa pipeline và theo dõi dữ liệu mới"]
```

### Bảng quyết định giữ hay bỏ

| Tình huống | Hành động khởi đầu | Điều cần xác nhận |
| --- | --- | --- |
| Cột hằng do lỗi xuất dữ liệu | Cách ly hoặc loại khỏi đầu vào mô hình | Có cần cảnh báo lỗi nguồn không? |
| Cột hằng do thiết kế cố định | Thường có thể loại khỏi mô hình | Có giá trị kiểm soát hoặc nghiệp vụ không? |
| Cột gần hằng nhưng lớp hiếm quan trọng | Giữ hoặc đánh giá riêng | Recall lớp hiếm, số lượng mẫu và chi phí sai |
| Hai cột giống hệt | Giữ một cột đại diện | Chất lượng, tên, tính sẵn có và ý nghĩa nghiệp vụ |
| Hai cột tương quan rất cao | Đánh giá từng phương án bỏ | Ổn định theo mẫu, mô hình và thời gian |
| Mã định danh có nhiều giá trị | Không dùng near-constant filter | Có rò rỉ, khả năng học thuộc hoặc mục tiêu định danh hợp lệ không? |

## 8. Cài đặt bằng scikit-learn và pandas

### 8.1. VarianceThreshold cho biến số

VarianceThreshold của scikit-learn loại các đặc trưng có phương sai **không vượt ngưỡng** đã đặt. Ngưỡng mặc định bằng 0, vì vậy mặc định nó loại đặc trưng hằng; muốn lọc near-constant phải chọn ngưỡng dương phù hợp.

```python
import numpy as np
from sklearn.feature_selection import VarianceThreshold

# Ví dụ dữ liệu nhị phân: cột thứ nhất hằng, cột thứ hai có một giá trị 1.
X_train = np.array([
    [1, 0],
    [1, 0],
    [1, 0],
    [1, 1],
    [1, 0],
], dtype=float)

# threshold=0 chỉ loại cột có variance bằng 0.
constant_filter = VarianceThreshold(threshold=0.0)
X_train_kept = constant_filter.fit_transform(X_train)

print("Variance:", X_train.var(axis=0))
print("Mask:", constant_filter.get_support())
```

Với dữ liệu nhị phân có p là tỷ lệ số 1, variance bằng p(1-p). Nếu tỷ lệ số 1 là 99,5%, variance là 0,004975; một ngưỡng 0,01 sẽ loại cột đó. Nhưng nếu biến có đơn vị đo liên tục, variance 0,01 có ý nghĩa khác. **Không chuẩn hóa trước khi dùng ngưỡng variance dựa trên đơn vị gốc** nếu mục tiêu là phát hiện biến có biến thiên nhỏ theo thang đo nghiệp vụ; StandardScaler thường làm variance của các biến không hằng trở nên gần 1.

VarianceThreshold cần dữ liệu số phù hợp. Với biến phân loại chưa mã hóa, dùng tỷ lệ mode hoặc entropy sẽ dễ diễn giải hơn. Nếu có missing, cần quyết định cách xử lý và tính thống kê trên phần quan sát; không để mã missing như -1 làm variance giả tạo.

### 8.2. Đánh dấu near-constant cho biến phân loại

Ví dụ hàm sau trả về tỷ lệ mode, tỷ lệ thiếu và số giá trị phân biệt. Nó **đánh dấu để xem xét**, không tự động xóa:

```python
import pandas as pd


def categorical_concentration_report(
    frame: pd.DataFrame,
    max_dominant_share: float = 0.995,
) -> pd.DataFrame:
    if not 0 < max_dominant_share <= 1:
        raise ValueError("Ngưỡng phải thuộc (0, 1]")

    rows = []
    n = len(frame)
    for column in frame.columns:
        series = frame[column]
        non_missing = series.dropna()
        missing_rate = series.isna().mean() if n else float("nan")

        if len(non_missing) == 0:
            dominant_share = float("nan")
            dominant_value = None
            unique_count = 0
        else:
            counts = non_missing.value_counts(dropna=True)
            dominant_value = counts.index[0]
            dominant_share = counts.iloc[0] / len(non_missing)
            unique_count = non_missing.nunique()

        rows.append({
            "feature": column,
            "dominant_value": dominant_value,
            "dominant_share_non_missing": dominant_share,
            "missing_rate": missing_rate,
            "unique_count_non_missing": unique_count,
            "flag_near_constant": (
                pd.notna(dominant_share)
                and dominant_share >= max_dominant_share
            ),
        })

    return pd.DataFrame(rows)


sample = pd.DataFrame({
    "country": ["VN"] * 998 + ["SG", "TH"],
    "channel": ["Web", "App"] * 500,
    "optional_note": [None] * 995 + ["a", "b", "c", "d", "e"],
})

print(categorical_concentration_report(sample))
```

Trong hàm trên, tỷ lệ mode được tính **trên giá trị không thiếu** và tỷ lệ missing được báo riêng. Cột thiếu 99,5% sẽ không bị gắn near-constant chỉ vì missing áp đảo; nó vẫn xuất hiện với missing_rate cao để nhóm dữ liệu điều tra. Nếu mục tiêu là coi missing như một trạng thái, cần tính thêm tỷ lệ mode trên toàn bộ bản ghi và ghi rõ quy tắc đó.

### 8.3. Tìm cặp biến số tương quan cao

Đoạn mã sau chỉ tạo danh sách **cặp ứng viên** trên dữ liệu train. Nó không tự xóa cột:

```python
import numpy as np
import pandas as pd


def highly_correlated_pairs(
    frame: pd.DataFrame,
    threshold: float = 0.98,
    method: str = "spearman",
) -> pd.DataFrame:
    numeric = frame.select_dtypes(include="number")
    corr = numeric.corr(method=method).abs()
    upper_mask = np.triu(np.ones(corr.shape, dtype=bool), k=1)
    upper = corr.where(upper_mask)

    pairs = []
    for column in upper.columns:
        for row in upper.index:
            value = upper.loc[row, column]
            if pd.notna(value) and value >= threshold:
                pairs.append({
                    "feature_a": row,
                    "feature_b": column,
                    "abs_correlation": float(value),
                })
    return pd.DataFrame(
        pairs,
        columns=["feature_a", "feature_b", "abs_correlation"],
    ).sort_values("abs_correlation", ascending=False)


candidate_pairs = highly_correlated_pairs(
    X_train_dataframe,
    threshold=0.98,
    method="spearman",
)
print(candidate_pairs)
```

Trước khi chạy, cần xử lý hoặc xác định cách tính với missing và kiểm tra cột hằng vì tương quan của cột có phương sai 0 không được xác định. corr() thường dùng các cặp dòng có đủ dữ liệu cho từng cặp biến; nếu tỷ lệ missing khác nhau, mỗi hệ số có thể dựa trên một tập con khác nhau. Hãy báo số quan sát hiệu lực nếu so sánh các cặp quan trọng.

### 8.4. Đặt bộ lọc trong pipeline

Ví dụ tối giản cho các đặc trưng số:

```python
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

numeric_model = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("constant_filter", VarianceThreshold(threshold=0.0)),
    ("scaler", StandardScaler()),
    ("classifier", LogisticRegression(max_iter=1000)),
])

# Dùng pipeline bên trong cross-validation:
# cross_validate(numeric_model, X_train, y_train, cv=5, scoring="f1")
```

Pipeline bảo đảm imputer và bộ lọc được **fit trong từng fold train** khi dùng cross-validation đúng cách. Không fit VarianceThreshold hoặc phát hiện cột tương quan cao trên toàn bộ dữ liệu rồi mới chia train/test. Với bước lọc dựa trên target hoặc quy tắc lựa chọn đại diện, cũng cần đặt logic đó trong quy trình fit của từng fold nếu nó dùng thông tin từ dữ liệu.

Trong pipeline thực tế có cả biến số và phân loại, có thể dùng ColumnTransformer cho từng nhánh, mã hóa biến phân loại trước khi áp dụng bộ lọc phù hợp. Không phải mọi biến sau one-hot đều nên lọc theo cùng một ngưỡng: dummy hiếm có thể đại diện cho một nhóm nghiệp vụ quan trọng.

## 9. Lựa chọn cột đại diện khi có nhóm dư thừa

Khi tìm thấy một nhóm cột trùng lặp hoặc tương quan cao, cần chọn cột đại diện có căn cứ. Có thể dùng thứ tự ưu tiên:

1. **Tính đúng và độ tin cậy:** cột nào ít lỗi đo, ít missing, ít bị sửa thủ công?
2. **Tính sẵn có:** cột nào tồn tại tại đúng thời điểm hệ thống cần dự đoán?
3. **Ý nghĩa nghiệp vụ:** cột nào có định nghĩa ổn định, dễ giải thích và được quản lý?
4. **Chi phí:** cột nào rẻ hơn để thu thập, lưu trữ và cập nhật?
5. **Độ ổn định:** quan hệ giữa các cột có giữ trên các giai đoạn thời gian và nhóm dữ liệu khác nhau?
6. **Hiệu năng mô hình:** loại từng cột hoặc từng nhóm rồi so sánh trên validation theo cùng thiết kế.

Ví dụ, annual_fee có thể được tính từ monthly_fee. Nếu giá trị phí năm thực tế còn bao gồm chiết khấu và phí phụ, hai cột không còn tương đương; giữ cả hai có thể giúp mô hình nhận ra chính sách giá. Nếu annual_fee chỉ là phép nhân chính xác 12 và không có ý nghĩa riêng, giữ monthly_fee có thể dễ giải thích hơn.

### Ma trận tương quan cần đọc theo nhóm

Một nhóm ba cột có thể có:

| Cặp | Độ lớn tương quan |
| --- | ---: |
| A – B | 0,99 |
| A – C | 0,98 |
| B – C | 0,97 |

Không nhất thiết xóa cả ba. Có thể chọn một đại diện nếu chúng đo cùng một khái niệm và phép đo thay thế ổn định. Nhưng nếu C đại diện cho một khía cạnh khác hoặc cải thiện dự đoán trên một nhóm dữ liệu, cần đánh giá trước khi bỏ.

Một cách làm là xây dựng **nhóm đặc trưng liên quan** (correlation clusters), rồi chọn một cột đại diện theo tiêu chí nghiệp vụ và validation. Đừng duyệt các cặp rồi xóa tuần tự một cách máy móc: quyết định bỏ A ở cặp A–B có thể làm thay đổi cách xử lý cặp A–C và B–C.

## 10. Đánh giá tác động sau khi lọc

Một bộ lọc chỉ hữu ích khi giúp hệ thống đạt mục tiêu tốt hơn hoặc đơn giản hơn mà không làm mất thông tin cần thiết. Nên so sánh ít nhất:

| Phiên bản | Mô tả |
| --- | --- |
| Baseline | Dùng toàn bộ đặc trưng hợp lệ ban đầu |
| Constant filter | Chỉ bỏ các cột phương sai bằng 0 trên train |
| Near-constant review | Bỏ các cột được xác nhận ít giá trị hữu ích sau khi kiểm tra lớp hiếm/nghiệp vụ |
| Exact duplicate removal | Giữ một cột trong mỗi nhóm trùng lặp chính xác |
| Correlation pruning | Bỏ một số cột trong nhóm tương quan cao theo quy tắc đã ghi |
| Kết hợp | Dùng các bước đã chọn trong cùng pipeline |

Đo:

- **Hiệu năng dự đoán:** precision, recall, F1, ROC-AUC/PR-AUC, log loss hoặc MAE/RMSE tùy bài toán.
- **Hiệu năng theo nhóm:** lớp hiếm, vùng, loại thiết bị, thời kỳ hoặc phân khúc có thể bị ảnh hưởng khác nhau.
- **Số đặc trưng còn lại:** mức giảm chiều và khả năng diễn giải.
- **Chi phí huấn luyện/suy luận:** thời gian, bộ nhớ và chi phí thu thập đặc trưng.
- **Độ ổn định:** các cột được chọn có thay đổi mạnh giữa các fold hoặc giai đoạn không?
- **Chất lượng dữ liệu:** cột bị loại có đang báo hiệu lỗi thu thập hoặc thay đổi nguồn không?

Nếu mục tiêu là mô hình dự đoán, một tập đặc trưng ít hơn với hiệu năng tương đương có thể là lựa chọn tốt vì chi phí thấp và dễ vận hành. Nếu mô hình phục vụ giải thích hoặc kiểm soát nghiệp vụ, việc bỏ một cột tương quan cao có thể làm mất thông tin cần giải thích dù metric dự đoán không đổi.

### Cẩn thận với đánh giá sau chọn đặc trưng

Nếu thử nhiều ngưỡng variance, nhiều ngưỡng tương quan và nhiều tổ hợp cột rồi chọn phương án có điểm validation cao nhất, điểm validation cũng có thể bị **overfit do quá trình lựa chọn**. Dùng cross-validation phù hợp, và giữ test cuối hoàn toàn độc lập cho đánh giá sau cùng. Nếu cần chọn rất nhiều bước, có thể dùng nested cross-validation để tách quá trình chọn cấu hình khỏi ước lượng hiệu năng tổng quát.

## 11. Những nhầm lẫn thường gặp

**“Đặc trưng gần như hằng chắc chắn vô ích.”** Không đúng. Một giá trị hiếm có thể chứa tín hiệu rủi ro hoặc biểu diễn nhóm quan trọng. Cần xem lớp hiếm, số lượng mẫu và chi phí sai.

**“Variance thấp có nghĩa ít thông tin trong mọi đơn vị.”** Phương sai phụ thuộc thang đo; một biến có variance nhỏ do đơn vị rất nhỏ vẫn có thể phân biệt tốt. Cần hiểu đơn vị và ngưỡng.

**“Tương quan 0,99 nghĩa là hai cột giống hệt.”** Không. Tương quan cao chỉ cho biết quan hệ thống kê mạnh theo một thước đo; hai cột có thể khác đơn vị, độ nhiễu, độ sẵn có và ý nghĩa.

**“Hai cột tương quan cao thì phải xóa một.”** Không phải lúc nào cũng vậy. Mô hình, mục tiêu diễn giải, tính ổn định và vai trò nghiệp vụ quyết định.

**“Cột ID nhiều giá trị sẽ vượt qua bộ lọc nên chắc chắn hữu ích.”** Bộ lọc near-constant không phát hiện đặc trưng định danh vô ích. Cần kiểm tra riêng ID, khả năng học thuộc và rò rỉ.

**“Có thể tính thống kê trên toàn bộ dữ liệu trước khi chia.”** Điều đó làm thông tin validation/test ảnh hưởng tới quyết định lọc. Fit bộ lọc trên train hoặc trong từng fold.

**“Loại cột hằng khỏi mô hình nghĩa là không cần giám sát nó.”** Không đúng. Một cột hằng bất thường có thể báo lỗi nguồn hoặc drift; vẫn có thể cần theo dõi ngoài pipeline dự đoán.

**“Tỷ lệ mode tính cả missing hay bỏ missing đều như nhau.”** Không. Hai quy ước cho kết quả khác nhau. Hãy báo tỷ lệ thiếu riêng và nêu mẫu số dùng để tính concentration.

**“Xóa cột trùng lặp là xóa dòng trùng lặp.”** Đây là hai vấn đề khác nhau; cần kiểm tra bằng tiêu chí riêng.

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Phương sai và cột hằng

Cho ba đặc trưng:

- A = [5, 5, 5, 5, 5]
- B = [0, 0, 0, 0, 1]
- C = [10, 20, 30, 40, 50]

1. Cột nào hằng?
2. Tính phương sai tổng thể của A và B.
3. Nếu dùng VarianceThreshold(threshold=0), cột nào bị loại?
4. Vì sao không nên tự động xóa B chỉ vì phần lớn giá trị bằng 0?

### Bài 2 — Tỷ lệ mode và ngưỡng

Một biến phân loại có 10.000 dòng: VN = 9.950, SG = 30, TH = 20.

1. Tính tỷ lệ mode.
2. Với ngưỡng 99,5%, cột có được đánh dấu near-constant không nếu dùng điều kiện lớn hơn hoặc bằng?
3. Nếu lớp SG là thị trường mới cần theo dõi, nên quyết định thế nào?

### Bài 3 — Trùng lặp và tương quan

Cho:

- x = [1, 2, 3, 4, 5]
- x_copy = [1, 2, 3, 4, 5]
- y = [10, 20, 30, 40, 50]
- z = [2, 4, 6, 8, 11]

1. Cặp nào trùng lặp chính xác?
2. Cặp nào có tương quan Pearson bằng 1?
3. Vì sao z gần tuyến tính với x nhưng không trùng lặp chính xác?
4. Nêu tiêu chí chọn cột đại diện nếu x và y là hai cách biểu diễn cùng một đại lượng.

### Bài 4 — Phân biệt thang đo

Một biến A đo chiều dài bằng mét có variance 0,0004; biến B đo thời gian bằng giây có variance 0,5.

1. Có thể kết luận A ít thông tin hơn B chỉ dựa trên hai phương sai này không?
2. Khi nào nên dùng ngưỡng variance theo đơn vị gốc?
3. Vì sao chuẩn hóa trước VarianceThreshold có thể làm mất ý nghĩa của ngưỡng lọc?

### Bài 5 — Tránh data leakage

Một nhóm tính ma trận tương quan trên toàn bộ dữ liệu gồm train và test, bỏ các cột có tương quan trên 0,98, rồi đánh giá mô hình trên test.

1. Vấn đề nằm ở đâu?
2. Thiết kế lại quy trình chọn cột.
3. Nếu chọn cột bằng nhiều lần thử trên validation, vì sao điểm validation có thể lạc quan?

### Bài 6 — Quyết định giữ đặc trưng hiếm

Một cột fraud_flag chỉ bằng 1 ở 0,2% bản ghi. Hai người đề xuất:

- A: xóa vì tỷ lệ mode là 99,8%.
- B: giữ vì đó có thể là tín hiệu gian lận.

Hãy đề xuất các kiểm tra cần làm trước khi quyết định. Nêu ít nhất ba chỉ số hoặc khía cạnh ngoài tỷ lệ mode.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1.** (1) A hằng; B gần như hằng; C biến thiên. (2) Var(A)=0. Với B, mean=0,2; Var(B)=[4(0-0,2)^2+(1-0,2)^2]/5=0,16. (3) Chỉ A bị loại. (4) B có thể chứa tín hiệu hiếm quan trọng; cần xem mối liên hệ với target và chi phí bỏ sót.

**Bài 2.** (1) 9950/10000=99,5%. (2) Có, vì ngưỡng dùng điều kiện ≥99,5%. (3) Đánh dấu để xem xét, kiểm tra số lượng và hiệu năng ở SG, vai trò nghiệp vụ và tính ổn định theo thời gian; không xóa tự động.

**Bài 3.** (1) x và x_copy trùng chính xác. (2) x và y có Pearson bằng 1 vì y=10x. (3) z chỉ gần tuyến tính; tại phần tử cuối, z=11 thay vì 10, nên không bằng phép nhân cố định chính xác trên mọi dòng. (4) Chọn dựa trên đơn vị dễ hiểu, chất lượng đo, tính sẵn có, missing, chi phí và hiệu năng validation.

**Bài 4.** Không thể so sánh trực tiếp variance của hai biến khác đơn vị. Dùng ngưỡng gốc khi có ý nghĩa nghiệp vụ rõ về mức dao động không đáng kể. Chuẩn hóa thường đưa variance của các biến không hằng về gần 1, khiến bộ lọc không còn đo độ biến thiên theo đơn vị ban đầu.

**Bài 5.** (1) Test đã tham gia quyết định cột nên có leakage từ phân phối test vào lựa chọn đặc trưng. (2) Chia train/test trước; fit correlation filter trên train, áp dụng danh sách cột cố định cho validation/test; trong CV, fit riêng mỗi fold. (3) Chọn cấu hình lặp lại dựa trên validation làm mô hình lựa chọn thích nghi với nhiễu của tập đó.

**Bài 6.** Kiểm tra số lượng ca fraud thực tế và độ tin cậy nhãn; recall/precision hoặc PR-AUC của nhóm fraud; quan hệ với target trên train và validation; chi phí false negative/false positive; phân phối theo thời gian/nhóm; liệu cột có leakage hoặc chỉ có sau khi gian lận đã xảy ra. Tỷ lệ hiếm không đủ để quyết định xóa.

</details>

## Tổng kết

- **Đặc trưng hằng** có phương sai bằng 0 trên tập đang xét; thường có thể bỏ khỏi đầu vào mô hình nhưng vẫn cần theo dõi nếu nó phản ánh chất lượng dữ liệu hoặc thay đổi nguồn.
- **Đặc trưng gần như hằng** có một giá trị chiếm tỷ lệ rất lớn. Tỷ lệ mode, phương sai, entropy và tỷ lệ thiếu giúp phát hiện, nhưng ngưỡng phải phù hợp miền nghiệp vụ; lớp hiếm có thể rất quan trọng.
- **Đặc trưng trùng lặp chính xác** có cùng giá trị theo từng dòng và thường có thể giữ một cột đại diện. **Tương quan cao** chỉ là quan hệ thống kê mạnh, không tự chứng minh hai cột có thể thay thế nhau.
- Chọn cột đại diện dựa trên độ tin cậy, tính sẵn có, ý nghĩa, chi phí và kết quả validation. Với biến phân loại hoặc dữ liệu hỗn hợp, dùng thước đo phù hợp thay vì chỉ Pearson.
- Fit mọi bộ lọc học từ dữ liệu **chỉ trên train hoặc trong từng fold**; áp dụng cùng quyết định lên validation/test và theo dõi drift sau triển khai.

Mục tiêu của lọc đặc trưng là tạo ra biểu diễn gọn hơn mà vẫn giữ thông tin cần cho nhiệm vụ. Hãy kết hợp thống kê, hiểu biết nghiệp vụ và đánh giá ngoài mẫu thay vì xóa cột chỉ vì một ngưỡng có vẻ thuận tiện.
