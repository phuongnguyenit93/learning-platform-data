# Mô hình không gian trạng thái (SSM) và cách Mamba chọn lọc thông tin đầu vào để cập nhật trạng thái

Trong module **AI_DEEP_LEARNING**, mạng nơ-ron được thiết kế, huấn luyện và đánh giá cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị. Với dữ liệu tuần tự, mô hình phải tổng hợp thông tin từ các bước trước để dự đoán bước hiện tại hoặc tương lai. Khi chuỗi dài, thách thức là giữ thông tin quan trọng, loại bỏ tín hiệu không còn hữu ích và tính toán hiệu quả theo chiều dài chuỗi.

**State Space Model (SSM)** mô tả một hệ thống tuần tự thông qua trạng thái ẩn được cập nhật theo đầu vào. **Mamba** đưa tính chọn lọc vào SSM: các tham số điều khiển việc ghi, giữ và đọc trạng thái được tạo phụ thuộc vào nội dung đầu vào tại từng bước. Nhờ vậy, mô hình có thể học cách giữ thông tin liên quan, giảm ảnh hưởng của token không quan trọng và xử lý chuỗi với chi phí tăng tuyến tính theo chiều dài trong cấu hình chuẩn.

Bài học thuộc chương **Mạng tuần tự** giải thích nền tảng SSM liên tục và rời rạc, vai trò của ma trận trạng thái/đầu vào/đầu ra, cách Mamba tạo tham số chọn lọc, cấu trúc một Mamba block và thuật toán selective scan. Ta cũng so sánh với self-attention, phân tích ưu nhược điểm, thực hành một SSM chéo hóa đơn giản bằng PyTorch và thiết kế thí nghiệm đánh giá trên chuỗi dài.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích trạng thái ẩn trong mô hình tuần tự và lý do cần cơ chế lưu thông tin qua nhiều bước.
2. Viết phương trình SSM liên tục và giải thích vai trò của các ma trận A, B, C, D.
3. Chuyển SSM liên tục thành dạng rời rạc bằng bước thời gian Δ.
4. Phân biệt SSM tuyến tính bất biến theo thời gian với SSM có tham số phụ thuộc đầu vào.
5. Giải thích cách Mamba tạo Δ, B và C từ nội dung từng token để điều khiển cập nhật trạng thái.
6. Phân tích vai trò của causal convolution, gating, skip parameter và selective scan trong Mamba block.
7. Hiểu vì sao recurrence có thể được tính bằng parallel scan nhờ phép kết hợp có tính kết hợp.
8. So sánh chi phí, bộ nhớ và khả năng truy xuất thông tin của Mamba với Transformer self-attention.
9. Cài đặt một SSM chéo hóa đơn giản và một selective recurrence tham khảo bằng PyTorch.
10. Thiết kế thí nghiệm đánh giá khả năng ghi nhớ, chọn lọc thông tin và mở rộng theo chiều dài chuỗi.

## 2. Bài toán tuần tự và trạng thái ẩn

Với chuỗi đầu vào:

\[
u_1,u_2,\ldots,u_L,
\]

mô hình tạo biểu diễn hoặc đầu ra tại từng bước:

\[
y_1,y_2,\ldots,y_L.
\]

Một mô hình tuần tự cần sử dụng thông tin từ quá khứ. Cách đơn giản là đưa toàn bộ lịch sử vào một hàm dự đoán:

\[
y_t=f(u_1,\ldots,u_t).
\]

Khi L lớn, việc lưu và xử lý toàn bộ lịch sử có thể tốn kém. Một hướng khác là duy trì **trạng thái ẩn** `h_t` tóm tắt thông tin quá khứ:

\[
h_t=F(h_{t-1},u_t),\qquad
y_t=G(h_t,u_t).
\]

Trạng thái là bộ nhớ có kích thước cố định. Mỗi bước đọc trạng thái cũ, kết hợp đầu vào mới, rồi tạo trạng thái mới. Mô hình không cần giữ mọi token cũ trong một ma trận tương tác đầy đủ.

### 2.1. Trạng thái là một phép nén lịch sử

- `h_{t-1}` mang thông tin đã tích lũy từ các bước trước.
- `u_t` cung cấp dữ kiện mới.
- Quy tắc cập nhật quyết định điều gì được ghi vào hoặc giữ lại.
- Quy tắc đọc tạo biểu diễn đầu ra từ trạng thái.

Nếu trạng thái quá nhỏ hoặc cơ chế cập nhật không phù hợp, thông tin quan trọng có thể bị quên. Nếu cập nhật quá dễ dãi, trạng thái có thể bị nhiễu bởi dữ kiện không liên quan. SSM cung cấp một dạng cập nhật có cấu trúc; Mamba làm cho một phần quy tắc cập nhật thay đổi theo nội dung đầu vào.

### 2.2. Ví dụ trực giác

Một hệ thống đọc log sự kiện theo thời gian có thể cần giữ trạng thái “dịch vụ đang ở chế độ bảo trì” qua nhiều dòng log. Một dòng heartbeat bình thường có thể không cần thay đổi trạng thái này; một dòng báo lỗi nghiêm trọng có thể cần cập nhật ngay.

Một mô hình có cơ chế chọn lọc có thể học cách giữ trạng thái quan trọng qua nhiều token không liên quan, cập nhật nhanh khi gặp tín hiệu mới và đọc ra phần trạng thái phù hợp với truy vấn. Đây là trực giác về chọn lọc, không phải quy tắc thủ công được lập trình cho từng loại token.

## 3. SSM liên tục: phương trình trạng thái

Một SSM tuyến tính thời gian liên tục thường được viết:

\[
\frac{dh(t)}{dt}=Ah(t)+Bu(t),
\qquad
y(t)=Ch(t)+Du(t).
\]

Trong đó:

- `u(t)\in\mathbb R^{d_{in}}` là đầu vào tại thời điểm t.
- `h(t)\in\mathbb R^N` là trạng thái ẩn có kích thước N.
- `y(t)\in\mathbb R^{d_{out}}` là đầu ra.
- `A\in\mathbb R^{N\times N}` mô tả động lực nội tại và cách trạng thái thay đổi.
- `B\in\mathbb R^{N\times d_{in}}` ánh xạ đầu vào vào trạng thái.
- `C\in\mathbb R^{d_{out}\times N}` đọc trạng thái để tạo đầu ra.
- `D\in\mathbb R^{d_{out}\times d_{in}}` là đường truyền trực tiếp từ đầu vào đến đầu ra.

### 3.1. Vai trò của A

Ma trận A quyết định trạng thái tự tiến hóa thế nào khi không có đầu vào mới. Trị riêng của A ảnh hưởng tốc độ suy giảm, dao động hoặc tăng trưởng của các thành phần trạng thái.

Trong hệ ổn định liên tục, phần thực của các trị riêng thường âm. Khi đó, ảnh hưởng của trạng thái ban đầu có xu hướng suy giảm theo thời gian. Trong SSM dùng cho học sâu, A thường được tham số hóa có cấu trúc để vừa ổn định vừa tính toán hiệu quả.

