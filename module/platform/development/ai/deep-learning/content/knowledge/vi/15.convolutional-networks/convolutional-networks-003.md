# Pooling, downsampling và giữ thông tin không gian

Trong module **AI_DEEP_LEARNING**, mạng nơ-ron tích chập (CNN) học đặc trưng từ ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Một quyết định quan trọng khi xây dựng CNN là **giảm kích thước biểu diễn ở đâu, giảm bằng cách nào và giữ lại thông tin nào**. Pooling và downsampling giúp giảm bộ nhớ, giảm phép tính ở các tầng sâu và mở rộng vùng quan sát theo tọa độ đầu vào. Đổi lại, chúng có thể làm mất vị trí chính xác, đường biên hoặc dấu hiệu nhỏ mà tác vụ cần.

Bài học thuộc chương **Mạng tích chập** trình bày công thức kích thước feature map, max/average pooling, adaptive và global pooling, strided convolution, aliasing và anti-aliasing, cùng các kiến trúc giữ chi tiết như U-Net và Feature Pyramid Network. Các ví dụ PyTorch giúp kiểm tra shape, giá trị đầu ra, gradient và ảnh hưởng của dịch chuyển. Mục tiêu là chọn phép giảm mẫu theo yêu cầu dự đoán, không theo thói quen dùng một cấu hình cho mọi CNN.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của pooling và downsampling, phân biệt chúng với convolution, normalization và augmentation.
2. Tính kích thước đầu ra theo kernel, stride, padding và dilation.
3. Phân biệt max pooling, average pooling, global pooling và adaptive pooling.
4. Giải thích ảnh hưởng của pooling đến receptive field, chi phí tính toán, độ nhạy dịch chuyển và thông tin vị trí.
5. Nhận diện aliasing khi giảm mẫu và giải thích vai trò của lọc thông thấp.
6. So sánh pooling với strided convolution.
7. Dùng skip connection và multi-scale features để giữ chi tiết không gian.
8. Cài đặt, kiểm tra các phép pooling/downsampling bằng PyTorch.
9. Thiết kế thí nghiệm so sánh chất lượng, chi phí và độ bền với dịch chuyển nhỏ.
10. Tránh lỗi shape, padding, kích thước lẻ và mất chi tiết đối tượng nhỏ.

## 2. Feature map lưu giữ thông tin gì?

Một CNN thường nhận tensor ảnh có shape:

\[
X\in\mathbb R^{N\times C\times H\times W},
\]

trong đó `N` là batch size, `C` là số kênh, `H` là chiều cao và `W` là chiều rộng. Sau convolution và activation, ta có feature map:

\[
F\in\mathbb R^{N\times C'\times H'\times W'}.
\]

Mỗi vị trí `(h,w)` chứa vector đặc trưng mô tả tín hiệu mà bộ lọc phát hiện trong vùng receptive field tương ứng. Tầng nông thường phản ánh cạnh, góc, texture và mẫu cục bộ; tầng sâu có thể phản ánh bộ phận hoặc cấu trúc ngữ nghĩa phức tạp hơn.

**Thông tin không gian** gồm:

- **Vị trí:** đặc trưng xuất hiện ở đâu trong ảnh/feature map.
- **Hình dạng và bố cục:** các bộ phận nằm tương quan thế nào.
- **Ranh giới:** vị trí biên đối tượng hoặc vùng chuyển lớp.
- **Tỷ lệ và khoảng cách:** một vùng chiếm bao nhiêu diện tích, cách vùng khác bao xa.
- **Chi tiết cục bộ:** vật thể nhỏ, đường mảnh, chữ nhỏ hoặc điểm bất thường.
- **Quan hệ đa tỷ lệ:** cấu trúc toàn cục và dấu hiệu cục bộ cùng tồn tại ra sao.

Nếu feature map từ `64\times64` giảm còn `32\times32`, mỗi ô đầu ra thường tổng hợp thông tin từ vùng đầu vào lớn hơn. Ta tiết kiệm bộ nhớ và phép tính, nhưng không còn biểu diễn riêng từng vị trí ban đầu.

### 2.1. Vì sao CNN cần giảm kích thước?

Với convolution có đầu vào `N\times C_{in}\times H\times W`, đầu ra `N\times C_{out}\times H\times W` và kernel `K\times K`, số phép nhân cộng xấp xỉ tỷ lệ với:

\[
H W C_{in}C_{out}K^2.
\]

Nếu giảm H và W xuống một nửa, số vị trí không gian giảm còn khoảng một phần tư. Các tầng sâu có thể dùng nhiều kênh hơn trong cùng ngân sách. Downsampling còn làm vùng receptive field tính theo pixel đầu vào tăng nhanh hơn ở các tầng sau.

Tuy vậy, giảm kích thước quá sớm khiến mạng khó phát hiện dấu hiệu nhỏ hoặc định vị chính xác. Với phân loại ảnh toàn cục, mất một phần tọa độ có thể chấp nhận được; với segmentation, detection, pose estimation hoặc OCR, chi tiết không gian là một phần của target.

## 3. Downsampling và pooling

**Downsampling** là thao tác giảm số mẫu/vị trí theo một hoặc nhiều trục. Giảm mẫu hệ số 2 trên feature map hai chiều thường biến `H\times W` thành gần `H/2\times W/2`.

**Pooling** là họ phép toán tổng hợp các giá trị trong một cửa sổ cục bộ. Pooling thường giữ nguyên số kênh và giảm H, W. Max pooling lấy cực đại trong từng cửa sổ; average pooling lấy trung bình.

Các phép downsampling khác:

- **Strided convolution:** convolution với stride lớn hơn 1, vừa học bộ lọc vừa giảm vị trí đầu ra.
- **Interpolation + sampling:** lọc hoặc nội suy trước rồi lấy mẫu thưa hơn.
- **Patch merging:** kết hợp các ô lân cận thành token/feature mới trong kiến trúc phân cấp.
- **Pixel unshuffle/space-to-depth:** chuyển các vị trí lân cận thành kênh, giảm H/W nhưng tăng C; nếu sắp xếp đúng, phép biến đổi có thể bảo toàn các giá trị.
- **Dilation:** tăng khoảng cách giữa phần tử kernel để mở rộng receptive field mà không nhất thiết giảm H/W.

Pooling là một lựa chọn downsampling, không phải tên gọi chung cho mọi phép giảm kích thước.

## 4. Công thức kích thước đầu ra

Với một chiều đầu vào kích thước `L`, kernel `K`, stride `S`, padding `P` và dilation `D`, kích thước đầu ra theo chế độ floor là:

\[
\boxed{
L_{out}=
\left\lfloor
\frac{L+2P-D(K-1)-1}{S}+1
\right\rfloor
}
\]

Công thức áp dụng cho pooling và convolution hai chiều theo từng trục. Với chiều cao, thay `L` bằng `H`; với chiều rộng, thay bằng `W`.

Trong PyTorch, `nn.MaxPool2d` và `nn.AvgPool2d` nhận kernel/stride/padding; nếu không truyền stride, mặc định thường bằng kernel. **Không suy luận stride từ tên lớp**: hãy đọc config và tính shape thực tế.

### 4.1. Ví dụ tính tay

Đầu vào `31\times31`, max pooling `K=2,S=2,P=0,D=1`:

\[
L_{out}=
\left\lfloor\frac{31-2}{2}+1\right\rfloor
=\lfloor15.5\rfloor=15.
\]

Kết quả `15\times15`; một hàng và một cột ở rìa không nằm trọn trong cửa sổ không chồng lấn nên không được dùng.

Nếu dùng `K=3,S=2,P=1`:

\[
L_{out}=
\left\lfloor\frac{31+2-3}{2}+1\right\rfloor
=16.
\]

Kết quả `16\times16`. Padding và kernel thay đổi cách cửa sổ bao phủ biên, nên hai phép downsampling cùng stride không nhất thiết cho cùng kích thước.

### 4.2. Padding và ceil mode

Một số pooling hỗ trợ `ceil_mode=True` để tính số cửa sổ bằng phép làm tròn lên, theo quy tắc của framework về cửa sổ cuối bắt đầu trong vùng padding bên phải. Điều này hữu ích với kích thước lẻ, nhưng không đồng nghĩa mọi pixel được bao phủ như nhau.

Với max pooling, padding được xử lý như giá trị rất nhỏ (tương đương âm vô cùng) để không tự trở thành cực đại. Với average pooling, padding có thể tham gia mẫu số hoặc bị loại khỏi phép trung bình tùy `count_include_pad`. Hai lựa chọn có thể tạo kết quả khác nhau ở biên.

### 4.3. Tính shape bằng PyTorch

```python
import torch
import torch.nn as nn

x = torch.randn(2, 64, 31, 31)

pool_a = nn.MaxPool2d(kernel_size=2, stride=2)
pool_b = nn.MaxPool2d(kernel_size=3, stride=2, padding=1)

y_a = pool_a(x)
y_b = pool_b(x)

print(x.shape)    # (2, 64, 31, 31)
print(y_a.shape)  # (2, 64, 15, 15)
print(y_b.shape)  # (2, 64, 16, 16)
```

Nên kiểm tra shape sau từng stage với kích thước ảnh thực tế, gồm cả ảnh có chiều cao/chiều rộng lẻ. Không giả định đầu vào luôn chia hết cho lũy thừa của 2.

## 5. Max pooling

Với cửa sổ `\mathcal W_{h,w}`, max pooling được định nghĩa:

\[
Y_{c,h,w}=\max_{(i,j)\in\mathcal W_{h,w}}X_{c,i,j}.
\]

Phép toán chọn phản hồi lớn nhất trong vùng. Nó thường giữ tín hiệu kích hoạt mạnh, ví dụ bộ lọc phát hiện một cạnh hoặc một mẫu cục bộ, ngay cả khi vị trí chính xác thay đổi bên trong cửa sổ.

### 5.1. Ví dụ tính tay

Cho feature map:

\[
X=
\begin{bmatrix}
1&3&2&0\\
4&6&5&1\\
0&2&8&7\\
3&1&9&4
\end{bmatrix}.
\]

Max pooling với kernel `2\times2`, stride 2 tạo bốn cửa sổ không chồng lấn:

- Trên trái: `\max(1,3,4,6)=6`.
- Trên phải: `\max(2,0,5,1)=5`.
- Dưới trái: `\max(0,2,3,1)=3`.
- Dưới phải: `\max(8,7,9,4)=9`.

Vậy:

\[
Y=
\begin{bmatrix}
6&5\\
3&9
\end{bmatrix}.
\]

Đầu ra ghi nhận cực đại của mỗi vùng nhưng không cho biết đầy đủ bốn giá trị đầu vào trong vùng.

### 5.2. Ưu điểm và giới hạn

**Ưu điểm:**

- Giữ phản hồi mạnh, hữu ích khi dấu hiệu quan trọng chỉ xuất hiện ở một vài vị trí.
- Tạo mức bất biến cục bộ với dịch chuyển nhỏ nếu cực đại vẫn nằm trong cùng cửa sổ.
- Đơn giản, không có tham số học được.
- Giảm kích thước không gian và chi phí của các tầng sau.

**Giới hạn:**

- Bỏ các giá trị không cực đại, có thể làm mất texture, mật độ hoặc thông tin phân bố.
- Cực đại có thể là nhiễu hoặc kích hoạt ngoại lai.
- Không giữ chính xác vị trí cực đại nếu không lưu chỉ số.
- Khi đối tượng nhỏ di chuyển qua ranh giới cửa sổ, output có thể thay đổi đột ngột.
- Nếu cần segmentation hoặc định vị, giảm mẫu lặp nhiều lần có thể xóa đường biên mảnh.

Max pooling không tự động tốt hơn average pooling; lựa chọn phụ thuộc ý nghĩa của activation và nhiệm vụ.

### 5.3. Gradient của max pooling

Trong cửa sổ không có ties, gradient từ đầu ra được truyền về vị trí đầu vào đạt cực đại; các phần tử còn lại nhận gradient bằng 0 từ output đó. Vì vậy max pooling có đường gradient thưa theo từng cửa sổ.

Nếu có nhiều giá trị bằng cực đại, quy tắc phân phối gradient phụ thuộc cách triển khai. PyTorch có thể lưu chỉ số argmax khi yêu cầu `return_indices=True`; backward dùng vị trí cực đại được chọn.

Điều này có thể giúp mạng tập trung cập nhật feature nổi bật, nhưng cũng khiến một số activation trong vùng không nhận gradient từ đường pooling đó.

## 6. Average pooling

Average pooling lấy trung bình các phần tử trong cửa sổ:

\[
Y_{c,h,w}
=\frac{1}{|\mathcal W_{h,w}|}
\sum_{(i,j)\in\mathcal W_{h,w}}X_{c,i,j}.
\]

Với cửa sổ `2\times2` trong ví dụ trước:

\[
Y=
\begin{bmatrix}
(1+3+4+6)/4&(2+0+5+1)/4\\
(0+2+3+1)/4&(8+7+9+4)/4
\end{bmatrix}
=
\begin{bmatrix}
3.5&2\\
1.5&7
\end{bmatrix}.
\]

Average pooling giữ thông tin về mức trung bình/phân bố năng lượng trong vùng, làm mượt biến thiên cục bộ và ít bị chi phối bởi một giá trị cực đại đơn lẻ.

### 6.1. Gradient của average pooling

Nếu một output là trung bình của `K` phần tử hợp lệ, gradient của output được phân phối đều cho các phần tử đó, mỗi phần tử nhận `1/K` lần gradient đầu ra. Khi cửa sổ chồng lấn, gradient từ nhiều output có thể cộng dồn tại một vị trí đầu vào.

Average pooling có thể làm suy giảm phản hồi mạnh nhưng cục bộ, nhất là khi vùng chứa nhiều background. Đối với phát hiện đối tượng nhỏ, việc lấy trung bình toàn cửa sổ có thể làm tín hiệu yếu đi.

### 6.2. Padding và mẫu số

Với `AvgPool2d`, tham số `count_include_pad` quyết định phần padding có được tính vào mẫu số hay không. Ở biên, nếu tính padding vào mẫu số, giá trị trung bình có thể nhỏ hơn; nếu chỉ chia cho số phần tử thực, trung bình phản ánh các pixel hợp lệ.

Tham số `divisor_override` có thể thay đổi mẫu số rõ ràng. Khi so sánh mô hình hoặc tái lập kết quả, cần ghi đủ cấu hình pooling, không chỉ kernel và stride.

## 7. So sánh max pooling và average pooling

| Thuộc tính | Max pooling | Average pooling |
|---|---|---|
| Phép tổng hợp | Cực đại cục bộ | Trung bình cục bộ |
| Giữ lại | Kích hoạt mạnh nhất | Mức tín hiệu tổng quát |
| Nhạy với outlier | Cao hơn | Thấp hơn |
| Gradient | Thường đi về vị trí cực đại | Phân phối cho các phần tử hợp lệ |
| Hiệu ứng | Giữ dấu hiệu nổi bật | Làm mượt/giảm biến thiên |
| Rủi ro | Bỏ chi tiết không cực đại | Làm yếu dấu hiệu nhỏ/cục bộ |
| Ứng dụng thường gặp | Feature hierarchy trong CNN phân loại | Giảm mẫu, pooling cuối, tổng hợp đặc trưng |

Không có quy tắc “max cho ảnh, average cho mọi thứ khác”. Có thể dùng cả hai trong các nhánh khác nhau, nối hoặc cộng feature, rồi để mô hình học cách kết hợp. Khi thêm nhánh cần xem chi phí và tránh tăng độ phức tạp không cần thiết.

### 7.1. Lp pooling và biến thể

**Lp pooling** tổng hợp theo chuẩn Lp:

\[
Y=\left(\frac1K\sum_{i=1}^{K}|x_i|^p\right)^{1/p},
\quad p\ge1.
\]

Với `p=1`, đây là average của trị tuyệt đối; khi `p` tăng, giá trị lớn có ảnh hưởng mạnh hơn; giới hạn `p\to\infty` liên hệ với max của trị tuyệt đối. Lp pooling có thể dùng khi muốn điều chỉnh giữa tổng hợp trung bình và cực đại, nhưng không phải lựa chọn mặc định trong mọi CNN.

**Stochastic pooling** chọn ngẫu nhiên một phần tử trong cửa sổ theo xác suất tỷ lệ với activation đã chuẩn hóa theo quy tắc cụ thể. Đây là một biến thể ít phổ biến hơn max/average pooling trong nhiều pipeline hiện đại.

## 8. Global pooling và adaptive pooling

### 8.1. Global average pooling

Với feature map `F\in\mathbb R^{N\times C\times H\times W}`, global average pooling tính trung bình trên toàn bộ vị trí không gian:

\[
g_{n,c}=\frac1{HW}
\sum_{h=1}^{H}\sum_{w=1}^{W}F_{n,c,h,w}.
\]

Kết quả có shape `(N,C,1,1)` hoặc sau flatten là `(N,C)`. Mỗi kênh còn một giá trị mô tả mức kích hoạt tổng thể của kênh đó.

Global average pooling thường thay thế fully connected layer lớn ở cuối mạng phân loại. Nếu flatten feature map `C\times H\times W` rồi nối linear với `K` lớp, số tham số tuyến tính là `C HWK+K`. Với global average pooling rồi linear, số tham số chỉ là `CK+K`.

Đổi lại, global average pooling loại bỏ hầu hết tọa độ không gian. Nó phù hợp hơn khi cần phân loại toàn ảnh, không phù hợp làm biểu diễn duy nhất nếu cần xuất mask hoặc tọa độ chi tiết.

### 8.2. Global max pooling

Global max pooling lấy giá trị lớn nhất trên H và W của từng kênh. Nó biểu thị liệu feature có kích hoạt mạnh ở **bất kỳ đâu** trong ảnh hay không. So với global average pooling, nó ít nhạy với kích thước vùng kích hoạt nhưng có thể nhạy với outlier.

Có thể thử kết hợp global average và global max:

\[
g=[\operatorname{GAP}(F),\operatorname{GMP}(F)]
\]

rồi dùng linear head. Cách này tăng số đặc trưng đầu vào của head gấp đôi so với GAP riêng, nhưng vẫn không giữ tọa độ chính xác.

### 8.3. Adaptive pooling

Adaptive pooling cho phép yêu cầu kích thước đầu ra cụ thể, bất kể H/W đầu vào. Ví dụ `AdaptiveAvgPool2d((4,4))` luôn tạo feature map `4\times4`.

Khác với pooling kernel/stride cố định, adaptive pooling chia vùng đầu vào thành các bin theo kích thước đầu ra mong muốn. Các vùng có thể có kích thước hơi khác nhau khi đầu vào không chia hết cho số bin.

Adaptive pooling hữu ích khi ảnh đầu vào có nhiều kích thước, khi muốn classifier head nhận shape cố định hoặc muốn giữ bố cục thô `4\times4` thay vì gộp toàn ảnh. Adaptive pooling **không phục hồi chi tiết đã mất**; nó chỉ tổng hợp feature hiện có thành lưới đầu ra quy định.

### 8.4. Spatial pyramid pooling

Spatial pyramid pooling chia feature map thành nhiều mức lưới, ví dụ `1\times1`, `2\times2`, `4\times4`; pooling từng vùng rồi nối vector. Mức thô giữ ngữ cảnh toàn cục, mức mịn giữ bố cục không gian tương đối.

SPP có thể tạo biểu diễn cố định cho feature map đầu vào có kích thước khác nhau. Nhưng khi các bin quá thô, vị trí chính xác vẫn mất; khi có nhiều bin, vector tăng chiều và có thể tăng chi phí head.

## 9. Strided convolution so với pooling

Convolution có stride `S>1` chỉ tính đầu ra tại những vị trí cách nhau S bước. Công thức kích thước đầu ra giống phần 4. Khác với pooling, bộ lọc convolution được học qua backpropagation và có thể kết hợp trộn kênh.

| Tiêu chí | Pooling | Strided convolution |
|---|---|---|
| Tham số học | Không (với max/avg chuẩn) | Có |
| Tổng hợp | Quy tắc max/mean cố định | Bộ lọc học được |
| Trộn kênh | Pooling chuẩn xử lý từng kênh riêng | Có thể trộn kênh |
| Kiểm soát thông tin | Do phép tổng hợp định trước | Mô hình học bộ lọc, nhưng không bảo đảm giữ hết thông tin |
| Chi phí | Thường thấp | Phụ thuộc kernel và số kênh |
| Đặc tính | Đơn giản, ít tham số | Linh hoạt, có thể học phép giảm mẫu theo dữ liệu |

Strided convolution không tự động tốt hơn pooling. Nếu bộ lọc học được không được ràng buộc, nó vẫn có thể bỏ thông tin hoặc tạo aliasing. Pooling có thể là baseline đơn giản, dễ kiểm tra; strided convolution hữu ích khi muốn học cách tổng hợp và trộn kênh.

### 9.1. Kết hợp convolution và pooling

```python
import torch.nn as nn

block = nn.Sequential(
    nn.Conv2d(3, 32, kernel_size=3, padding=1),
    nn.BatchNorm2d(32),
    nn.ReLU(inplace=True),
    nn.MaxPool2d(kernel_size=2, stride=2),
)
```

Convolution giữ H/W do padding 1 và kernel 3; max pooling giảm H/W gần một nửa. Đây là mẫu kiến trúc đơn giản, không phải yêu cầu bắt buộc cho mọi block. Một số kiến trúc dùng convolution stride 2 thay pooling, hoặc giữ độ phân giải cao ở nhiều tầng.

### 9.2. Khi nào chọn phương án nào?

- Dùng **max pooling** khi muốn giữ phản hồi cục bộ mạnh và giảm độ nhạy với vị trí nhỏ trong cửa sổ.
- Dùng **average pooling** khi muốn tổng hợp mức tín hiệu và làm mượt feature.
- Dùng **strided convolution** khi muốn phép giảm mẫu được học và cần trộn kênh.
- Dùng **adaptive/global pooling** khi cần head có kích thước cố định hoặc biểu diễn toàn cục.
- Dùng **anti-aliased downsampling** khi dịch chuyển nhỏ làm kết quả không ổn định và tín hiệu tần số cao gây aliasing.
- Giữ feature map độ phân giải cao hoặc dùng **multi-scale/skip connections** khi cần định vị.

Quyết định cuối cùng phải dựa trên metric và kiểm tra lỗi của tác vụ.

## 10. Aliasing: vì sao giảm mẫu có thể làm sai tín hiệu?

Downsampling không chỉ giảm số phần tử. Nếu lấy mẫu thưa hơn mà không loại bỏ thành phần tần số cao phù hợp, những tín hiệu khác nhau có thể trở thành biểu diễn giống nhau hoặc bị biến dạng. Hiện tượng này gọi là **aliasing**.

### 10.1. Trực giác một chiều

Giả sử tín hiệu có dao động nhanh. Nếu lấy một điểm trong mỗi hai điểm, mẫu mới có thể không còn đủ thông tin để phân biệt tần số cao. Trong xử lý tín hiệu, trước khi giảm sampling rate, ta thường dùng bộ lọc thông thấp để hạn chế thành phần vượt quá tần số Nyquist của lưới lấy mẫu mới.

Khi downsample hệ số `s`, tần số lấy mẫu giảm còn `1/s` so với ban đầu; giới hạn Nyquist mới giảm tương ứng. Những thành phần tần số cao cần được loại bỏ/giảm trước khi lấy mẫu thưa để hạn chế aliasing.

### 10.2. Pooling không đồng nghĩa với anti-aliasing

- **Max pooling** giữ cực đại trong cửa sổ, không phải bộ lọc thông thấp tuyến tính chuẩn.
- **Average pooling** là phép trung bình cục bộ, có tác dụng làm mượt trong một số điều kiện, nhưng không bảo đảm đáp ứng lọc thông thấp lý tưởng hoặc loại hết aliasing.
- **Strided convolution** có thể học bộ lọc giảm tần số cao, nhưng loss huấn luyện không bảo đảm bộ lọc học được có đặc tính anti-aliasing tốt.
- **Blur pooling** thường lọc thông thấp trước rồi mới lấy mẫu thưa.

Vì vậy không nên nói “có max pooling là đã chống aliasing”.

### 10.3. Anti-aliased downsampling

Một pipeline đơn giản:

\[
X \xrightarrow{\text{low-pass filter}} \bar X
\xrightarrow{\text{decimation}} Y.
\]

Bộ lọc làm giảm thành phần tần số cao trước khi giữ lại một vị trí trong mỗi vài vị trí. Có thể dùng Gaussian hoặc kernel blur cố định, depthwise theo từng kênh, rồi stride 2.

Điều này có thể làm dự đoán ổn định hơn trước dịch chuyển nhỏ, nhưng cũng làm mờ chi tiết mảnh. Bộ lọc quá mạnh có thể xóa đúng tín hiệu mà tác vụ cần phát hiện. Chọn kernel và mức blur bằng validation, đặc biệt với đối tượng nhỏ hoặc đường biên.

## 11. Giữ thông tin không gian: invariance và equivariance

### 11.1. Translation equivariance của convolution

Một phép biến đổi `T_\delta` dịch ảnh theo vector `\delta`. Convolution lý tưởng trên miền vô hạn hoặc với điều kiện biên phù hợp có tính **translation equivariance**:

\[
f(T_\delta x)\approx T_\delta f(x).
\]

Nghĩa là khi đầu vào dịch chuyển, feature map cũng dịch chuyển tương ứng. Trong ảnh hữu hạn, padding và biên có thể làm quan hệ này không chính xác tuyệt đối.

### 11.2. Invariance là mục tiêu khác

**Translation invariance** nghĩa là biểu diễn/kết quả ít thay đổi khi đầu vào dịch chuyển:

\[
g(T_\delta x)\approx g(x).
\]

Pooling và global aggregation có thể tạo mức bất biến cục bộ hoặc toàn cục. Với phân loại ảnh, nếu một con mèo dịch chuyển vài pixel mà nhãn vẫn là mèo, mức bất biến này hữu ích.

Nhưng với segmentation, nếu con mèo dịch sang phải, mask dự đoán cũng cần dịch sang phải. Một mô hình hoàn toàn bất biến với vị trí sẽ không giữ thông tin cần thiết. Tác vụ định vị cần **equivariance và tọa độ**, không chỉ invariance.

### 11.3. Pooling tạo bất biến không hoàn hảo

Max pooling có thể cho cùng giá trị nếu cực đại dịch chuyển bên trong cùng cửa sổ. Nhưng khi tín hiệu qua ranh giới cửa sổ, output có thể chuyển sang ô khác. Stride lớn còn làm vị trí lấy mẫu phụ thuộc pha dịch chuyển (sampling phase).

Vì vậy pooling tạo một mức ổn định cục bộ, không bảo đảm bất biến với mọi dịch chuyển. Anti-aliasing có thể giảm độ nhạy pha, nhưng không biến mô hình thành bất biến hoàn toàn.

### 11.4. Cân bằng theo tác vụ

| Tác vụ | Thông tin cần ưu tiên | Hàm ý cho downsampling |
|---|---|---|
| Phân loại toàn ảnh | Ngữ nghĩa và ngữ cảnh tổng thể | Có thể giảm mạnh hơn ở tầng sâu, dùng global pooling |
| Detection | Vị trí và kích thước hộp | Giữ feature đa tỷ lệ, stride phù hợp |
| Segmentation | Ranh giới và vị trí pixel | Dùng encoder–decoder, skip, high-resolution features |
| Pose/keypoint | Vị trí điểm chính xác | Giữ độ phân giải hoặc dùng heatmap đa tỷ lệ |
| OCR/chữ nhỏ | Nét và cấu trúc ký tự | Tránh pooling quá sớm, giữ chiều cao đủ lớn |
| Ảnh y tế | Chi tiết nhỏ và vùng bất thường | Đánh giá độ nhạy với lesion nhỏ, giữ nhánh độ phân giải cao |
| Âm thanh dạng spectrogram | Sự kiện theo thời gian/tần số | Giảm mẫu có kiểm soát riêng theo hai trục |
| Chuỗi thời gian | Thứ tự, thời điểm sự kiện | Không pooling làm mất event duration/temporal order |
| Đồ thị | Quan hệ node/edge và cấu trúc cục bộ | Pooling đồ thị phải bảo toàn hoặc biểu diễn cấu trúc phù hợp |

## 12. Kiến trúc giữ chi tiết: skip connections và multi-scale

### 12.1. Encoder–decoder và U-Net

U-Net dùng encoder để trích đặc trưng và giảm độ phân giải; decoder tăng kích thước trở lại. Các skip connections nối feature map độ phân giải cao từ encoder với feature map được upsample ở decoder.

```mermaid
flowchart TD
    A["Input: H × W"] --> B["Encoder stage 1"]
    B --> C["Downsample: H/2 × W/2"]
    C --> D["Encoder stage 2"]
    D --> E["Downsample: H/4 × W/4"]
    E --> F["Bottleneck"]
    F --> G["Upsample"]
    G --> H["Fuse skip from stage 2"]
    H --> I["Decoder stage 2"]
    I --> J["Upsample"]
    J --> K["Fuse skip from stage 1"]
    K --> L["Decoder stage 1"]
    L --> M["Dense prediction: H × W"]
    D -. "skip" .-> H
    B -. "skip" .-> K
```

Skip connection mang đặc trưng không gian nông sang decoder, giúp khôi phục ranh giới và chi tiết mà bottleneck độ phân giải thấp không còn giữ đầy đủ. Decoder kết hợp ngữ cảnh sâu với chi tiết cục bộ.

Một ví dụ ghép feature trong PyTorch:

```python
import torch
import torch.nn.functional as F

# encoder_skip: (N, C1, H, W)
# decoder_low:  (N, C2, H/2, W/2)
up = F.interpolate(
    decoder_low,
    size=encoder_skip.shape[-2:],
    mode="bilinear",
    align_corners=False,
)
fused = torch.cat([up, encoder_skip], dim=1)
```

Hai tensor phải cùng N, H, W để concat theo kênh. Trong kiến trúc thật, có thể dùng convolution sau concat để trộn đặc trưng và kiểm soát số kênh. Nếu dùng phép cộng thay concat, số kênh và ý nghĩa feature phải tương thích.

### 12.2. Feature Pyramid Network (FPN)

FPN kết hợp feature ở nhiều mức độ phân giải. Feature sâu có ngữ nghĩa mạnh nhưng độ phân giải thấp; feature nông có độ phân giải cao nhưng ngữ nghĩa đơn giản hơn. FPN dùng nhánh top-down và lateral connections để hợp nhất hai loại thông tin.

FPN hữu ích cho detection nhiều kích thước đối tượng: vật thể lớn và nhỏ có thể được xử lý ở các mức feature khác nhau. Khi đánh giá, nên báo AP theo kích thước đối tượng (small/medium/large) nếu benchmark hỗ trợ, vì downsampling quá mạnh thường ảnh hưởng vật thể nhỏ trước.

### 12.3. Dilated convolution

Dilated convolution tăng khoảng cách giữa các phần tử kernel, mở rộng receptive field mà không giảm H/W. Với kernel 3 và dilation 2, các điểm kernel cách nhau hai vị trí. Công thức kernel hiệu dụng:

\[
K_{\mathrm{eff}}=D(K-1)+1.
\]

Ví dụ `K=3,D=2` cho `K_{\mathrm{eff}}=5`. Phép này có thể giữ độ phân giải cho segmentation hoặc dense prediction, nhưng dùng dilation lớn/lặp không phù hợp có thể tạo gridding artifacts; cần kiểm tra pattern lấy mẫu và chất lượng ranh giới.

### 12.4. Giữ nhiều độ phân giải song song

Một số kiến trúc như HRNet duy trì nhánh feature map ở nhiều độ phân giải và trao đổi thông tin giữa chúng. Điều này giảm sự phụ thuộc vào việc chỉ giữ một bottleneck rất nhỏ. Đổi lại, bộ nhớ và phép tính cao hơn.

Nguyên tắc chung: nếu target đòi hỏi vị trí, hãy thiết kế đường truyền mang thông tin vị trí tới head dự đoán; không kỳ vọng một phép upsample ở cuối mạng có thể tái tạo chi tiết đã bị xóa hoàn toàn.

## 13. Pooling theo vùng và tọa độ

### 13.1. ROI Pooling và ROI Align

Trong object detection, ta có thể cần trích feature cho từng vùng đề xuất (Region of Interest, ROI). ROI pooling chia mỗi vùng thành lưới cố định, ví dụ `7\times7`, rồi pooling từng bin để tạo tensor có kích thước cố định.

ROI Align cải thiện việc căn chỉnh bằng cách lấy mẫu nội suy tại vị trí fractional, tránh lượng tử hóa tọa độ quá sớm như các biến thể ROI pooling cũ. Điều này đặc biệt quan trọng khi cần định vị chính xác và dự đoán mask.

Các phép này tổng hợp **trong vùng được chọn**, không tương đương global pooling trên toàn ảnh. Chất lượng phụ thuộc proposal/bounding box và cách mapping tọa độ từ ảnh sang feature map.

### 13.2. Spatial pyramid và tọa độ tuyệt đối

Spatial pyramid giữ bố cục thô qua nhiều bin. Nếu tác vụ phụ thuộc vị trí tuyệt đối, có thể thêm coordinate channels hoặc positional encoding vào feature. Ví dụ hai đối tượng cùng hình dạng nhưng xuất hiện ở vị trí khác nhau có thể mang ý nghĩa khác trong ảnh vệ tinh hoặc ảnh giao diện.

Thêm tọa độ giúp mô hình sử dụng thông tin vị trí nhưng cũng có thể làm mô hình phụ thuộc vào bố cục cố định. Cần kiểm tra khi ảnh bị crop, resize, xoay hoặc chuyển sang domain khác.

## 14. Thực hành PyTorch: các phép pooling thường dùng

### 14.1. MaxPool2d và AvgPool2d

```python
import torch
import torch.nn as nn

x = torch.tensor(
    [[[[1., 3., 2., 0.],
       [4., 6., 5., 1.],
       [0., 2., 8., 7.],
       [3., 1., 9., 4.]]]]
)

max_pool = nn.MaxPool2d(kernel_size=2, stride=2)
avg_pool = nn.AvgPool2d(kernel_size=2, stride=2)

print(max_pool(x))
# tensor([[[[6., 5.],
#           [3., 9.]]]])

print(avg_pool(x))
# tensor([[[[3.5000, 2.0000],
#           [1.5000, 7.0000]]]])
```

Ví dụ dùng batch size 1, channel 1. Với ảnh thật, shape thường là `(N,C,H,W)`; pooling chuẩn áp dụng độc lập theo từng kênh và không trộn kênh.

### 14.2. Overlapping pooling

Nếu stride nhỏ hơn kernel, các cửa sổ chồng lấn. Ví dụ kernel 3, stride 2: một số pixel có thể đóng góp vào nhiều output. Overlapping pooling thay đổi độ bao phủ và gradient, đôi khi giảm tính phụ thuộc cứng vào ranh giới cửa sổ nhưng tăng tính phụ thuộc giữa output lân cận.

```python
pool = nn.MaxPool2d(
    kernel_size=3,
    stride=2,
    padding=1,
)
x = torch.randn(4, 32, 31, 31)
y = pool(x)
print(y.shape)  # (4, 32, 16, 16)
```

### 14.3. Adaptive và global pooling

```python
import torch.nn as nn

feature = torch.randn(8, 128, 15, 19)

global_avg = nn.AdaptiveAvgPool2d((1, 1))
grid_avg = nn.AdaptiveAvgPool2d((4, 4))
global_max = nn.AdaptiveMaxPool2d((1, 1))

a = global_avg(feature).flatten(1)
b = grid_avg(feature).flatten(1)
c = global_max(feature).flatten(1)

print(a.shape)  # (8, 128)
print(b.shape)  # (8, 2048)
print(c.shape)  # (8, 128)
```

GAP tạo một vector cho mỗi ảnh; adaptive 4×4 giữ lưới không gian thô gồm 16 bin mỗi kênh. Dùng grid lớn hơn giúp giữ bố cục nhiều hơn nhưng tăng chiều vector và có thể làm head nhạy hơn với vị trí.

### 14.4. MaxUnpool2d và giới hạn phục hồi

Có thể yêu cầu MaxPool trả về indices rồi dùng MaxUnpool để đặt các cực đại về vị trí cũ:

```python
import torch
import torch.nn as nn

x = torch.randn(2, 8, 16, 16)
pool = nn.MaxPool2d(2, stride=2, return_indices=True)
unpool = nn.MaxUnpool2d(2, stride=2)

pooled, indices = pool(x)
restored_sparse = unpool(
    pooled, indices, output_size=x.shape
)

print(pooled.shape)          # (2, 8, 8, 8)
print(restored_sparse.shape) # (2, 8, 16, 16)
```

Tensor sau unpool có kích thước gốc nhưng **không phải tensor ban đầu**: chỉ các vị trí cực đại được đặt lại; các vị trí khác thường là 0. MaxUnpool không đảo ngược max pooling vì các giá trị không cực đại đã mất. Trong một số kiến trúc, indices hỗ trợ định vị vị trí kích hoạt; decoder vẫn cần học cách tái tạo biểu diễn.

## 15. Anti-aliasing bằng blur pooling

### 15.1. Bộ lọc blur đơn giản

Một kernel 2D thường dùng có thể được tạo từ tích ngoài của vector `[1,2,1]`:

\[
K=\frac1{16}
\begin{bmatrix}
1&2&1\\
2&4&2\\
1&2&1
\end{bmatrix}.
\]

Kernel này là một bộ lọc thông thấp đơn giản. Ta áp dụng depthwise convolution (mỗi kênh lọc riêng), sau đó lấy mẫu với stride 2.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class BlurPool2d(nn.Module):
    def __init__(self, channels):
        super().__init__()
        one_d = torch.tensor([1., 2., 1.])
        kernel_2d = torch.outer(one_d, one_d) / 16.0
        kernel = kernel_2d.view(1, 1, 3, 3)
        kernel = kernel.repeat(channels, 1, 1, 1)

        self.channels = channels
        self.register_buffer("kernel", kernel)

    def forward(self, x):
        if x.ndim != 4 or x.shape[1] != self.channels:
            raise ValueError("Input phải có shape (N,C,H,W)")
        kernel = self.kernel.to(dtype=x.dtype)
        return F.conv2d(
            x,
            kernel,
            stride=2,
            padding=1,
            groups=self.channels,
        )


x = torch.randn(2, 32, 31, 31)
blur_pool = BlurPool2d(channels=32)
y = blur_pool(x)
print(y.shape)  # (2, 32, 16, 16)
```

Đây là minh họa anti-aliased downsampling, không phải một module tối ưu cho mọi môi trường mixed precision hay mọi kích thước kernel. Khi dùng trong mô hình thực, cần kiểm tra dtype/device, padding, hiệu năng và so sánh chất lượng với pooling/strided convolution chuẩn.

### 15.2. Tại sao blur trước khi lấy mẫu?

Bộ lọc làm giảm thành phần tần số cao trước khi stride 2 bỏ bớt vị trí. Điều này có thể làm feature ổn định hơn trước một số dịch chuyển nhỏ. Tuy nhiên, blur cũng làm suy giảm cạnh rất mảnh và chi tiết nhỏ. Nếu lớp cần nhận biết một vạch mảnh hoặc một tổn thương nhỏ, anti-aliasing quá mạnh có thể làm mất tín hiệu.

Hãy xem anti-aliasing là một lựa chọn thiết kế cần đo lường: so sánh cùng kiến trúc và ngân sách, theo dõi cả metric tổng thể lẫn hiệu năng trên nhóm đối tượng nhỏ.

## 16. Thí nghiệm nhỏ: độ nhạy với dịch chuyển một pixel

Thí nghiệm sau không đánh giá độ chính xác phân loại. Nó chỉ đo **mức thay đổi của feature sau downsampling** khi đầu vào được dịch chuyển một pixel. Đây là phép chẩn đoán minh họa; độ nhạy thấp hơn không tự động đồng nghĩa mô hình tốt hơn.

```python
import torch
import torch.nn.functional as F

torch.manual_seed(7)
x = torch.randn(1, 1, 64, 64)

# Dịch ảnh sang phải một pixel, padding zero ở biên.
x_shift = F.pad(x[..., :-1], (1, 0, 0, 0))

max_pool = F.max_pool2d(x, kernel_size=2, stride=2)
max_shift = F.max_pool2d(x_shift, kernel_size=2, stride=2)

avg_pool = F.avg_pool2d(x, kernel_size=2, stride=2)
avg_shift = F.avg_pool2d(x_shift, kernel_size=2, stride=2)

blur_pool = BlurPool2d(channels=1)
blur = blur_pool(x)
blur_shift = blur_pool(x_shift)

def mean_abs_difference(a, b):
    return (a - b).abs().mean().item()

print("max pooling:", mean_abs_difference(max_pool, max_shift))
print("avg pooling:", mean_abs_difference(avg_pool, avg_shift))
print("blur pooling:", mean_abs_difference(blur, blur_shift))
```

Để diễn giải đúng:

- Cùng một ảnh gốc được dùng cho cả ba phép biến đổi.
- Dịch một pixel có thể làm thay đổi pha lấy mẫu và vùng cửa sổ pooling.
- Blur pooling có thể giảm một số biến thiên do tần số cao, nhưng kết quả phụ thuộc ảnh, kernel và cách padding.
- Zero padding tạo thay đổi ở biên; khi đánh giá mô hình thật, nên dùng transform dịch chuyển có quy tắc nhất quán và đo trên nhiều ảnh.
- Không dùng một số đo chênh lệch feature duy nhất để thay thế accuracy, mIoU, AP hoặc metric tác vụ.

Một thí nghiệm đầy đủ hơn cần lặp nhiều dịch chuyển, nhiều ảnh và nhiều seed; đồng thời đo chất lượng trên tập validation gốc và tập validation có dịch chuyển được tạo theo protocol định trước.

## 17. Chọn downsampling theo tác vụ

| Tác vụ | Rủi ro khi giảm mẫu quá mạnh | Thiết kế nên cân nhắc |
|---|---|---|
| Phân loại ảnh toàn cục | Mất chi tiết nhỏ nhưng ngữ nghĩa tổng thể vẫn còn | Pooling theo stage, GAP ở head, kiểm tra lớp hiếm |
| Detection vật thể nhỏ | Feature stride lớn làm vật thể chỉ còn vài ô hoặc biến mất | FPN, feature mức cao, giảm stride đầu mạng, multi-scale training |
| Segmentation | Mất biên, vị trí pixel và cấu trúc mảnh | U-Net/decoder, skip connections, high-resolution features |
| Pose/keypoint | Heatmap quá thô làm sai tọa độ | Giữ độ phân giải, decoder và quy tắc upsampling |
| OCR | Nét chữ bị gộp hoặc mất khi pooling | Downsample ít theo chiều cao, kiểm tra ký tự nhỏ |
| Ảnh y tế | Tổn thương nhỏ bị trung bình hóa hoặc bị bỏ qua | Nhánh độ phân giải cao, patch/crop, đánh giá sensitivity theo kích thước |
| Spectrogram âm thanh | Sự kiện ngắn bị xóa theo trục thời gian | Stride riêng từng trục, temporal pooling có kiểm soát |
| Chuỗi thời gian | Mất thứ tự hoặc thời điểm sự kiện | Pooling theo cửa sổ có mask, giữ timestamp/position |
| Đồ thị | Pooling làm mất node/edge quan trọng | Graph coarsening có cấu trúc, giữ mapping/cluster assignment |

### 17.1. Downsampling không gian hai trục không nhất thiết bằng nhau

Với spectrogram hoặc feature map có ý nghĩa khác nhau theo H và W, có thể giảm một trục nhiều hơn trục kia. Ví dụ spectrogram có chiều thời gian cần giữ độ phân giải để phát hiện onset ngắn, trong khi chiều tần số có thể được giảm khác mức.

Trong CNN xử lý văn bản dạng ảnh hoặc OCR, chiều cao/chiều rộng cũng có thể có vai trò khác nhau. Dùng kernel/stride không vuông hoặc pooling theo một trục giúp giữ độ phân giải cần thiết. Không mặc định mọi dữ liệu dạng 2D đều có cùng ý nghĩa trên hai trục.

### 17.2. Chọn điểm giảm mẫu trong kiến trúc

Một quy tắc thiết kế hữu ích:

1. Xác định kích thước nhỏ nhất của chi tiết cần nhận biết.
2. Ước lượng chi tiết đó sẽ chiếm bao nhiêu vị trí sau từng lần stride/pooling.
3. Tránh giảm tới mức chi tiết nhỏ biến mất trước khi tầng sâu có thể trích đặc trưng.
4. Nếu cần ngữ cảnh lớn và định vị chính xác, dùng đường đa tỷ lệ hoặc skip connection.
5. Đánh giá riêng theo kích thước đối tượng, không chỉ metric trung bình.

Ví dụ nếu một vật thể rộng 8 pixel trong ảnh đầu vào, hai lần downsample hệ số 2 làm bề rộng biểu diễn còn xấp xỉ 2 vị trí. Nếu tiếp tục giảm nhiều lần, tín hiệu có thể không đủ để định vị. Đây là phép ước lượng trực giác; receptive field, bộ lọc và alignment thực tế còn ảnh hưởng.

## 18. Lỗi thường gặp và cách kiểm tra

| Lỗi/hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tensor decoder không concat được với skip | H/W lệch do input lẻ, padding hoặc ceil mode | Upsample theo `size=skip.shape[-2:]`, kiểm tra từng stage |
| Mất vật thể nhỏ | Downsampling quá sớm hoặc stride quá lớn | Giảm stride, giữ high-resolution branch, đánh giá theo object size |
| Segmentation biên thô | Bottleneck quá nhỏ, thiếu skip hoặc upsampling không phù hợp | Decoder đa tỷ lệ, skip, kiểm tra mIoU biên |
| Output pooling khác shape dự kiến | Công thức floor/ceil, padding, dilation hoặc stride | Tính shape và in tensor thực |
| Average pooling ở biên lệch giá trị | `count_include_pad` hoặc divisor khác nhau | Chọn và ghi rõ quy tắc mẫu số |
| MaxUnpool không khôi phục ảnh gốc | Max pooling đã bỏ giá trị không cực đại | Hiểu unpool là scatter sparse; cần decoder học |
| Dịch chuyển một pixel làm output đổi mạnh | Sampling phase/aliasing/ranh giới cửa sổ | Thử anti-aliasing, overlap hoặc augmentation shift |
| BlurPool làm mất cạnh mảnh | Lọc quá mạnh | Thử kernel nhẹ hơn, giảm số lần blur, đánh giá chi tiết nhỏ |
| Strided conv không ổn định | Bộ lọc học được không chống aliasing hoặc LR chưa phù hợp | Kiểm tra filter/feature, thử low-pass trước stride |
| Global pooling giảm chất lượng định vị | Gộp mất tọa độ không gian | Dùng head dense, ROI hoặc multi-scale feature |
| Bộ nhớ vẫn lớn dù đã pooling | Downsampling đặt quá muộn hoặc số kênh tăng nhanh | Kiểm tra memory profile và điểm giảm mẫu |
| Kích thước ảnh train/test khác gây lỗi head | Flatten phụ thuộc H/W | Adaptive pooling hoặc thiết kế input shape rõ ràng |

### 18.1. Checklist debug shape

Trước khi huấn luyện lâu, in shape ở từng stage:

```python
def inspect_shapes(model, x):
    model.eval()
    with torch.inference_mode():
        for name, layer in model.named_children():
            x = layer(x)
            print(name, tuple(x.shape))
    return x
```

Hàm này chỉ phù hợp mô hình mà các child layer có thể gọi tuần tự; với nhánh skip hoặc forward phức tạp, nên thêm hook hoặc in shape tại các điểm nối trong `forward`. Không giả định mọi model là `nn.Sequential`.

## 19. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Tính kích thước output

Feature map đầu vào có shape `(N,32,28,28)`. Tính H/W đầu ra khi dùng:

a. MaxPool2d(kernel_size=2, stride=2).  
b. MaxPool2d(kernel_size=3, stride=2, padding=1).  
c. AvgPool2d(kernel_size=3, stride=1, padding=1).

<details>
<summary>Đáp án bài 1</summary>

a. `\lfloor(28-2)/2+1\rfloor=14`, output `(N,32,14,14)`.  
b. `\lfloor(28+2-3)/2+1\rfloor=14`, output `(N,32,14,14)`.  
c. `\lfloor(28+2-3)/1+1\rfloor=28`, output `(N,32,28,28)`.  
Pooling chuẩn giữ nguyên số kênh 32.

</details>

### Bài 2 — Max và average pooling

Cho ma trận `2\times2`:

\[
\begin{bmatrix}2&4\\6&8\end{bmatrix}.
\]

Tính max pooling và average pooling với một cửa sổ bao trọn ma trận. Mỗi phép giữ lại loại thông tin nào?

<details>
<summary>Đáp án bài 2</summary>

Max pooling = 8; average pooling = `(2+4+6+8)/4=5`. Max giữ phản hồi mạnh nhất, average giữ mức trung bình của cả vùng. Cả hai đều không giữ nguyên bốn giá trị và tọa độ riêng của từng giá trị.

</details>

### Bài 3 — Gradient của pooling

Một cửa sổ có bốn giá trị phân biệt. Nếu gradient từ output max pooling là 2, gradient truyền về các input như thế nào? Nếu là average pooling thì sao?

<details>
<summary>Đáp án bài 3</summary>

Max pooling truyền gradient 2 về phần tử đạt cực đại và 0 về ba phần tử còn lại (giả sử không có tie). Average pooling phân phối đều: mỗi input nhận `2/4=0.5`. Với cửa sổ chồng lấn, gradient có thể cộng dồn từ nhiều output.

</details>

### Bài 4 — Tại sao global average pooling không phù hợp làm output duy nhất cho segmentation?

<details>
<summary>Đáp án bài 4</summary>

GAP gộp H và W thành một giá trị mỗi kênh, loại bỏ tọa độ không gian. Segmentation cần dự đoán lớp tại từng pixel hoặc vị trí. Cần giữ feature map có độ phân giải, decoder/upsampling và thường dùng skip hoặc multi-scale features.

</details>

### Bài 5 — Aliasing

Một feature map có mẫu checkerboard tần số cao. Ta lấy một vị trí trong mỗi 2×2 vùng mà không lọc trước. Vì sao output có thể biến đổi mạnh khi dịch input một pixel? Nêu vai trò của blur pooling.

<details>
<summary>Đáp án bài 5</summary>

Dịch một pixel làm thay đổi pha lấy mẫu: các vị trí được giữ có thể rơi vào phần sáng/tối khác nhau của checkerboard, tạo output khác dù nội dung chỉ dịch nhỏ. Blur pooling giảm thành phần tần số cao trước khi decimation, nhờ đó có thể giảm độ nhạy pha. Blur quá mạnh vẫn có thể xóa chi tiết nhỏ.

</details>

### Bài 6 — Chọn pooling theo tác vụ

Một CNN phân loại ảnh toàn cảnh và một CNN phân đoạn đường biên mảnh. Vì sao hai mô hình có thể cần chiến lược downsampling khác nhau?

<details>
<summary>Đáp án bài 6</summary>

Phân loại toàn ảnh chủ yếu cần ngữ nghĩa tổng thể nên có thể giảm độ phân giải nhiều hơn và dùng global pooling. Segmentation cần tọa độ và biên pixel nên phải giữ feature độ phân giải cao, dùng decoder/skip hoặc multi-scale. Cần kiểm tra metric và kích thước chi tiết nhỏ.

</details>

### Bài 7 — Strided convolution hay max pooling?

Nêu hai khác biệt quan trọng giữa convolution stride 2 và max pooling stride 2. Có thể kết luận convolution stride 2 luôn tốt hơn không?

<details>
<summary>Đáp án bài 7</summary>

Convolution stride 2 có kernel học được và có thể trộn kênh; max pooling dùng phép cực đại cố định, thường không có tham số và xử lý từng kênh độc lập. Không thể kết luận convolution luôn tốt hơn: bộ lọc có thể học không phù hợp hoặc gây aliasing; pooling có thể đơn giản, ít tham số. Cần ablation trong cùng protocol.

</details>

### Bài 8 — Skip connection

Encoder có feature `(N,64,32,32)`; decoder feature sau upsample có `(N,128,31,31)`. Vì sao concat lỗi? Nêu cách sửa an toàn.

<details>
<summary>Đáp án bài 8</summary>

Concat theo chiều kênh yêu cầu các chiều khác, đặc biệt H/W, bằng nhau. H/W đang là 32×32 và 31×31. Có thể nội suy decoder theo `size=skip.shape[-2:]` để thành 32×32, hoặc sửa quy tắc padding/downsampling để alignment nhất quán. Không crop/pad tùy tiện nếu chưa kiểm tra tọa độ và biên.

</details>

### Bài 9 — Chọn mức pooling cho vật thể nhỏ

Một vật thể rộng 6 pixel trong ảnh đầu vào 128×128. Sau ba lần downsample hệ số 2, kích thước xấp xỉ còn bao nhiêu vị trí? Vì sao cần thận trọng?

<details>
<summary>Đáp án bài 9</summary>

`6/2^3=0.75` vị trí theo ước lượng liên tục, tức vật thể có thể chỉ còn khoảng một ô hoặc ít hơn trên feature map. Chi tiết có nguy cơ biến mất hoặc không đủ thông tin định vị. Cần xem filter, alignment và feature thực tế; cân nhắc giảm ít hơn, giữ nhánh độ phân giải cao hoặc FPN.

</details>

### Bài 10 — Thiết kế phép so sánh

Hãy đề xuất một thí nghiệm so sánh MaxPool2d, AvgPool2d và BlurPool2d cho một tác vụ phân loại ảnh có vật thể nhỏ. Nêu ít nhất bốn yếu tố cần giữ cố định và hai metric cần báo.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Giữ cố định split, backbone ngoài phép downsampling được thay, trạng thái khởi tạo theo seed, optimizer/lịch LR, batch size, số bước và augmentation. Dùng cùng ngân sách tuning hoặc ghi rõ ablation cố định hyperparameter. Báo metric chính như accuracy/macro-F1 hoặc mAP tùy tác vụ, thêm metric theo kích thước vật thể nhỏ và chi phí latency/memory. Có thể đánh giá độ bền với dịch chuyển nhỏ trên validation riêng, nhưng không chọn cấu hình theo test.

</details>

## 20. Checklist trước khi chọn pooling/downsampling

- [ ] Đã xác định target là phân loại toàn cục hay cần định vị/dự đoán dense.
- [ ] Đã xác định kích thước nhỏ nhất của chi tiết quan trọng.
- [ ] Đã tính output H/W qua từng stage, kể cả input có kích thước lẻ.
- [ ] Đã ghi kernel, stride, padding, dilation, ceil mode và quy tắc average divisor.
- [ ] Đã so sánh max, average, adaptive pooling hoặc strided convolution theo mục tiêu.
- [ ] Đã cân nhắc aliasing và anti-aliasing khi giảm mẫu.
- [ ] Nếu cần ranh giới/vị trí, có đường giữ high-resolution features hoặc skip connection.
- [ ] Nếu dùng global pooling, đã xác nhận mất tọa độ không ảnh hưởng target.
- [ ] Đã kiểm tra feature map/ảnh sau downsampling và trường hợp đối tượng nhỏ.
- [ ] Đã đo metric trên validation và đánh giá test độc lập.
- [ ] Đã đo chi phí bộ nhớ/tốc độ nếu đây là ràng buộc triển khai.
- [ ] Đã ghi rõ giao thức và cấu hình để so sánh có thể tái lập.

## 21. Ghi nhớ cốt lõi

**Pooling và downsampling là quyết định về thông tin, không chỉ là cách giảm số pixel.** Max pooling giữ phản hồi nổi bật; average pooling tổng hợp mức tín hiệu; global/adaptive pooling tạo biểu diễn kích thước cố định; strided convolution học phép giảm mẫu; anti-aliasing lọc bớt thành phần tần số cao trước khi lấy mẫu thưa. Mỗi lựa chọn thay đổi receptive field, chi phí, độ nhạy dịch chuyển và lượng thông tin không gian còn lại.

Với **AI_DEEP_LEARNING**, hãy chọn mức giảm mẫu theo yêu cầu của tác vụ: phân loại toàn ảnh có thể ưu tiên biểu diễn ngữ nghĩa gọn, còn segmentation, detection, pose, OCR và phát hiện chi tiết nhỏ cần giữ vị trí qua feature map độ phân giải cao, skip connections hoặc kiến trúc đa tỷ lệ. Kiểm tra shape, biên, aliasing và hiệu năng theo nhóm đối tượng trên thực nghiệm sẽ giúp mạng giảm chi phí mà vẫn giữ được thông tin cần cho dự đoán.