### 3.2. Vai trò của B, C và D

- B điều khiển thông tin đầu vào được ghi vào trạng thái.
- C điều khiển phần trạng thái nào đóng góp vào đầu ra.
- D tạo đường truyền trực tiếp từ đầu vào hiện tại đến đầu ra mà không phải đi qua toàn bộ trạng thái.

Trong Mamba phổ biến, D thường là vector skip theo kênh, còn phương trình SSM tổng quát có thể dùng ma trận D. Cần hiểu D theo đúng kích thước và quy ước của mô hình cụ thể.

### 3.3. SSM là một hệ thống động lực có bộ nhớ

Nếu A có các mode suy giảm chậm, trạng thái có thể giữ thông tin lâu hơn. Nếu mode suy giảm nhanh, thông tin tương ứng sẽ phai nhanh hơn. B quyết định tín hiệu nào kích hoạt mode; C quyết định mode nào ảnh hưởng đầu ra.

Tuy nhiên, SSM tuyến tính với A, B, C cố định có cùng quy tắc động lực ở mọi thời điểm. Đây là giới hạn quan trọng khi nội dung chuỗi thay đổi và mô hình cần quyết định token nào đáng giữ.

## 4. Rời rạc hóa SSM

Dữ liệu thực tế thường là chuỗi rời rạc. Ta cần chuyển phương trình liên tục thành quy tắc cập nhật tại các bước t = 1, 2, ..., L.

Giả sử đầu vào giữ hằng trong một khoảng thời gian Δ. Dùng zero-order hold (ZOH), dạng rời rạc là:

\[
\bar A=\exp(\Delta A),
\qquad
\bar B=\int_0^\Delta \exp(\tau A)B\,d\tau.
\]

Nếu A khả nghịch:

\[
\bar B=A^{-1}(\exp(\Delta A)-I)B.
\]

Khi đó:

\[
h_t=\bar A h_{t-1}+\bar B u_t,
\qquad
y_t=Ch_t+Du_t.
\]

Δ là bước thời gian giữa hai lần cập nhật. Trong dữ liệu có sampling rate cố định, Δ có thể là hằng số. Trong mô hình học sâu, Δ cũng có thể là tham số học hoặc phụ thuộc đầu vào.

### 4.1. Trực giác của Δ

Nếu A có mode ổn định với trị riêng âm:

- Δ nhỏ làm `\exp(\Delta A)` gần ma trận đơn vị, trạng thái cũ được giữ lại nhiều hơn.
- Δ lớn làm các mode suy giảm mạnh hơn trong một bước.
- Δ vì vậy điều khiển thang thời gian mà trạng thái tích lũy hoặc quên thông tin.

Δ dương trong tham số hóa thường gặp giúp giữ ý nghĩa bước thời gian. Mamba dùng hàm softplus để biến giá trị thô thành bước Δ dương.

### 4.2. Ví dụ SSM vô hướng

Xét:

\[
\frac{dh(t)}{dt}=-2h(t)+u(t).
\]

Với Δ = 0.1:

\[
\bar A=e^{-0.2}\approx0.8187,
\qquad
\bar B=\frac{e^{-0.2}-1}{-2}\approx0.0906.
\]

Quy tắc cập nhật:

\[
h_t=0.8187h_{t-1}+0.0906u_t.
\]

Nếu đầu vào u_t = 1 ở mỗi bước, trạng thái tăng dần về một giá trị cân bằng. Nếu đầu vào ngừng, trạng thái giảm theo hệ số khoảng 0.8187 mỗi bước. Đây là ví dụ minh họa một mode động lực; SSM thực tế có nhiều chiều trạng thái và nhiều thang thời gian.

## 5. SSM tuyến tính bất biến theo thời gian và dạng tích chập

Khi A, B, C và Δ cố định, các ma trận rời rạc `\bar A` và `\bar B` cũng cố định. Mở rộng recurrence:

\[
h_t=\bar A h_{t-1}+\bar B u_t
\]

cho ta:

\[
h_t=\bar A^t h_0+
\sum_{k=0}^{t-1}\bar A^k\bar B u_{t-k}.
\]

Nếu h_0 bằng 0:

\[
y_t=\sum_{k=0}^{t-1}C\bar A^k\bar B u_{t-k}+Du_t.
\]

Định nghĩa kernel `K_k=C\bar A^k\bar B`, ta có thể viết `y=K*u+Du`. Đây là phép tích chập theo thời gian. SSM tuyến tính bất biến có thể được tính bằng recurrence hoặc bằng kỹ thuật tích chập/FFT tùy cấu trúc và chiều dài chuỗi.

### 5.1. Vì sao dạng tích chập hữu ích?

Dạng tích chập giúp tính nhiều vị trí song song vì kernel không thay đổi theo token. Các SSM trước Mamba, như họ S4, khai thác cấu trúc ma trận và biểu diễn tích chập để xử lý chuỗi dài hiệu quả.

Điểm mạnh của dạng bất biến là có thể tiền tính hoặc biểu diễn kernel chung. Hạn chế là cùng một quy tắc lọc được áp dụng cho mọi token, dù token hiện tại có thể cần giữ hoặc loại thông tin theo ngữ cảnh.

## 6. Giới hạn của quy tắc cập nhật cố định

Trong SSM tuyến tính bất biến theo thời gian, các ma trận rời rạc giống nhau ở mọi bước. Mô hình có thể học nhiều mode thời gian, nhưng cơ chế ghi/đọc không trực tiếp thay đổi theo nội dung từng token.

Hãy xét một chuỗi: `"Mã đơn hàng A17 được tạo. ... Nhiều dòng trạng thái bình thường ... Hãy truy vấn mã đơn hàng."`. Một hệ thống cần giữ mã A17 qua các token ở giữa để trả lời đúng. Ở chuỗi khác, một mã khác có thể xuất hiện và cần thay thế thông tin cũ. Quy tắc cập nhật cố định có thể gặp khó khi phải chọn lọc theo nội dung.

Mamba giải quyết vấn đề này bằng cách làm một số tham số của SSM phụ thuộc đầu vào. Nhờ đó, mô hình có thể học khi nào nên ghi, giữ và đọc thông tin.

## 7. Mamba đưa tính chọn lọc vào SSM

**Selective State Space Model** là điểm cốt lõi của Mamba. Thay vì giữ mọi tham số rời rạc cố định, Mamba tạo một số tham số từ biểu diễn đầu vào tại từng bước:

\[
\Delta_t=s_\Delta(x_t),\qquad
B_t=s_B(x_t),\qquad
C_t=s_C(x_t).
\]

Các hàm s là các phép chiếu học được; trong kiến trúc Mamba, chúng được xây dựng từ biểu diễn đã qua phép chiếu và causal convolution.

Quy tắc cập nhật trở thành:

\[
h_t=\bar A_t h_{t-1}+\bar B_t x_t,
\qquad
y_t=C_t h_t+D x_t,
\]

với:

\[
\bar A_t=\exp(\Delta_t A).
\]

Trong công thức ZOH chính xác, `\bar B_t` được suy ra từ A, Δ_t và B_t. Các kernel triển khai có thể dùng dạng đại số/tối ưu tương ứng để tính recurrence hiệu quả.

### 7.1. Δ_t điều khiển thang thời gian cập nhật

Mamba tạo Δ_t từ token hiện tại và thường áp dụng softplus để bảo đảm Δ_t dương.

- Δ_t nhỏ: với A ổn định, `\bar A_t` gần đơn vị hơn; trạng thái cũ được giữ lại tương đối nhiều.
- Δ_t lớn: trạng thái cũ suy giảm mạnh hơn trong bước hiện tại.
- Thay đổi Δ_t theo token cho phép mô hình điều chỉnh tốc độ cập nhật theo nội dung.

Đây là cơ chế học được, không phải quy tắc xác định thủ công rằng dấu câu luôn bị bỏ hoặc danh từ luôn được giữ. Mô hình học hành vi phù hợp từ dữ liệu và loss.

### 7.2. B_t điều khiển việc ghi thông tin

B_t phụ thuộc token và ảnh hưởng cách đầu vào hiện tại đi vào các chiều trạng thái. Có thể xem đây là một phần của cơ chế **ghi**. Một token có thể ghi mạnh vào một số mode trạng thái và ghi yếu vào mode khác. Vì B_t thay đổi theo nội dung, mô hình không phải ghi mọi token theo cùng một hướng.

### 7.3. C_t điều khiển việc đọc trạng thái

C_t phụ thuộc token và quyết định thành phần trạng thái nào đóng góp vào đầu ra ở bước hiện tại. Có thể xem đây là cơ chế **đọc**. Một trạng thái đã lưu có thể hữu ích cho một truy vấn nhưng không cần xuất hiện mạnh ở mọi bước. C_t cho phép đầu ra phụ thuộc vào nội dung đang xử lý và phần trạng thái phù hợp.

### 7.4. A và D vẫn có vai trò riêng

Trong Mamba phổ biến:

- A thường được tham số hóa thành các mode ổn định, ví dụ dạng đường chéo âm `A=-\exp(A_{\log})`.
- Δ, B và C được tạo phụ thuộc đầu vào.
- D là tham số skip theo kênh, cho phép truyền trực tiếp một phần tín hiệu.

Không nên nói toàn bộ ma trận SSM đều được tạo mới từ token. Điểm chọn lọc nằm ở những tham số được điều kiện hóa theo đầu vào; A vẫn là cấu trúc động lực học được và D giữ vai trò đường tắt.

## 8. Cách Mamba chọn lọc thông tin

Có thể mô tả cơ chế ở mức trực giác theo ba hành động:

1. **Ghi (write):** B_t xác định đầu vào hiện tại tác động lên những mode trạng thái nào.
2. **Giữ/quên (retain/forget):** Δ_t điều chỉnh mức duy trì của trạng thái cũ qua ma trận chuyển tiếp.
3. **Đọc (read):** C_t chọn phần trạng thái đóng góp vào biểu diễn đầu ra.

```mermaid
flowchart TD
    A["Token / input x_t"] --> B["Input projection"]
    B --> C["Generate Δ_t, B_t, C_t"]
    C --> D["Δ_t with A: state transition"]
    A --> E["Write input through B_t"]
    D --> F["Updated state h_t"]
    E --> F
    F --> G["Read state through C_t"]
    A --> H["Skip path D"]
    G --> I["Combine + gate"]
    H --> I
    I --> J["Output y_t"]
```

Sơ đồ nhấn mạnh các vai trò khái niệm. Trong implementation, các phép chiếu, convolution, scan và gating được ghép thành block để tối ưu phần cứng.

### 8.1. Ví dụ chuỗi có tín hiệu quan trọng và nhiễu

Giả sử chuỗi chứa token mang định danh cần nhớ, nhiều token nền lặp lại và một token truy vấn yêu cầu sử dụng định danh. Mamba có thể học để ghi định danh vào state qua B_t, giữ state trong các bước nền nhờ lựa chọn Δ_t, rồi đọc thông tin phù hợp khi truy vấn xuất hiện qua C_t.

Đây là mô tả cơ chế, không đảm bảo Mamba luôn nhớ đúng định danh. Khả năng thực tế phụ thuộc kích thước trạng thái, dữ liệu huấn luyện, độ dài chuỗi, cách tối ưu và loại tác vụ.

## 9. Cấu trúc một Mamba block

Một Mamba block điển hình nhận tensor:

\[
X\in\mathbb R^{B\times L\times d_{model}},
\]

với B là batch size, L là chiều dài chuỗi và `d_{model}` là kích thước biểu diễn.

Ở mức khái niệm, block gồm:

1. Input projection mở rộng số kênh và tách nhánh nội dung/gating.
2. Causal depthwise convolution trộn thông tin cục bộ theo thời gian.
3. Activation như SiLU.
4. Projection tạo các tham số chọn lọc Δ, B, C.
5. Selective SSM scan cập nhật trạng thái theo chuỗi.
6. Gating kết hợp đầu ra SSM với nhánh phụ.
7. Output projection đưa biểu diễn về `d_{model}`.

```mermaid
flowchart TD
    A["Input X: B × L × d_model"] --> B["Input projection"]
    B --> C["Content branch x"]
    B --> Z["Gate branch z"]
    C --> D["Causal depthwise convolution"]
    D --> E["SiLU"]
    E --> F["Generate Δ, B, C"]
    E --> G["Selective SSM scan"]
    F --> G
    G --> H["Gate with SiLU(z)"]
    Z --> H
    H --> I["Output projection"]
    I --> J["Block output"]
```

### 9.1. Input projection và hai nhánh

Input projection tạo biểu diễn bên trong có số kênh lớn hơn. Một nhánh đi qua SSM để xử lý quan hệ tuần tự; nhánh còn lại tạo gate z để điều chỉnh đầu ra theo nội dung.

Gating giúp block kiểm soát lượng tín hiệu SSM được truyền tiếp. Nó có thể làm nổi bật hoặc giảm bớt một số thành phần sau khi scan.

### 9.2. Causal depthwise convolution

Causal convolution kết hợp ngữ cảnh cục bộ từ các bước hiện tại và quá khứ, không nhìn token tương lai trong chế độ causal. Depthwise convolution thường lọc riêng từng kênh, giảm chi phí so với convolution trộn toàn bộ kênh.

Convolution này bổ sung tương tác cục bộ cho SSM. Nó không thay thế selective state update; hai thành phần đảm nhận vai trò bổ sung.

### 9.3. Projection tạo tham số chọn lọc

Từ biểu diễn đã xử lý, các phép chiếu tạo một biểu diễn trung gian có hạng thấp để sinh Δ, cùng B_t và C_t cho từng token. Δ_t sau đó được mở rộng theo kênh và qua softplus.

Trong Mamba v1, B và C thường được sinh theo token và trạng thái; Δ có thể có thành phần rank thấp trước khi mở rộng về các kênh bên trong. Kích thước chính xác phụ thuộc cấu hình và biến thể Mamba.

### 9.4. Gating và output projection

Sau selective scan, đầu ra SSM được kết hợp với gate, thường theo dạng nhân từng phần tử với `\operatorname{SiLU}(z)`. Output projection đưa số kênh về kích thước mô hình.

Mamba block thường được xếp trong kiến trúc có residual connection và normalization. Sơ đồ toàn block/stack có thể khác theo implementation; cần đọc code/config của phiên bản thực tế thay vì giả định mọi Mamba model giống hệt.

## 10. Selective scan: từ recurrence đến tính song song

Selective SSM có recurrence:

\[
h_t=a_t\odot h_{t-1}+b_t,
\]

trong đó `a_t` và `b_t` phụ thuộc đầu vào tại bước t; với SSM đường chéo, phép nhân được thực hiện theo từng mode trạng thái.

Nếu tính trực tiếp, ta cập nhật h_1, rồi h_2, rồi h_3... Đây là vòng lặp tuần tự theo L. Để tận dụng GPU, Mamba sử dụng **selective scan**, khai thác tính kết hợp của phép hợp thành các phép biến đổi trạng thái.

### 10.1. Biểu diễn một đoạn bằng cặp (a,b)

Một bước cập nhật có dạng hàm affine:

\[
f_t(h)=a_t h+b_t.
\]

Hai bước liên tiếp:

\[
f_2(f_1(h))
=a_2(a_1h+b_1)+b_2
=(a_2a_1)h+(a_2b_1+b_2).
\]

Do đó, hợp thành hai cặp được biểu diễn:

\[
(a_2,b_2)\circ(a_1,b_1)
=(a_2a_1,\;a_2b_1+b_2).
\]

Phép toán này có tính kết hợp: hợp thành ba đoạn cho cùng kết quả dù nhóm theo thứ tự trái hay phải, miễn thứ tự thời gian của các đoạn được giữ nguyên.

### 10.2. Vì sao tính kết hợp quan trọng?

Một phép toán kết hợp có thể dùng parallel prefix scan để tính kết quả tích lũy tại mọi vị trí bằng nhiều bước song song. Thay vì chờ hoàn tất trạng thái tại token trước theo một vòng lặp Python, thuật toán scan có thể tổ chức các phép hợp thành theo cây.

```mermaid
flowchart TD
    A["Per-token pairs (a_t, b_t)"] --> B["Combine adjacent pairs"]
    B --> C["Combine larger segments"]
    C --> D["Prefix scan results"]
    D --> E["State h_1, h_2, ..., h_L"]
```

Thứ tự chuỗi vẫn có ý nghĩa; parallel scan không đảo lộn token. Nó chỉ thay cách nhóm các phép hợp thành để tận dụng song song.

### 10.3. Kernel-aware implementation

Tính toán selective scan hiệu quả còn phụ thuộc bộ nhớ và cách tổ chức tensor. Nếu lưu mọi tensor trung gian lớn trong bộ nhớ GPU, chi phí đọc/ghi có thể trở thành nút thắt.

Các triển khai Mamba dùng kernel được tối ưu để giảm việc ghi/đọc trung gian, kết hợp các bước tính toán và tận dụng scan song song. Vì vậy, một vòng lặp PyTorch thuần có thể đúng về mặt toán học nhưng chậm hơn rất nhiều so với kernel chuyên dụng.

## 11. Độ phức tạp và so sánh với self-attention

Với chiều rộng bên trong và kích thước trạng thái cố định, selective scan xử lý mỗi token bằng một lượng công việc gần như cố định. Phần scan tăng tuyến tính theo chiều dài chuỗi L:

\[
O(L\,d_{inner}\,N_{state}).
\]

Các phép chiếu và convolution cũng tăng tuyến tính theo L với kích thước mô hình cố định.

Self-attention đầy đủ tạo tương tác giữa mọi cặp token; phần tính attention thường có độ phức tạp bậc hai theo chiều dài:

\[
O(L^2d).
\]

| Tiêu chí | Mamba / selective SSM | Full self-attention |
|---|---|---|
| Cách tổng hợp lịch sử | Trạng thái có kích thước cố định | Truy cập tương tác giữa các token |
| Chi phí theo chiều dài | Gần tuyến tính với kích thước trạng thái cố định | Bậc hai cho attention đầy đủ |
| Bộ nhớ trung gian | Có thể tổ chức theo scan và state | Attention cần xử lý quan hệ token-token; FlashAttention giảm memory traffic |
| Cơ chế chọn lọc | Δ, B, C phụ thuộc đầu vào | Attention weights phụ thuộc query-key |
| Truy xuất token cụ thể | Thông tin phải được nén vào state | Có đường truy cập trực tiếp tới token trong context |
| Streaming | Duy trì state để xử lý token tiếp theo | Thường duy trì KV cache |
| Điểm cần chú ý | Khả năng nén lịch sử và state capacity | Chi phí tăng theo context và KV cache |

### 11.1. Độ phức tạp không phải toàn bộ hiệu năng

Mamba có thể mở rộng tốt theo L, nhưng tốc độ thực còn phụ thuộc kích thước d_model, d_inner và state dimension; chi phí input/output projections; kernel selective scan; batch size, dtype; padding, packing và độ dài chuỗi không đồng đều.

Với chuỗi ngắn, một Transformer nhỏ có thể nhanh hoặc đơn giản hơn do kernel attention rất tối ưu. Cần đo trên phần cứng và workload thực.

### 11.2. Lợi thế và đánh đổi về biểu diễn

Self-attention có thể tính trọng số giữa token hiện tại và từng token trước đó, hữu ích khi cần truy xuất chính xác một chi tiết xa. Mamba nén lịch sử vào trạng thái cố định, nhờ vậy chi phí theo L thấp hơn nhưng thông tin phải được giữ trong một không gian trạng thái hữu hạn.

Mamba có cơ chế chọn lọc giúp quyết định thông tin nào cần ghi/đọc, nhưng không đồng nghĩa nó luôn lưu được mọi chi tiết. Với tác vụ cần copy/retrieve chuỗi dài chính xác, nên thiết kế benchmark chuyên biệt và cân nhắc mô hình lai SSM–attention.

### 11.3. FlashAttention không làm attention thành tuyến tính theo FLOPs

FlashAttention tối ưu việc truy cập bộ nhớ và tránh lưu toàn bộ ma trận attention trung gian theo cách ngây thơ, nhưng phép tương tác cặp token của full attention vẫn có số phép tính bậc hai theo L. Vì vậy cần phân biệt độ phức tạp tính toán với lượng bộ nhớ thực tế.

## 12. Ổn định trạng thái và tham số hóa

### 12.1. A ổn định

Nếu mode trạng thái có hệ số chuyển tiếp có độ lớn lớn hơn 1 lặp lại nhiều bước, trạng thái có thể tăng không kiểm soát. Với SSM ổn định, các mode thường được ràng buộc để không gây tăng trưởng không mong muốn.

Mamba thường dùng tham số hóa dạng:

\[
A=-\exp(A_{\log}),
\]

để các phần tử đường chéo A âm. Khi Δ dương, `\exp(\Delta A)` có độ lớn nhỏ hơn hoặc bằng 1 cho từng mode thực âm, hỗ trợ động lực ổn định.

Đây là giải thích cho dạng đường chéo thực phổ biến; các SSM tổng quát có thể dùng cấu trúc phức hoặc ma trận khác.

### 12.2. Khởi tạo Δ

Δ được tạo qua projection và softplus. Khởi tạo bias/weight của projection này ảnh hưởng thang thời gian ban đầu. Nếu Δ quá nhỏ, trạng thái có thể giữ quá lâu; nếu quá lớn, trạng thái có thể quên nhanh. Cấu hình khởi tạo phù hợp giúp quá trình tối ưu bắt đầu ở vùng hoạt động hữu ích.

Không nên tự đặt Δ thành một hằng số tùy ý rồi coi đó là Mamba chuẩn. Cần kiểm tra initialization của implementation đang sử dụng.

### 12.3. Gradient và chuỗi dài

Dù recurrence có cấu trúc ổn định, gradient qua chuỗi dài vẫn cần được theo dõi. Mode suy giảm quá nhanh có thể khiến tín hiệu/gradient xa trong quá khứ yếu; mode giữ quá lâu có thể làm state nhiễu hoặc khó cập nhật.

Theo dõi gradient norm, activation/state statistics và loss theo chiều dài chuỗi. Nếu huấn luyện không ổn định, kiểm tra learning rate, initialization, precision, clipping và phân bố độ dài chuỗi.

## 13. Huấn luyện và suy luận theo luồng

### 13.1. Huấn luyện trên chuỗi đầy đủ

Trong huấn luyện, một batch thường chứa nhiều chuỗi hoặc các đoạn đã padding/packing. Mô hình xử lý cả chiều dài chuỗi, tính loss ở các vị trí cần giám sát.

Với ngôn ngữ causal, target thường được dịch một bước so với input: mô hình nhận token trước và dự đoán token kế tiếp. Cần mask padding và không tính loss trên vị trí padding.

### 13.2. Suy luận streaming

Một lợi ích của mô hình recurrence là có thể duy trì trạng thái giữa các lần nhận token. Với token mới, hệ thống nhận embedding, tính tham số chọn lọc, cập nhật state từ state trước, tạo output và giữ state cho bước tiếp.

Bộ nhớ state có thể tỷ lệ với kích thước batch, số kênh bên trong và state dimension, thay vì phải giữ toàn bộ ma trận tương tác token-token. Tuy nhiên, cần tính cả convolution cache và các buffer khác của implementation.

### 13.3. Reset state và ranh giới chuỗi

State của một chuỗi không được vô tình mang sang chuỗi khác trong batch hoặc giữa hai phiên người dùng. Khi bắt đầu chuỗi độc lập, phải khởi tạo/reset state theo quy tắc. Với chunked processing, cần chuyển state đúng giữa các chunk của **cùng** chuỗi.

Lỗi phổ biến là reset state quá sớm khiến mất ngữ cảnh, hoặc không reset khiến thông tin rò giữa các ví dụ. Với huấn luyện truncated BPTT, cần xác định rõ có detach state ở ranh giới chunk hay không.

### 13.4. Causal và bidirectional

Mamba thường được dùng ở dạng causal cho autoregressive generation. Với phân loại chuỗi đã quan sát đầy đủ, có thể dùng kiến trúc hai chiều hoặc kết hợp hướng xuôi/ngược nếu tác vụ cho phép nhìn cả quá khứ và tương lai.

Không dùng bidirectional encoder cho tác vụ dự báo tương lai nếu nó nhìn vào dữ liệu tương lai trong input window theo cách gây leakage. Causal constraint là một phần của định nghĩa tác vụ, không chỉ là lựa chọn implementation.

## 14. Ví dụ PyTorch: SSM chéo hóa đơn giản

Để thấy recurrence hoạt động, ta cài đặt một SSM rời rạc có A đường chéo. Ví dụ này dùng ma trận A cố định, B/C cố định theo chuỗi và D là skip vector. Đây là SSM tuyến tính đơn giản, **chưa có tính chọn lọc của Mamba**.

Tensor đầu vào có shape `(batch,length,channels)`. Mỗi channel có `state_dim` thành phần trạng thái riêng.

```python
import torch
import torch.nn as nn
import torch.nn.functional as F

class DiagonalSSM(nn.Module):
    def __init__(self, channels, state_dim):
        super().__init__()
        self.channels = channels
        self.state_dim = state_dim

        self.log_a = nn.Parameter(torch.zeros(channels, state_dim))
        self.b = nn.Parameter(torch.randn(channels, state_dim) * 0.02)
        self.c = nn.Parameter(torch.randn(channels, state_dim) * 0.02)
        self.skip = nn.Parameter(torch.ones(channels))
        self.log_delta = nn.Parameter(torch.zeros(channels))

    def forward(self, x):
        # x: (batch, length, channels)
        batch, length, channels = x.shape
        if channels != self.channels:
            raise ValueError("Sai số channel")

        a = -torch.exp(self.log_a)
        delta = F.softplus(self.log_delta)

        a_bar = torch.exp(delta[:, None] * a)
        # ZOH chính xác cho A đường chéo và B cố định.
        b_bar = ((a_bar - 1.0) / a) * self.b

        state = x.new_zeros(batch, channels, self.state_dim)
        outputs = []

        for t in range(length):
            u_t = x[:, t, :]
            state = (
                a_bar[None, :, :] * state
                + b_bar[None, :, :] * u_t[:, :, None]
            )
            y_t = (
                state * self.c[None, :, :]
            ).sum(dim=-1) + self.skip * u_t
            outputs.append(y_t)

        return torch.stack(outputs, dim=1)


x = torch.randn(4, 20, 16)
model = DiagonalSSM(channels=16, state_dim=8)
y = model(x)
print(y.shape)  # (4, 20, 16)
```

### 14.1. Giải thích ví dụ

- A có shape `(channels,state_dim)` và được tham số hóa âm.
- Δ được học theo channel và giữ dương nhờ softplus.
- B và C cố định theo channel trong ví dụ.
- Mỗi bước cập nhật state theo recurrence.
- Output đọc state qua C rồi cộng đường skip D.

Đoạn code dùng vòng lặp Python theo chiều dài chuỗi, phù hợp để học công thức và kiểm tra gradient trên chuỗi ngắn. Nó không phải kernel scan tối ưu và không đại diện đầy đủ cho Mamba.

## 15. Ví dụ PyTorch: selective recurrence tham khảo

Ta tiếp tục làm B và C thay đổi theo token, đồng thời Δ thay đổi theo token và channel. Đây là minh họa trực tiếp ý tưởng **selective update**, với A đường chéo cố định. Nó dùng ZOH chính xác cho hệ chéo hóa và broadcast B/C theo channel; các chi tiết này đơn giản hóa so với Mamba production.

```python
import torch
import torch.nn.functional as F

def selective_ssm_reference(u, delta, A, B_token, C_token, D_skip):
    # u, delta: (batch, length, channels)
    # A: (channels, state_dim), thường âm
    # B_token, C_token: (batch, length, state_dim)
    # D_skip: (channels,)
    batch, length, channels = u.shape
    state_dim = A.shape[-1]

    if delta.shape != u.shape:
        raise ValueError("delta phải cùng shape với u")
    if A.shape[0] != channels:
        raise ValueError("A không khớp số channels")
    if B_token.shape != (batch, length, state_dim):
        raise ValueError("Sai shape B_token")
    if C_token.shape != (batch, length, state_dim):
        raise ValueError("Sai shape C_token")

    a = A.unsqueeze(0)
    state = u.new_zeros(batch, channels, state_dim)
    outputs = []

    for t in range(length):
        dt = delta[:, t, :].unsqueeze(-1)
        a_bar = torch.exp(dt * a)

        b_t = B_token[:, t, :].unsqueeze(1)
        c_t = C_token[:, t, :].unsqueeze(1)

        # ZOH: integral exp(tau*A) B d tau.
        b_bar = ((a_bar - 1.0) / a) * b_t
        state = (
            a_bar * state
            + b_bar * u[:, t, :].unsqueeze(-1)
        )
        y_t = (state * c_t).sum(dim=-1) + D_skip * u[:, t, :]
        outputs.append(y_t)

    return torch.stack(outputs, dim=1)


batch, length, channels, state_dim = 2, 12, 8, 4
u = torch.randn(batch, length, channels)
delta = F.softplus(torch.randn(batch, length, channels))
A = -torch.exp(torch.randn(channels, state_dim))
B_token = torch.randn(batch, length, state_dim)
C_token = torch.randn(batch, length, state_dim)
D_skip = torch.ones(channels)

y = selective_ssm_reference(u, delta, A, B_token, C_token, D_skip)
print(y.shape)  # (2, 12, 8)
```

### 15.1. Điều gì đã trở nên chọn lọc?

- Δ thay đổi theo token và channel nên tốc độ suy giảm trạng thái thay đổi theo đầu vào.
- B_token thay đổi theo token nên cách ghi tín hiệu vào state thay đổi.
- C_token thay đổi theo token nên cách đọc state thay đổi.
- A vẫn là động lực nền học được và cố định theo thời gian trong forward.

Mã này có vòng lặp tuần tự và không dùng parallel scan. Nó là reference dễ đọc để kiểm tra ý tưởng, không phải triển khai Mamba tối ưu hoặc tương đương bit-for-bit với kernel của một thư viện cụ thể.

### 15.2. Kiểm tra gradient

```python
u = torch.randn(2, 10, 6, requires_grad=True)
delta_raw = torch.randn(2, 10, 6, requires_grad=True)
delta = F.softplus(delta_raw)
A_log = torch.randn(6, 3, requires_grad=True)
A = -torch.exp(A_log)
B_token = torch.randn(2, 10, 3, requires_grad=True)
C_token = torch.randn(2, 10, 3, requires_grad=True)
D_skip = torch.ones(6, requires_grad=True)

y = selective_ssm_reference(u, delta, A, B_token, C_token, D_skip)
loss = y.square().mean()
loss.backward()

print(y.shape, float(loss))
print(u.grad.norm())
```

Đây là kiểm tra lan truyền gradient trên chuỗi ngắn. Với một triển khai học thật, cần kiểm tra gradient hữu hạn ở mọi tham số, so sánh với reference trên tensor nhỏ và dùng kernel scan đã được kiểm thử.

## 16. Mamba block ở dạng giả mã

Mamba production thường dùng các kernel chuyên biệt cho causal convolution và selective scan. Đoạn sau là **giả mã mô tả luồng dữ liệu**, không phải lớp có thể chạy trực tiếp:

```python
# PSEUDOCODE - mô tả các bước chính, không phải implementation hoàn chỉnh.

def mamba_block(u):
    # u: (batch, length, d_model)
    x, z = split(input_projection(u))

    x = causal_depthwise_conv1d(x)
    x = silu(x)

    dt_low_rank, B_token, C_token = parameter_projection(x)
    delta = softplus(delta_projection(dt_low_rank))

    A = -exp(A_log)
    y = selective_scan(
        x=x,
        delta=delta,
        A=A,
        B=B_token,
        C=C_token,
        D=D_skip,
    )

    y = y * silu(z)
    return output_projection(y)
```

Điểm cần nhớ là các tham số chọn lọc được tạo từ biểu diễn token, còn selective scan kết hợp thông tin token hiện tại với trạng thái tích lũy. Trong mã thật, tensor có thể được sắp xếp theo channel-first để phù hợp kernel; không sao chép shape trong giả mã thành cam kết API.

## 17. SSM, RNN, convolution và Transformer

| Họ mô hình | Bộ nhớ lịch sử | Cách tương tác | Ưu điểm | Hạn chế điển hình |
|---|---|---|---|---|
| RNN/GRU/LSTM | Hidden state cố định | Recurrence theo từng bước | Đơn giản, streaming tự nhiên | Khó song song theo thời gian; phụ thuộc recurrence dài |
| Temporal convolution | Cửa sổ receptive field | Convolution trên các vị trí | Song song, locality rõ | Muốn receptive field dài cần dilation/depth |
| LTI SSM | State cố định, kernel cố định | Recurrence hoặc convolution | Có cấu trúc thời gian, có thể xử lý chuỗi dài | Quy tắc ghi/đọc không phụ thuộc token |
| Mamba/selective SSM | State cố định, cập nhật có điều kiện | Selective recurrence + scan | Chọn lọc theo nội dung, chi phí tuyến tính theo L | Lịch sử được nén vào state, không truy cập trực tiếp từng token |
| Transformer | Token representations/KV cache | Attention giữa token | Truy xuất nội dung trực tiếp trong context | Full attention có chi phí cặp token bậc hai |

Các họ này không loại trừ nhau. Có thể xây dựng mô hình lai, dùng attention ở một số tầng và SSM ở tầng khác, hoặc kết hợp convolution cục bộ với SSM.

### 17.1. Mamba không đơn giản là RNN đổi tên

Mamba có recurrence state-space nhưng khai thác cấu trúc A, tham số hóa Δ/B/C, selective scan song song và kernel-aware implementation. Vòng lặp Python đơn giản trong phần 15 không phản ánh hiệu năng hay toàn bộ kiến trúc Mamba.

### 17.2. Mamba không phải attention tuyến tính

Mamba không tính ma trận attention query-key. Nó dùng state update phụ thuộc đầu vào để nén lịch sử. Một số mô hình attention tuyến tính thay đổi cách xấp xỉ attention; Mamba là một cách thiết kế SSM có chọn lọc. Hai hướng có động lực và cơ chế khác nhau.

## 18. Thiết kế thí nghiệm đánh giá SSM/Mamba

Để đánh giá Mamba, không nên chỉ nhìn một con số loss hoặc tốc độ trên một chuỗi. Cần kiểm tra khả năng học quan hệ dài, chọn lọc thông tin, độ ổn định và chi phí theo chiều dài.

### 18.1. Các câu hỏi nghiên cứu

- Khi tăng chiều dài chuỗi, chất lượng và latency thay đổi ra sao?
- Mamba có giữ được thông tin xuất hiện xa trong quá khứ không?
- Selective Δ/B/C có cải thiện so với SSM cố định trong cùng cấu hình không?
- State dimension lớn hơn có giúp nhớ thông tin hay chỉ tăng chi phí?
- Causal convolution và gating đóng góp bao nhiêu?
- Mô hình nhạy thế nào với token nhiễu hoặc đoạn không liên quan?
- Hiệu năng thay đổi thế nào giữa train length và test length?

### 18.2. Ablation có kiểm soát

Một thiết kế ablation có thể so sánh:

1. SSM với Δ/B/C cố định.
2. SSM chỉ có Δ phụ thuộc đầu vào.
3. SSM có Δ và B phụ thuộc đầu vào.
4. SSM có Δ, B, C phụ thuộc đầu vào (selective đầy đủ).
5. Mamba block đầy đủ có causal convolution và gate.
6. Mô hình bỏ causal convolution hoặc bỏ gate.

Giữ embedding, số lớp, dữ liệu, optimizer, token budget và protocol cố định nếu mục tiêu là cô lập đóng góp. Nếu thay đổi số tham số hoặc FLOPs, cần báo rõ và cân bằng ngân sách so sánh.

### 18.3. Benchmark chiều dài chuỗi

Chạy các độ dài khác nhau, ví dụ 128, 512, 2.048, 8.192 và 16.384 token nếu phần cứng/dữ liệu cho phép. Ghi loss/accuracy hoặc task metric, tokens/second, latency p50/p95, peak memory, số tham số, state dimension, warm-up, batch size, dtype và phần cứng.

Không ngoại suy hiệu năng ở độ dài ngắn sang chuỗi rất dài nếu chưa đo.

### 18.4. Synthetic selective-copy task

Có thể tạo bài toán tổng hợp: chuỗi chứa nhiều token nhiễu, một số token đánh dấu payload cần nhớ, sau đó là truy vấn yêu cầu xuất lại payload. Thay đổi khoảng cách giữa payload và truy vấn để đo khả năng giữ thông tin xa.

Cần định nghĩa rõ alphabet, cách mã hóa token, số payload, quy tắc chọn payload, chiều dài đoạn nhiễu, vị trí truy vấn/target, train/test length distribution và metric exact-match hoặc token accuracy.

Bài toán này giúp kiểm tra cơ chế ghi/giữ/đọc; nó không thay thế đánh giá trên dữ liệu thực tế.

### 18.5. Kiểm soát tính công bằng

Khi so sánh Mamba với Transformer hoặc RNN, dùng cùng split, kiểm soát số token huấn luyện, báo số tham số/optimizer/batch size/số bước, dùng cùng precision/phần cứng, tuning budget tương đương, lặp seed khi có ngân sách và không dùng test để chọn checkpoint hay hyperparameter.

## 19. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| State tăng rất lớn hoặc NaN | A/Δ không ổn định, precision hoặc initialization | Kiểm tra A, Δ, state norm và gradient |
| Mô hình quên thông tin xa | State dimension nhỏ, mode suy giảm nhanh, dữ liệu chưa đủ | Tăng độ dài kiểm tra, xem selective-copy và state statistics |
| Mô hình giữ quá nhiều nhiễu | Δ/B chưa học chọn lọc hoặc dữ liệu thiếu ví dụ phân biệt | Ablation, kiểm tra token nhiễu và loss theo vị trí |
| Output lệch một bước | Sai causal shift hoặc alignment input-target | Kiểm tra ví dụ token-by-token |
| Leakage tương lai | Dùng bidirectional/context tương lai trong forecast | Kiểm tra causal mask, split thời gian và feature pipeline |
| State rò giữa ví dụ | Không reset state giữa chuỗi độc lập | Kiểm tra batch boundary và streaming session |
| Chunked inference khác full sequence | State/convolution cache không truyền đúng | So sánh output full và từng chunk |
| Gradient quá nhỏ ở đầu chuỗi | Mode suy giảm nhanh hoặc chuỗi quá dài | Theo dõi gradient theo vị trí, A và Δ |
| Tốc độ thấp dù độ phức tạp tuyến tính | Kernel không fused, tensor layout hoặc batch nhỏ | Profile projections, scan, conv và memory traffic |
| Kết quả khác giữa thư viện | Phiên bản, dtype, padding hoặc state layout khác | Ghi version/config và so sánh trên tensor nhỏ |
| Padding làm sai loss | Không mask token padding | Kiểm tra loss mask và độ dài thực |
| Mamba kém hơn attention ở truy xuất chính xác | Nén lịch sử vào state không giữ đủ chi tiết | Đánh giá exact retrieval, tăng state hoặc thử kiến trúc lai |

### 19.1. Kiểm tra recurrence bằng ví dụ nhỏ

Khi triển khai selective scan mới, hãy so sánh output kernel tối ưu với recurrence tuần tự reference trên tensor nhỏ; so sánh gradient theo cùng loss; kiểm tra FP32 trước FP16/BF16; thử Δ nhỏ/lớn, A gần 0 âm, sequence length lẻ và batch có padding.

Reference chậm nhưng dễ kiểm tra. Chỉ tối ưu kernel sau khi đã xác nhận đúng quy ước shape và recurrence.

## 20. Bài tập tự luyện và đáp án đối chiếu

### Bài 1 — Nhận diện thành phần SSM

Trong phương trình `h'(t)=Ah(t)+Bu(t)` và `y(t)=Ch(t)+Du(t)`, mô tả ngắn gọn vai trò của A, B, C và D.

<details>
<summary>Đáp án bài 1</summary>

A mô tả động lực nội tại của state; B ánh xạ input vào state; C đọc state thành output; D tạo đường truyền trực tiếp từ input tới output. Kích thước cụ thể phụ thuộc số chiều input, state và output.

</details>

### Bài 2 — Tính hệ số chuyển tiếp

Với SSM vô hướng `A=-2` và `Δ=0.1`, tính `\bar A=e^{ΔA}` gần đúng đến bốn chữ số thập phân.

<details>
<summary>Đáp án bài 2</summary>

`\bar A=e^{-0.2}\approx0.8187`. Thành phần state cũ được nhân với khoảng 0.8187 sau mỗi bước nếu Δ và A cố định.

</details>

### Bài 3 — Vai trò của Δ

Với A âm và cố định, điều gì thường xảy ra với `\bar A=e^{ΔA}` khi Δ tăng? Liên hệ với việc giữ trạng thái.

<details>
<summary>Đáp án bài 3</summary>

Khi Δ tăng, trị tuyệt đối của `e^{ΔA}` giảm với A âm. Mode tương ứng suy giảm mạnh hơn trong một bước, nên ảnh hưởng state cũ được giữ lại ít hơn. Trong Mamba, Δ phụ thuộc token nên thang thời gian thay đổi theo nội dung.

</details>

### Bài 4 — LTI và selective SSM

Vì sao SSM có A/B/C/Δ cố định có thể viết thành convolution kernel cố định, còn selective SSM không còn kernel bất biến đơn giản như vậy?

<details>
<summary>Đáp án bài 4</summary>

Với tham số cố định, hệ số chuyển tiếp và input/output matrices giống nhau ở mọi bước, nên output là tổng có trọng số cố định của các input quá khứ. Khi Δ_t, B_t hoặc C_t phụ thuộc token, hệ số thay đổi theo vị trí và nội dung; không còn một kernel cố định áp dụng cho mọi chuỗi.

</details>

### Bài 5 — Ghi, giữ và đọc

Trong cơ chế Mamba, tham số nào gắn với việc ghi thông tin, tham số nào điều khiển mức cập nhật/giữ state, và tham số nào gắn với việc đọc state?

<details>
<summary>Đáp án bài 5</summary>

B_t điều khiển cách input được ghi vào state; Δ_t điều chỉnh chuyển tiếp và thang thời gian giữ/quên state; C_t điều khiển cách đọc state ra output. Đây là cách diễn giải chức năng, không phải ba cổng rời rạc có nhãn thủ công.

</details>

### Bài 6 — Parallel scan

Cho hai phép cập nhật `f_1(h)=a_1h+b_1` và `f_2(h)=a_2h+b_2`. Viết cặp (a,b) tương đương với `f_2(f_1(h))`.

<details>
<summary>Đáp án bài 6</summary>

`f_2(f_1(h))=a_2(a_1h+b_1)+b_2=(a_2a_1)h+(a_2b_1+b_2)`. Cặp hợp thành là `(a_2a_1,a_2b_1+b_2)`. Phép hợp thành affine này có tính kết hợp, tạo cơ sở cho prefix scan.

</details>

### Bài 7 — So sánh với attention

Nêu một ưu thế của self-attention khi cần truy xuất token cụ thể và một ưu thế của Mamba khi chiều dài chuỗi tăng lớn.

<details>
<summary>Đáp án bài 7</summary>

Self-attention có thể tính tương tác trực tiếp giữa query hiện tại và các token trong context, hữu ích cho truy xuất chi tiết. Mamba nén lịch sử vào state cố định và scan có chi phí tăng tuyến tính theo chiều dài ở kích thước state cố định. Mamba phải đánh đổi khả năng truy cập trực tiếp từng token.

</details>

### Bài 8 — Reset state

Một dịch vụ streaming xử lý hai phiên hội thoại độc lập nối tiếp nhau. Nếu state của phiên đầu được giữ nguyên khi bắt đầu phiên thứ hai, vấn đề nào có thể xảy ra?

<details>
<summary>Đáp án bài 8</summary>

Thông tin của phiên đầu có thể ảnh hưởng output phiên thứ hai, gây rò ngữ cảnh và sai dự đoán. Cần reset state/convolution cache tại ranh giới phiên độc lập; chỉ chuyển state giữa các chunk thuộc cùng một chuỗi.

</details>

### Bài 9 — Đọc ví dụ code

Trong `selective_ssm_reference`, vì sao B_token và C_token có chiều `(batch,length,state_dim)`? Vì sao A có chiều `(channels,state_dim)`?

<details>
<summary>Đáp án bài 9</summary>

B_token và C_token thay đổi theo từng token trong mỗi chuỗi, còn được broadcast qua các channel trong ví dụ giản lược. A chứa động lực đường chéo theo channel và state mode, được giữ cố định theo thời gian. Đây là simplification để minh họa; implementation Mamba có layout/grouping riêng.

</details>

### Bài 10 — Thiết kế thí nghiệm selective-copy

Đề xuất một protocol ngắn để so sánh SSM cố định và Mamba selective trên tác vụ phải nhớ payload qua một đoạn nhiễu dài.

<details>
<summary>Gợi ý đáp án bài 10</summary>

Tạo train/validation/test với payload, distractor và truy vấn theo quy tắc cố định; tăng khoảng cách payload–query ở test để kiểm tra extrapolation chiều dài. So sánh cùng embedding, kích thước mô hình/ngân sách token, optimizer và seed. Báo exact-match, token accuracy, loss theo khoảng cách, latency và memory theo chiều dài. Chọn checkpoint trên validation, không tune trên test; lặp seed nếu có thể.

</details>

## 21. Checklist khi dùng SSM/Mamba

- [ ] Đã xác định tác vụ cần causal hay bidirectional processing.
- [ ] Đã xác định chiều dài chuỗi train và chiều dài cần suy luận.
- [ ] Đã hiểu state dimension, inner dimension và layout tensor.
- [ ] Đã kiểm tra A, Δ và thống kê state để phát hiện bất ổn.
- [ ] Đã xác nhận tham số chọn lọc Δ/B/C có phụ thuộc đầu vào như dự kiến.
- [ ] Đã kiểm tra causal convolution và alignment input-target.
- [ ] Đã reset state đúng ranh giới chuỗi độc lập.
- [ ] Đã kiểm tra chunked inference so với full-sequence inference.
- [ ] Đã mask padding và không dùng dữ liệu tương lai.
- [ ] Đã so sánh recurrence reference với kernel tối ưu trên tensor nhỏ.
- [ ] Đã đo latency, throughput và peak memory theo nhiều chiều dài chuỗi.
- [ ] Đã đánh giá tác vụ truy xuất thông tin xa, không chỉ loss trung bình.
- [ ] Đã so sánh với baseline attention/RNN theo protocol và ngân sách công bằng.
- [ ] Đã lưu model config, state dimension, kernel version, seed và dữ liệu.

## 22. Ghi nhớ cốt lõi

SSM biểu diễn chuỗi bằng trạng thái ẩn có quy tắc chuyển tiếp và đọc/ghi được mô tả bởi A, B, C, D. Khi tham số cố định, SSM tuyến tính bất biến theo thời gian có thể biểu diễn dưới dạng convolution kernel. Mamba làm SSM **chọn lọc theo đầu vào** bằng cách tạo Δ_t, B_t và C_t từ nội dung từng token: Δ_t điều chỉnh động lực giữ/quên, B_t điều khiển ghi thông tin, C_t điều khiển đọc trạng thái.

Selective recurrence vẫn có quan hệ phụ thuộc theo thời gian, nhưng phép cập nhật affine có tính kết hợp cho phép tổ chức bằng parallel scan. Kết hợp kernel-aware implementation, Mamba xử lý chuỗi với chi phí tăng gần tuyến tính theo chiều dài ở kích thước mô hình cố định. Đổi lại, lịch sử được nén vào state hữu hạn, trong khi self-attention có thể truy cập trực tiếp các token trong context.

Với **AI_DEEP_LEARNING**, hãy chọn Mamba khi cơ chế trạng thái chọn lọc và khả năng mở rộng chuỗi phù hợp với tác vụ; kiểm tra kỹ khả năng giữ thông tin xa, độ ổn định, latency và memory trên dữ liệu thực. Không kết luận từ độ phức tạp lý thuyết đơn thuần: so sánh SSM cố định, Mamba selective và attention bằng cùng protocol, chiều dài chuỗi và ngân sách tính toán.
