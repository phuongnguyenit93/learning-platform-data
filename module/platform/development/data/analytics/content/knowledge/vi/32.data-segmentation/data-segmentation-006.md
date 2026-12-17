# Phân cụm theo mật độ khi dữ liệu có nhóm hình dạng khác nhau

## Mục tiêu học tập

Một nền tảng thuê bất động sản muốn phân nhóm người dùng theo **mẫu hành vi tìm kiếm và liên hệ chủ nhà** để hiểu những hành trình sử dụng khác nhau. Khi vẽ hai đặc trưng hành vi đã chuẩn hóa, các điểm không nhất thiết tạo thành những “đám mây tròn”: có nhóm kéo dài theo một nhánh, có nhóm cong như chữ U, có những người dùng lẻ tẻ nằm xa các vùng đông điểm.

Nếu áp dụng ngay **K-means**, ta phải chọn số cụm `K` và mỗi điểm — kể cả điểm rất lạ — vẫn được gán vào một tâm cụm. **Phân cụm theo mật độ** (*density-based clustering*) cho phép tìm các miền điểm **liên thông qua những vùng đủ đông** và đánh dấu điểm chưa thuộc vùng đủ đông là *noise* theo quy tắc đã chọn.

Sau bài học, bạn có thể:

1. Giải thích vì sao các cụm **phi lồi, dạng vòng, dạng chữ L/U, kéo dài hoặc uốn cong** khó được mô tả bằng giả định “một tâm đại diện”.
2. Định nghĩa **lân cận `\varepsilon`**, **`min_samples`**, **core point**, **border point**, **noise**, **density-reachability** và **density-connectivity**.
3. Phân cụm **DBSCAN** trên một bộ tọa độ 2D giả định và kiểm tra số điểm trong từng cụm, core, border, noise bằng lập luận hình học.
4. Hiểu vì sao DBSCAN **không cần cho trước số cụm `K`**, nhưng phải chọn quy tắc khoảng cách, `eps` và `min_samples`.
5. Chuẩn hóa đặc trưng, chọn khoảng cách có ý nghĩa, tránh leakage và nhận diện điểm ngoại lệ **không đồng nghĩa dữ liệu sai**.
6. Phân biệt bài toán **hình dạng cụm khác nhau** với bài toán **mật độ khác nhau**; biết khi nào cân nhắc **HDBSCAN** hoặc **OPTICS**.
7. Đọc kết quả DBSCAN cùng **tỷ lệ noise, tính ổn định tham số, biểu đồ đặc trưng, độ bao phủ và giá trị kinh doanh**, thay vì coi nhãn cụm tự có ý nghĩa.
8. Tạo dữ liệu và phân cụm bằng **Python/scikit-learn** hoặc **R**, thiết kế bảng đặc trưng ban đầu bằng **SQL**, và báo cáo có giới hạn suy luận.

Bài thuộc chương **Phân khúc dữ liệu** của dịch vụ **DATA_ANALYTICS**. Dịch vụ này chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Toàn bộ người dùng, tọa độ và giá trị trong bài đều là dữ liệu nhân tạo phục vụ học tập**, không phải kết quả phân nhóm thực tế của một doanh nghiệp.

## 1. Vì sao hình dạng cụm là một vấn đề?

### 1.1. Không phải nhóm nào cũng trông như hình cầu

Những thuật toán phân cụm dựa trên **độ gần với một tâm** thường phù hợp khi các điểm trong một nhóm gần nhau theo khoảng cách hình học và những nhóm có hình dạng tương đối gọn.

Nhưng dữ liệu thật có thể biểu hiện:

- Một **chuỗi điểm dài** hình thành theo quá trình sử dụng sản phẩm, không tập trung quanh một tâm.
- Hai **cung cong** xen nhau, điểm gần tâm Euclidean chưa chắc thuộc cùng hành trình.
- Một **vòng điểm** bao quanh cụm bên trong, dù tâm của hai cụm có thể giống hoặc rất gần nhau.
- Một nhóm người dùng đông với nhiều mẫu tương tự và vài trường hợp hiếm nằm ngoài các miền dày.

**Cụm phi lồi (*non-convex cluster*)** có thể có hai điểm trong cùng cụm nhưng đoạn thẳng nối chúng đi qua vùng ít hoặc không có điểm. Khi ấy, **tâm trung bình** của cụm có thể nằm trong vùng trống.

### 1.2. Cùng một câu hỏi kinh doanh, cách hiểu cụm khác nhau

Giả sử các trục đã được biến đổi thành hai **tọa độ hành vi không thứ nguyên**, biểu diễn những tổ hợp tương tác tìm kiếm và liên hệ. Tọa độ chỉ là một ví dụ hình học, **không phải vĩ độ/kinh độ**, cũng không phải biến có thể diễn giải ngay là “số lượt xem” hoặc “số tiền”.

Nếu các điểm tạo thành một hình chữ U, trọng tâm có thể ở **giữa khoảng trống**. Gọi nhóm này là “người dùng điển hình nằm tại tâm U” sẽ thiếu ý nghĩa. Một phân đoạn như vậy nên được mô tả bằng **phân phối các đặc trưng gốc**, dải hành vi và hành trình thực tế — không chỉ bằng tọa độ tâm.

**Phân cụm không tự tạo ra nhãn kinh doanh.** Các nhãn “người thích tìm kiếm”, “có ý định thuê cao” hay “cần hỗ trợ” chỉ được dùng sau khi xem dữ liệu gốc và có kiểm chứng độc lập.

### 1.3. DBSCAN và K-means khác nhau ở điều gì?

| Khía cạnh | K-means | DBSCAN |
|---|---|---|
| Thứ cần chọn | Số cụm `K` | `eps`, `min_samples`, metric và thang đo |
| Cách tạo cụm | Phân chia theo khoảng cách tới tâm, tối ưu tổng bình phương nội cụm | Lan từ những **điểm có đủ lân cận**, nối các vùng mật độ |
| Hình dạng thường thuận lợi | Các nhóm gọn/tương đối lồi, tách được theo tâm | Cụm liên thông phi lồi, chuỗi cong hoặc có lỗ |
| Điểm ở xa | Vẫn bị gán vào một tâm | Có thể nhận nhãn **noise = −1** |
| Khác biệt mật độ lớn | Có thể gặp vấn đề khác | **Một eps chung** cũng có thể gặp vấn đề lớn |
| Số cụm phát hiện | Chính bằng `K` nếu dữ liệu và cấu hình cho phép | Nảy sinh từ dữ liệu và tham số; có thể bằng 0 |
| Độ nhạy | Khởi tạo tâm, thang đo, outliers | `eps`, `min_samples`, metric, thang đo, density bridge |
| Giải thích điểm mới | Gán vào tâm sau học tương đối tự nhiên | DBSCAN tiêu chuẩn không phải mô hình `predict` cho điểm mới theo cùng nghĩa |

**DBSCAN không “luôn tốt hơn K-means”.** Nó hữu ích khi khái niệm nhóm được mô tả bởi những **miền mật độ liên thông**; khi khoảng cách trong không gian đặc trưng không mang nghĩa nghiệp vụ, cả hai đều có thể cho phân đoạn không hữu ích.

## 2. Ý tưởng nền tảng của DBSCAN

### 2.1. Lân cận `\varepsilon` và số điểm tối thiểu

Cho dữ liệu `X=\{x_1,\ldots,x_n\}` và một hàm khoảng cách `d(x_i,x_j)`. Với `eps=\varepsilon>0`, lân cận đóng của một điểm `p` là:

\[
N_\varepsilon(p)
=\{q\in X:d(p,q)\le\varepsilon\}.
\]

Trong quy ước được dùng ở bài và ở `scikit-learn.DBSCAN`, **điểm `p` tự nằm trong lân cận của chính nó**, vì `d(p,p)=0`. Tham số `min_samples=m` là **số điểm tối thiểu trong lân cận kể cả bản thân**, không phải số “hàng xóm khác điểm”.

Ví dụ với `m=3`:

- Bản thân + **hai điểm khác** trong phạm vi `eps` → có **ít nhất 3 điểm** → đủ điều kiện *core*.
- Bản thân + **một điểm khác** → chỉ 2 điểm → **chưa đủ core**.

Các thư viện có thể khác quy ước hoặc có trọng số mẫu; khi đổi công cụ phải xác nhận chính xác ý nghĩa `minPts/min_samples`.

### 2.2. Core, border và noise

**Core point (điểm lõi):**

\[
p\text{ là core}
\iff |N_\varepsilon(p)|\ge m.
\]

**Border point (điểm biên):** không đủ hàng xóm để là core nhưng nằm trong bán kính `eps` của **ít nhất một core point**. Điểm biên có thể được gán vào cụm của core mà nó tiếp cận, nhưng **không được dùng để mở rộng chuỗi core sang điểm khác**.

**Noise point (điểm nhiễu theo cấu hình):** không phải core và cũng không thuộc lân cận của core nào theo quy tắc hiện tại. Trong `scikit-learn`, nhãn thường là **`−1`**.

**Noise không đồng nghĩa giao dịch giả, gian lận hay dữ liệu lỗi.** Nó chỉ là một phát hiện hình học với **metric, eps, min_samples và tập dữ liệu** đã chọn.

### 2.3. Density-reachable và density-connected

Nói ngắn gọn:

- `q` **trực tiếp density-reachable từ `p`** nếu `p` là **core** và `q\in N_\varepsilon(p)`.
- Một điểm `q` **density-reachable từ `p`** nếu có chuỗi `p=p_0,p_1,\ldots,p_k=q` mà mỗi bước đi từ một **core hiện tại** sang điểm ở trong `eps`; điểm cuối có thể là border.
- `p` và `q` được gọi là **density-connected** nếu có một điểm lõi/điểm trung gian `o` sao cho cả hai đều density-reachable từ `o`, theo định nghĩa chuẩn.

Vì chuỗi có thể uốn cong, một cụm có thể là **chữ L**, **chữ U** hoặc vòng tròn, thay vì phải gói quanh một tâm.

Điểm **border** có thể gần core của hai cụm khác nhau; cách gán border trong một số triển khai phụ thuộc thứ tự duyệt. **Các cụm core ổn định hơn về cấu trúc**, nhưng không nên coi mọi nhãn border là duy nhất tuyệt đối ở cấu hình biên.

### 2.4. DBSCAN hoạt động về mặt ý tưởng

1. Chọn một điểm chưa xét.
2. Tìm những điểm nằm trong bán kính `eps`.
3. Nếu đủ `min_samples`, điểm là **core** và bắt đầu/mở rộng một cụm.
4. Đi tiếp từ các core láng giềng, mở rộng theo chuỗi **core–core** và gắn các border được tiếp cận.
5. Nếu điểm không tạo được vùng core, nó có thể là noise tạm thời và về sau thành border nếu một core khác phát hiện ra nó.
6. Tiếp tục đến khi mọi điểm đã được xét.

```mermaid
flowchart TD
    A["Chọn điểm p chưa xét"] --> B["Tìm N_eps(p)"]
    B --> C{"Có ít nhất min_samples điểm?"}
    C -->|Có| D["p là core; bắt đầu/mở rộng cụm"]
    D --> E["Duyệt các lân cận core; gắn border"]
    E --> F["Hoàn tất cụm liên thông mật độ"]
    C -->|Không| G["Chưa đủ core; noise tạm thời"]
    G --> H["Có thể được core khác nhận làm border"]
    F --> I["Tiếp tục đến khi hết điểm"]
    H --> I
```

**DBSCAN không dùng quy tắc “tìm đúng hai cụm”**. Nếu cấu hình quá chặt, gần như mọi điểm có thể thành noise. Nếu cấu hình quá rộng, các nhóm có thể dính với nhau thành một cụm lớn.

## 3. Ca thực hành 1: nhóm hình chữ L và chữ U

### 3.1. Thiết kế bộ tọa độ hoàn toàn giả định

Ta có **26 điểm 2D** trong một hệ tọa độ không thứ nguyên. Đây là **hình học nhân tạo**, chỉ minh họa cách thuật toán nhận dạng hình dạng khác nhau; không có user thật và **không dùng tọa độ địa lý**.

**Nhóm L — 10 điểm:**

- Nhánh đứng: `(0,0),(0,1),(0,2),(0,3),(0,4),(0,5)`.
- Nhánh ngang nối vào gốc: `(1,0),(2,0),(3,0),(4,0)`.

**Nhóm U — 13 điểm:**

- Thành trái: `(10,0),(10,1),(10,2),(10,3),(10,4)`.
- Đáy nối sang phải: `(11,0),(12,0),(13,0),(14,0)`.
- Thành phải: `(14,1),(14,2),(14,3),(14,4)`.

**Ba điểm lẻ, được dùng như noise trong ví dụ:**

- `N01=(7,4)`.
- `N02=(7,5)`.
- `N03=(16,7)`.

Hai điểm `N01,N02` ở gần nhau (**khoảng cách 1**) nhưng chỉ có **hai điểm lân cận bao gồm bản thân**, không đủ thành core nếu `min_samples=3`.

### 3.2. Chọn metric và tham số để có thể tự kiểm chứng

Trong ví dụ duy nhất này:

\[
d(p,q)
=\sqrt{(p_x-q_x)^2+(p_y-q_y)^2}
\quad\text{(Euclidean)}.
\]

\[
\boxed{\varepsilon=1{,}05,\qquad min\_samples=3}.
\]

Vì các điểm cùng nhánh cách nhau **1**, còn điểm chéo cách `\sqrt2\approx1{,}414>1{,}05`:

- Những điểm **liền kề ngang hoặc dọc** cách nhau 1 được xem là láng giềng.
- Các điểm **chỉ chạm theo đường chéo** ở khoảng cách `\sqrt2` không nằm trong lân cận.
- Khoảng cách nhỏ nhất giữa các nhánh L và U lớn hơn `eps`, nên hai vùng **không bị kết nối**.
- N01/N02 không gần một core của L hoặc U trong `eps`.

**Lưu ý:** `eps=1,05` được chọn **cố ý theo hình học toy**, không phải một “tham số chuẩn” cho dữ liệu hành vi thuê bất động sản.

### 3.3. Xác định core và border bằng tay

Ở nhánh L:

- `L(0,0)` có bản thân cùng `(0,1)` và `(1,0)` trong bán kính 1,05 → **core**.
- `L(0,2)` có bản thân, `(0,1)`, `(0,3)` → **core**.
- `L(2,0)` có bản thân, `(1,0)`, `(3,0)` → **core**.
- Hai đầu `(0,5)` và `(4,0)` mỗi điểm chỉ có bản thân và một điểm hàng xóm trong `eps` → **border** vì chạm core ngay cạnh.

Vì mọi điểm còn lại của L nằm trên một chuỗi core liên thông, toàn bộ **10 điểm** thuộc **một cụm L**, gồm **8 core + 2 border**.

Ở nhánh U:

- Các vị trí ở giữa hai thành và đáy có ít nhất hai láng giềng trực giao (kể cả góc đáy) → **core**.
- Hai đầu trên `(10,4)` và `(14,4)` mỗi đầu chỉ có một láng giềng khác trong `eps` → **border**.
- Các core trên hai thành được nối qua đáy → **một cụm U**, gồm **11 core + 2 border**.

Với N01/N02:

\[
N_{1.05}(N01)=\{N01,N02\},
\]

\[
N_{1.05}(N02)=\{N02,N01\}.
\]

Mỗi tập chỉ có **2 điểm `<3`**, và không gần core nào khác. N03 nằm lẻ xa các nhóm. Vậy **cả ba là noise** ở cấu hình này.

### 3.4. Kết quả dự kiến

| Loại điểm | Số điểm | Ý nghĩa |
|---|---:|---|
| **Cụm L** | **10** | 8 core + 2 border; hình chữ L |
| **Cụm U** | **13** | 11 core + 2 border; hình chữ U |
| **Noise** | **3** | N01, N02, N03 |
| **Tổng** | **26** | 10 + 13 + 3 |

\[
\#core=8+11=\boxed{19},\quad
\#border=2+2=\boxed{4},\quad
\#noise=\boxed{3}.
\]

Và:

\[
19+4+3=\boxed{26}.
\]

**Tỷ lệ noise trong toy:**

\[
\frac3{26}\approx\boxed{11{,}54\%}.
\]

**Số cụm không tính noise là 2.** Trong `scikit-learn`, các nhãn có thể là `0`, `1`, còn noise là `−1`; ý nghĩa cụm **không phụ thuộc số nhãn**, ví dụ đổi nhãn 0↔1 vẫn là cùng phân hoạch.

### 3.5. Vì sao không gọi N01/N02 là “lỗi”?

Hai người dùng giả định N01/N02 có hành vi gần nhau nhưng **không có đủ hàng xóm để tạo vùng mật độ theo `m=3`**. Nếu thu thêm các điểm cùng khu vực, họ có thể được nhận vào một cụm mới hoặc vùng hiện hữu. Nếu tăng `eps`, họ cũng có thể đổi nhãn.

Vì vậy nên gọi họ là **“điểm chưa thuộc cụm theo cấu hình DBSCAN hiện tại”**. Chỉ gọi lỗi dữ liệu khi đã kiểm tra bằng chứng độc lập, chẳng hạn dấu hiệu bot/test, join sai, giá trị vô lý hoặc telemetry lỗi.

### 3.6. Hình dạng thay đổi có ý nghĩa gì khi diễn giải?

Trong dữ liệu 2D toy, trọng tâm của L là:

\[
\bar x_L=\frac{0\cdot6+(1+2+3+4)}{10}=1,
\qquad
\bar y_L=\frac{0+1+2+3+4+5}{10}=1{,}5.
\]

Trọng tâm U là:

\[
\bar x_U=\frac{156}{13}=12,\qquad
\bar y_U=\frac{20}{13}\approx1{,}538.
\]

Tâm `(12,1,538)` **nằm ở khoảng trống bên trong chữ U**. Nó không phải “một thành viên điển hình” của U. Khi mô tả segment, hãy xem **dải đặc trưng, medoid hoặc các điểm đại diện thực, hoạt động ở hai nhánh**, và tránh gán một hành vi nghiệp vụ chỉ từ tâm.

### 3.7. Điều gì sẽ xảy ra nếu thay eps?

Với cùng dữ liệu:

- Nếu `eps<1`, **các điểm cách nhau 1 không còn kết nối**; nhiều điểm có thể thành noise vì lân cận không đủ lớn.
- Ở `eps=1,05`, các nhánh được kết nối theo bước cạnh 1.
- Nếu `eps` tăng rất lớn, **các vùng vốn tách biệt có thể được nối qua noise/bridge** thành một cụm, thậm chí gần như tất cả điểm trở thành một cụm.

**Không kết luận “eps lớn hơn luôn tốt hơn vì giảm noise”.** Giảm noise bằng cách nối các nhóm không liên quan có thể làm segmentation kém hữu ích.

## 4. Ca thực hành 2: hai vòng tròn đồng tâm

### 4.1. Khi hai cụm có tâm trùng nhau

Để thấy rõ **khác biệt giữa phân chia theo tâm và phân chia theo mật độ**, ta tạo **hai vòng điểm đồng tâm**, là một tình huống độc lập với 26 điểm L/U:

- **Vòng trong:** 16 điểm trên bán kính `r=2`.
- **Vòng ngoài:** 32 điểm trên bán kính `r=5`.
- **Noise:** hai điểm `(0,0)` và `(8,0)`.
- Tâm vòng đều ở `(0,0)`, nhưng các **điểm dữ liệu** nằm dọc các đường tròn.

Hai vòng có hình dạng **không lồi** theo cách dữ liệu phân bố. Khoảng cách theo bán kính giữa hai vòng là `5-2=3`.

### 4.2. Khoảng cách các điểm kề nhau

Với `n` điểm phân bố đều trên đường tròn bán kính `r`, khoảng cách dây cung giữa hai điểm kề:

\[
d_{\mathrm{adjacent}}
=2r\sin\left(\frac{\pi}{n}\right).
\]

Vòng trong:

\[
d_{in}=4\sin(\pi/16)\approx\boxed{0{,}780}.
\]

Vòng ngoài:

\[
d_{out}=10\sin(\pi/32)\approx\boxed{0{,}980}.
\]

Chọn `eps=1,25`, `min_samples=3`:

- Mỗi điểm trên từng vòng có **bản thân và hai điểm kề** trong `eps` → đều là **core**.
- Khoảng cách xuyên giữa hai vòng **ít nhất 3 > 1,25** → không có đường liên thông mật độ nối hai vòng.
- Điểm `(0,0)` cách vòng trong 2 >1,25, còn `(8,0)` cách điểm vòng ngoài gần nhất `(5,0)` là 3 >1,25 → hai điểm đó không thuộc cụm.

### 4.3. Kết quả cấu hình vòng tròn

| Nhóm | Số điểm | Loại |
|---|---:|---|
| Vòng trong | **16** | Core của cụm thứ nhất |
| Vòng ngoài | **32** | Core của cụm thứ hai |
| Điểm lẻ | **2** | Noise |
| **Tổng** | **50** | 16 + 32 + 2 |

Trong ví dụ này **48 điểm là core**, **0 border**, **2 noise**. Hai vòng tách biệt mặc dù có **cùng tâm hình học**.

### 4.4. Vì sao K-means với K=2 không tách đúng hai vòng?

K-means với **hai tâm** chia không gian Euclidean thành hai vùng Voronoi; biên giữa hai vùng là một **đường thẳng** trong 2D. Nhưng một vòng nằm **bao quanh hoàn toàn** vòng kia: không có một đường thẳng đơn lẻ nào có thể xếp **toàn bộ vòng trong** về một phía và **toàn bộ vòng ngoài** về phía còn lại.

Vì thế, với `K=2` và metric Euclidean gốc, K-means **không thể biểu diễn chính xác nhãn “vòng trong vs vòng ngoài”** bằng một phân hoạch theo khoảng cách tới hai tâm, dù các nhãn số hay khởi tạo được đổi thế nào. DBSCAN tách được hai vùng mật độ liên thông dưới cấu hình này.

**Lưu ý:** Đây là **hạn chế của mô hình hình học** trên ví dụ được dựng, không phải khẳng định K-means luôn thất bại với mọi nhóm phi lồi. Khi hai nhóm L/U ở rất xa nhau, K-means với `K=2` cũng có thể phân chúng thành hai phần hợp lý; sự khác biệt vẫn nằm ở **giả định hình dạng, cách xử lý noise và yêu cầu cho trước `K`**.

## 5. Chuẩn bị dữ liệu cho phân khúc người dùng thực tế

### 5.1. Khác hình dạng trong “không gian nào”?

Các cụm chữ L, chữ U và vòng tròn chỉ có ý nghĩa dưới **metric và hệ tọa độ đã chọn**. Trong dữ liệu sản phẩm, khoảng cách có thể được xây dựng từ:

- **Tần suất hoạt động** trong 30 ngày.
- **Số listing duy nhất đã xem**, số chủ nhà đã liên hệ.
- **Số yêu cầu thuê hợp lệ**.
- **Độ mới hoạt động** (*recency*, số ngày từ lần hoạt động cuối đến snapshot).
- **Độ đa dạng khu vực/loại nhà** đã quan tâm.
- **Giá trị hoặc phạm vi ngân sách thuê** nếu được phép dùng và có đơn vị chuẩn.
- **Thời gian từ xem listing tới liên hệ**.

Không nên dùng trực tiếp tất cả biến chỉ vì chúng có sẵn. Đặc trưng phải phục vụ **câu hỏi phân khúc** và có ý nghĩa về khoảng cách. Đặc biệt:

- `user_id` là **khóa**, không phải đặc trưng số.
- `registered_at` không tự là một vector metric nếu chưa định nghĩa cách sử dụng.
- `payment_amount` có thể có ngoại lệ lớn, nhiều tiền tệ và bị ảnh hưởng bởi số lượng đơn.
- Trường **kết quả sau chiến dịch** không được đưa vào đặc trưng **trước can thiệp** khi dùng phân khúc để nhắm mục tiêu chiến dịch.

### 5.2. Chốt snapshot và cửa sổ quan sát

Ví dụ một kế hoạch phân khúc:

> “Tại **2026-11-01 00:00 +07**, dùng dữ liệu 30 ngày trước snapshot để mô tả người dùng có đủ điều kiện, phân cụm theo tần suất xem listing, số lần liên hệ, độ mới hoạt động và số booking đã gửi trước snapshot.”

Với cửa sổ `[snapshot-30\text{ ngày},snapshot)`:

- **Đầu cửa sổ** được tính, **thời điểm snapshot** không được tính.
- Dùng sự kiện có timestamp **trước snapshot**, không nhìn vào hành vi tháng sau.
- Chỉ kết hợp những nguồn có ingestion đủ trưởng thành cho snapshot đã công bố.
- Giữ lại **người không có event trong cửa sổ** nếu họ thuộc population có ý nghĩa, thay vì tạo bảng chỉ gồm người hoạt động rồi gọi là “toàn bộ người dùng”.

**Cửa sổ 30 ngày trong ví dụ feature engineering độc lập với tọa độ L/U và hai vòng tròn.** Không dùng nó để suy ra từ 26 điểm hình học có bao nhiêu booking.

### 5.3. Chọn population trước khi phân cụm

Hai câu hỏi khác nhau:

1. “Phân khúc **người đã hoạt động trong 30 ngày** để cá nhân hóa tìm kiếm.”
2. “Phân khúc **tất cả tài khoản đủ điều kiện** để phát hiện người mới, dormant và người hoạt động.”

Nếu truy vấn features bắt đầu bằng **INNER JOIN** vào event log 30 ngày, những user **không có event** bị mất hoàn toàn. Với câu hỏi thứ hai, phải xuất phát từ **bảng tài khoản đủ điều kiện**, sau đó **LEFT JOIN** các feature aggregates.

Đồng thời, một user không phát event có thể:

- Chưa có hoạt động (**0 lượt tương tác** thật).
- Bị mất event do tracking lỗi (**missing**).
- Thuộc sản phẩm/tenant không được instrument.

**Không dùng `COALESCE(x,0)` cho mọi biến một cách tự động**. Số event hợp lệ bằng 0 khác với không thể quan sát biến đó.

### 5.4. Những biến dễ làm một chiều áp đảo

Giả sử hai đặc trưng:

| User | Listing views 30d | Contacts 30d |
|---|---:|---:|
| A | 100 | 1 |
| B | 110 | 1 |
| C | 100 | 5 |

Nếu dùng Euclidean gốc:

\[
d(A,B)=\sqrt{(110-100)^2+(1-1)^2}=\boxed{10},
\]

\[
d(A,C)=\sqrt{(100-100)^2+(5-1)^2}=\boxed{4}.
\]

Theo metric gốc, khác **4 lần liên hệ** nhỏ hơn khác **10 lượt xem**, nhưng không có bằng chứng nghiệp vụ rằng 10 views quan trọng hơn 4 contacts. Sau khi đổi thang hay chọn trọng số, thứ tự gần/xa có thể đảo.

**DBSCAN không bất biến với cách co giãn từng chiều đặc trưng.** `eps` chỉ có nghĩa khi **đơn vị và biến đổi của X đã được xác định**.

### 5.5. Chuẩn hóa và biến đổi phân phối lệch

Một pipeline thường cân nhắc:

1. Kiểm tra **đơn vị đo và outlier** (views, contacts, tiền, recency).
2. Nếu các số đếm lệch phải mạnh, cân nhắc `log1p(x)` với `x≥0` để giảm ảnh hưởng giá trị rất lớn.
3. Chuẩn hóa bằng `StandardScaler` (mean/SD) hoặc `RobustScaler` (median/IQR) tùy dạng phân phối và nhu cầu.
4. Xác định feature weights có lý do nghiệp vụ, nếu có.
5. Đánh giá phân phối và khoảng cách **sau biến đổi**, vì điểm gần/xa đã đổi.
6. Chọn lại `eps` **trên không gian sau chuẩn hóa**, không dùng `eps` trên tọa độ cũ.

**Đừng chuẩn hóa dựa trên toàn bộ dữ liệu trước/sau thời điểm sử dụng nếu cần đánh giá ngoài mẫu theo thời gian.** Đối với segmentation hỗ trợ can thiệp tại thời điểm `T`, thống kê fit scaler và các features phải được xây trên dữ liệu hợp lệ ở `T`; holdout/test dùng để đánh giá không được rò rỉ vào phép chọn tham số.

### 5.6. Dữ liệu loại và metric khác Euclidean

Nếu đặc trưng có cả số và loại:

- One-hot encoding có thể tăng rất nhiều chiều và khiến khoảng cách Euclidean khó diễn giải.
- Jaccard phù hợp hơn trong vài bài toán tập hợp/binary features.
- Hamming có ý nghĩa với những vector phân loại/binary đã được thiết kế phù hợp.
- Gower hoặc metric hỗn hợp có thể hữu ích khi cần xử lý cả số/loại; phải kiểm tra khả năng triển khai và chi phí tính ma trận.
- Cosine distance có thể phù hợp với một số **embedding**, nhưng ý nghĩa “mật độ trong metric” vẫn cần xác nhận.

Với `metric='precomputed'`, DBSCAN cần một **ma trận khoảng cách phù hợp** theo API thư viện; ma trận dày `n\times n` có thể tốn `O(n^2)` bộ nhớ. **Không mặc định metric hỗn hợp tự biến dữ liệu thành phân khúc có nghĩa.**

### 5.7. Dữ liệu nhiều chiều và giảm chiều

Trong không gian rất nhiều chiều:

- Khoảng cách giữa các điểm có thể ít phân biệt hơn (*distance concentration*).
- Bán kính `eps` khó chọn.
- Mật độ Euclidean ở vài chục/hàng trăm chiều khác đáng kể 2D toy.
- UMAP/t-SNE có thể làm biến dạng khoảng cách hoặc mật độ.

**Không nên phân cụm trên hình UMAP 2D chỉ vì nó có vẻ xuất hiện hai “đám mây”.** Nếu dùng embedding/reduction để clustering, hãy nêu rõ đó là **không gian biến đổi**, kiểm tra tính ổn định và lựa chọn tham số của phép chiếu. **PCA** giữ các hướng phương sai tuyến tính, nhưng không nhất thiết giữ kết nối mật độ phi tuyến.

## 6. Chọn `eps` và `min_samples` có lý do

### 6.1. `min_samples` quyết định thế nào là “đủ đông”

Với `min_samples=3`, chỉ cần bản thân và hai láng giềng khác trong `eps`. Khi tăng `min_samples`:

- Một vùng cần **nhiều điểm hơn trong cùng bán kính** để tạo core.
- Các điểm thưa dễ thành border/noise.
- Những vùng đủ dày vẫn có thể giữ core.

Một gợi ý khởi đầu hay gặp là thử `min_samples` bằng hoặc lớn hơn `d+1` với `d` là số chiều, nhưng **đây không phải định luật tối ưu**. Với dữ liệu có trọng số, nhiều chiều, phương sai khác nhau hoặc khoảng cách phi Euclidean, cần chọn dựa trên số liệu và yêu cầu ứng dụng.

### 6.2. `eps` là bán kính “gần nhau” sau scaling

Với `eps` nhỏ:

- Nhiều điểm không đủ hàng xóm thành core.
- Cụm có thể bị phân mảnh hoặc mất hoàn toàn.
- Noise fraction thường tăng (không nhất thiết đơn điệu theo mọi số liệu tổng hợp nếu thay cấu hình khác).

Với `eps` lớn:

- Các điểm dễ có nhiều hàng xóm.
- Các cụm có thể bị **nối bởi một chuỗi điểm dày**, làm mất phân biệt.
- Noise giảm nhưng ranh giới nhóm có thể không còn hữu ích.

**`eps` không phải tỷ lệ phần trăm và không có nghĩa độc lập với metric/scaler.** `eps=1` trên dữ liệu chuẩn hóa không thể so trực tiếp với `eps=1` trên dữ liệu đếm booking gốc.

### 6.3. K-distance plot

Một công cụ tìm vùng tham số ứng viên là:

1. Cố định `min_samples=m`.
2. Với mỗi điểm, tính **khoảng cách đến láng giềng thứ `m` khi tính cả chính nó**, phù hợp quy ước DBSCAN của thư viện.
3. Sắp xếp các khoảng cách ấy tăng dần.
4. Xem vùng **độ dốc thay đổi rõ** (*knee/elbow*) như một ứng viên cho `eps`.
5. Chạy thử một dải `eps` xung quanh, kết hợp kiểm tra cụm, noise, stability và tính diễn giải.

Trong bộ L/U với `m=3`:

- Core có đủ hai điểm khác cách 1, nên **k-distance của core là 1** hoặc nhỏ hơn (trong toy là 1).
- Các đầu biên chỉ có một láng giềng khác cách 1; điểm khác tiếp theo cách 2 → **k-distance = 2** ở các đầu thẳng.
- N01/N02 có hai điểm lân cận tính cả mình nhưng thiếu điểm thứ ba trong `eps`; k-distance cao hơn 1,05.

Do đó một vùng chọn `eps` gần 1 có thể giữ các chuỗi core và chỉ gắn endpoint làm border. **Tuy nhiên**, đây là dữ liệu sắp đặt. Với dữ liệu thật, biểu đồ có thể không có elbow rõ, hoặc có nhiều elbow vì **mật độ nhiều cấp**.

### 6.4. Quy trình sensitivity grid

Một grid nhỏ minh họa:

| Thí nghiệm | `eps` | `min_samples` | Cần xem |
|---|---:|---:|---|
| A | 0,85 | 3 | Core có còn hay phần lớn thành noise? |
| B | **1,05** | **3** | Có 2 cụm L/U, noise 3 theo toy? |
| C | 1,30 | 3 | Các liên kết chéo mới có làm thay đổi nhãn? |
| D | 1,05 | 4 | Core bị mất ở vị trí nhánh mảnh nào? |
| E | 1,50 | 4 | Việc tăng eps bù lại yêu cầu min_samples ra sao? |

**Bảng này là danh sách cấu hình thử, không phải kết quả tính sẵn** cho A/C/D/E. Cần chạy phân cụm và ghi metrics thực của từng cấu hình trước khi so sánh; không suy số cụm từ cảm giác.

Đối với dữ liệu thật, ghi:

- Số cụm (không tính noise).
- Tỷ lệ noise và số user còn được phân cụm.
- Kích thước các cụm; cụm nhỏ nhất/lớn nhất.
- Tính ổn định nhãn dưới bootstrap, subsampling, thay đổi tham số và thời điểm snapshot.
- Độ khác nhau của các cụm trên **features gốc**.
- Một kiểm tra ngoại mẫu/giá trị kinh doanh khi mục tiêu là hành động.

### 6.5. Khoảng cách và “density bridge”

Một nhóm người dùng có thể được nối với nhóm khác qua một **dải điểm trung gian**. Nếu nhiều điểm trên dải đủ core, DBSCAN có thể ghép hai nhóm thành một cụm theo **density-connectivity** dù các đầu nhóm ở rất xa nhau.

Vì vậy:

> “Các nhóm khá xa nhau về hai đầu” **không đủ** để bảo đảm DBSCAN tách riêng; cần xem **chuỗi điểm nối** và mật độ của nó.

Ngược lại, một nhóm hình chữ U dài có thể được giữ nguyên nhờ chuỗi core dọc hai thành và đáy, dù hai đầu trên của U cách xa nhau.

## 7. Hình dạng khác nhau và mật độ khác nhau là hai bài toán

### 7.1. Non-convex shape chưa chắc là varying density

**Bộ chữ L/U** được thiết kế với các bước liền kề bằng 1 và cùng ngưỡng lõi `min_samples=3`. Nó cho thấy **khả năng nối những hình dạng cong/gấp khúc** mà không cần tâm cụm ở giữa.

**Bộ hai vòng tròn** cũng dùng chuỗi điểm đủ gần để tạo hai vòng tách biệt.

Hai bộ này **chủ yếu minh họa hình dạng**, không chứng minh DBSCAN xử lý tốt mọi tình huống mật độ không đồng đều.

### 7.2. Một eps chung có thể không hợp cho nhóm dày và nhóm thưa

Giả sử một không gian đã chuẩn hóa có:

- Nhóm A: điểm cách nhau điển hình khoảng **0,1–0,2**.
- Nhóm B: điểm cách nhau điển hình khoảng **0,8–1,1**.
- Một dải điểm lẻ nằm giữa hai nhóm.

Nếu chọn `eps=0,25` để tách A, B có thể không đủ láng giềng thành core và bị gắn noise.

Nếu chọn `eps=1,2` để khôi phục B, A có thể mở rộng/nối với dải trung gian, tạo **một cụm quá lớn** hoặc mất ranh giới mong muốn.

**Đây là tình huống giả định riêng**, không thêm điểm vào bộ L/U. Mục đích: **một `eps` toàn cục là hạn chế thực tế của DBSCAN** khi các nhóm có mật độ rất khác nhau.

### 7.3. HDBSCAN: mật độ thay đổi theo cấp

**HDBSCAN** (hierarchical density-based spatial clustering of applications with noise) mở rộng ý tưởng DBSCAN bằng cách xét cấu trúc mật độ ở **nhiều thang** và chọn những cụm ổn định trong cây phân cấp.

Các khái niệm thường gặp:

- `min_cluster_size`: kích thước cụm tối thiểu mong muốn.
- `min_samples`: độ bảo thủ của đánh giá mật độ/lõi, với chi tiết mặc định tùy thư viện.
- **Cluster stability**: mức độ một cụm tồn tại ổn định qua những mức mật độ của phân cấp.
- **Noise/uncertain membership**: một số điểm có thể không được gán vào cụm ổn định.

Ưu điểm thường thấy là **không phải chọn duy nhất một bán kính eps toàn cục** giống DBSCAN cơ bản. Hạn chế:

- **Không tự giải quyết mọi chênh lệch mật độ**, nhất là hai cụm quá gần/độ đậm tương phản mạnh.
- Nhãn kết quả vẫn phụ thuộc metric, scaling và các tham số.
- Tùy thư viện có thể có **membership strength/probability**; đó là độ tin cậy theo cấu trúc thuật toán, **không mặc định là xác suất người dùng thuộc một phân khúc kinh doanh thật**.
- Cần kiểm tra stability và kích thước cụm, không gọi HDBSCAN là “tự tìm số cụm đúng” như một bảo đảm.

### 7.4. OPTICS: xem cấu trúc lân cận ở nhiều bán kính

**OPTICS** (*Ordering Points To Identify the Clustering Structure*) tạo thứ tự điểm và các giá trị **reachability distance**, hỗ trợ phát hiện cấu trúc vùng dày/thưa qua nhiều ngưỡng.

- **Reachability plot** có thể có các vùng trũng biểu thị cấu trúc cụm ở những mức độ mật độ.
- Có thể **trích cụm** theo `xi` hoặc một ngưỡng `eps` tùy phương pháp.
- Không nên diễn giải chiều cao reachability như “xác suất cùng phân khúc”.
- Vẫn phải kiểm tra distance metric, min_samples, khả năng mở rộng và độ ổn định.

OPTICS hữu ích khi cần **khám phá cấu trúc mật độ** thay vì chọn một eps ngay từ đầu. Nó không tự cung cấp nhãn nghiệp vụ.

### 7.5. Khi nào chọn phương pháp nào?

| Dữ liệu / mục tiêu | Hướng thử đầu | Lưu ý |
|---|---|---|
| Hai vòng hoặc hai nhánh cong, mật độ tương đối đồng đều | **DBSCAN** | Tuning eps, min_samples, noise rõ. |
| Các cụm hình cầu/gọn, cần gán mọi điểm và tâm đại diện | **K-means** | Có thể không phù hợp shape phi lồi, nhạy outlier. |
| Nhiều nhóm có độ dày khác nhau, chưa rõ một eps | **HDBSCAN** | Cần chọn min_cluster_size, min_samples, metric; xem stability. |
| Muốn khám phá nhiều ngưỡng mật độ | **OPTICS** | Xem reachability plot và cách trích cụm. |
| High-dimensional embeddings có metric riêng | Thử trên metric có nghĩa, giảm chiều có kiểm chứng | Tránh coi khoảng cách 2D UMAP là sự thật. |
| Dữ liệu loại/hỗn hợp | Chọn metric hoặc phương pháp phù hợp loại biến | Không vội đưa vào Euclidean gốc. |
| Phân nhóm dùng cho can thiệp sản phẩm | So mô hình + kiểm tra stability và outcome | Cụm đẹp chưa đủ để hành động. |

**Không chọn HDBSCAN/OPTICS chỉ vì tên phức tạp hơn.** Đầu tiên cần kiểm chứng *“một người gần người khác”* có nghĩa gì trong không gian đặc trưng.

## 8. Đánh giá phân cụm: không chỉ nhìn số cụm

### 8.1. Kiểm tra sanity về toán học

Với DBSCAN:

\[
n=
\sum_{k\in\mathrm{clusters}} n_k+n_{\mathrm{noise}}.
\]

Trong toy L/U:

\[
26=10+13+3.
\]

Ngoài ra:

- Từng `user_id` được đưa vào thuật toán **một lần**, theo đúng grain.
- Tất cả điểm được gán **đúng một nhãn**, kể cả noise.
- Không có nhãn trùng cho cùng một row dữ liệu.
- Tỷ lệ noise được báo cùng `eps/min_samples/metric/scaler`.
- Nhãn số `0/1` không tự thể hiện thứ hạng.

### 8.2. Vì sao silhouette score có thể gây hiểu nhầm?

**Silhouette** dựa trên:

- `a(i)`: khoảng cách trung bình từ `i` tới những điểm **trong cùng cụm**.
- `b(i)`: khoảng cách trung bình nhỏ nhất tới một **cụm khác**.

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}
\]

trong các trường hợp định nghĩa hợp lệ.

Điểm số cao thường tốt khi cụm **gọn và tách nhau theo khoảng cách trung bình**, nhưng có thể **không ưu ái vòng tròn hoặc cụm dạng chữ U** — vì hai điểm cùng vòng nhưng ở hai phía đối diện có thể cách rất xa theo Euclidean.

**Không dùng silhouette thấp làm bằng chứng duy nhất rằng DBSCAN sai**, nhất là ở dữ liệu phi lồi. Cũng không được tính score mà không xử lý noise đúng, vì:

- Nếu chỉ còn **một cụm** (sau khi bỏ noise), silhouette **không xác định theo ý nghĩa so cụm**.
- Nếu có quá ít điểm hoặc mọi điểm là noise, score không đủ điều kiện.
- Gán noise thành **một “cụm thứ ba”** rồi báo silhouette mà không nói rõ sẽ đánh giá một vấn đề khác.

### 8.3. Những phép kiểm tra phù hợp hơn cho segmentation

Kết hợp:

1. **Topology/hình dạng:** đúng vùng liên thông, không tự nối những nhóm đáng ra tách.
2. **Stability:** thay `eps` một chút, thay `min_samples`, lấy mẫu con hoặc tăng ngày dữ liệu có đổi nhãn mạnh không?
3. **Coverage:** bao nhiêu user được gán cụm, bao nhiêu noise; có bỏ qua nhóm giá trị cao vì họ hiếm không?
4. **Cluster size:** số điểm mỗi cụm đủ để có hành động/đánh giá an toàn hay không.
5. **Feature profiles:** phân phối median/IQR/quantiles, sự khác nhau có ý nghĩa vận hành không?
6. **External validity:** nếu có nhãn tham chiếu hợp lệ, dùng ARI/AMI hoặc kiểm tra với outcome độc lập, không dùng chính feature để tự khẳng định lợi ích.
7. **Business actionability:** có chiến lược phục vụ phù hợp và guardrails cho từng nhóm không?

**Cluster stability không chứng minh causal effect.** Một cụm ổn định có thể phản ánh đặc trưng nhân khẩu/thiết bị hoặc cơ chế đo, không nhất thiết là nhu cầu thuê cần ưu tiên.

### 8.4. ARI chỉ khi có nhãn đối chiếu thực sự

**Adjusted Rand Index (ARI)** đo độ tương đồng giữa hai phân hoạch và **không phụ thuộc việc đổi tên nhãn cụm**. Nó hữu ích khi:

- So kết quả với **nhãn tham chiếu được xác minh**.
- So hai lần phân cụm trên **cùng tập điểm** (sau khi căn chỉnh user), để đánh giá stability.

Trong ví dụ hình học, ta **tự tạo nhãn thật** L/U/noise; ARI có thể bằng 1 khi DBSCAN phân hoạch đúng tất cả điểm, nhưng đó chỉ chứng minh **code tái tạo dữ liệu đã sắp đặt**. Không thể suy ra ARI bằng 1 với user thật, nơi không có “truth” L/U/Noise.

### 8.5. Noise không nên bị biến mất khỏi dashboard

Nếu có 10.000 user, 3.000 user noise:

- Một dashboard chỉ tường thuật 7.000 người đã gán cụm sẽ **không đại diện toàn population**.
- Trong nhóm 3.000 noise có thể có người dùng đặc biệt, tài khoản mới hay tracking lỗi.
- Phải báo **noise count/share và đặc trưng**; nếu cần chăm sóc họ, thiết kế một chiến lược riêng nhưng **không gắn nhãn “nguy hiểm”**.

**Đây là ví dụ minh họa độc lập**, không áp số lượng 10.000 vào 26 điểm toy.

### 8.6. Đánh giá ngoài mẫu và sử dụng điểm mới

DBSCAN tiêu chuẩn thường là **thuật toán fit trên tập điểm đang có**, không cung cấp `predict(X_new)` theo cách K-means lấy tâm và gán khoảng cách. Để vận hành phân khúc cho user mới:

- **Re-fit theo lịch** trên dữ liệu mới, kèm versioning để phát hiện cluster drift.
- Hoặc dùng một quy tắc **gán theo các core points đã lưu**, có metric và xử lý trường hợp không nằm gần core; đây là **quy tắc triển khai bổ sung**, không mặc định tương đương hoàn toàn với DBSCAN re-fit.
- HDBSCAN và một số thư viện có thể hỗ trợ **approximate prediction** trong điều kiện cụ thể, nhưng không thay phép đánh giá tính ổn định.

**Không gán mọi user mới vào cụm gần nhất** rồi tuyên bố “DBSCAN đã dự báo”. Họ có thể là noise hoặc vùng hành vi chưa có trong tập huấn luyện.

## 9. SQL PostgreSQL: chuẩn bị một hàng đặc trưng trên mỗi user

### 9.1. Đơn vị, nguồn và mốc phân tích

**Đây là SQL mô hình hóa dữ liệu sản phẩm minh họa, độc lập với hình học 26 điểm L/U và 50 điểm vòng tròn.** Nó giúp xây dựng đặc trưng có thể đưa vào phân cụm khi hệ thống thực sự có dữ liệu.

Giả sử có:

- Bảng `accounts`: `canonical_user_id`, `created_at`, `tenant_id`, `is_test`, `is_bot`, `is_deleted`.
- Bảng `product_events`: `canonical_user_id`, `tenant_id`, `event_id`, `event_name`, `event_at`, `ingested_at`, `listing_id`, `environment`.
- `event_at` và `ingested_at` là `TIMESTAMPTZ`.
- Các tên event **`listing_viewed`**, **`landlord_contacted`**, **`booking_requested`** có semantic contract rõ.
- `canonical_user_id` được quản lý theo chính sách định danh nhất quán và quyền truy cập hợp lệ.

Mốc giả định:

\[
T=\texttt{2026-11-01 00:00:00+07}.
\]

Cửa sổ hành vi:

\[
[T-30\text{ ngày},T).
\]

**SQL không trực tiếp gọi DBSCAN**. Nó tạo **bảng user-level features**, sau đó chuyển cho Python/R hoặc một thành phần phân tích phù hợp. Không chạy truy vấn trên production nếu chưa kiểm tra schema, hiệu năng và chính sách dữ liệu.

### 9.2. Kiểm tra khóa một user trước khi JOIN

```sql
-- Kiểm tra chính xác namespace được phép phân tích.
SELECT
    tenant_id,
    canonical_user_id,
    COUNT(*) AS account_rows
FROM accounts
WHERE tenant_id = :tenant_id
  AND created_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND is_test = FALSE
  AND is_bot = FALSE
  AND is_deleted = FALSE
GROUP BY tenant_id, canonical_user_id
HAVING COUNT(*) <> 1
ORDER BY account_rows DESC;
```

Nếu có kết quả, **bảng `accounts` không bảo đảm grain 1 user trong scope hiện tại**. Cần giải quyết duplicates/identity thay vì `SELECT DISTINCT` một cách tùy ý rồi che những thuộc tính xung đột.

**Trong SQL minh họa, `:tenant_id` là tham số được công cụ chạy query truyền vào**, không phải cú pháp literal được mọi SQL engine hỗ trợ.

### 9.3. Gom sự kiện rồi LEFT JOIN vào eligible accounts

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-01 00:00:00+07'
            AS snapshot_at,
        TIMESTAMPTZ '2026-11-03 00:00:00+07'
            AS ingest_cutoff_at
),
eligible_users AS (
    SELECT
        a.tenant_id,
        a.canonical_user_id AS user_id,
        a.created_at
    FROM accounts a
    CROSS JOIN params p
    WHERE a.tenant_id = :tenant_id
      AND a.created_at < p.snapshot_at
      AND a.is_test = FALSE
      AND a.is_bot = FALSE
      AND a.is_deleted = FALSE
),
valid_events AS (
    SELECT
        e.tenant_id,
        e.canonical_user_id AS user_id,
        e.event_name,
        e.event_at,
        e.listing_id
    FROM product_events e
    CROSS JOIN params p
    WHERE e.tenant_id = :tenant_id
      AND e.environment = 'production'
      AND e.canonical_user_id IS NOT NULL
      AND e.event_name IN (
          'listing_viewed',
          'landlord_contacted',
          'booking_requested'
      )
      AND e.event_at >=
          p.snapshot_at - INTERVAL '30 days'
      AND e.event_at < p.snapshot_at
      AND e.ingested_at <= p.ingest_cutoff_at
),
event_features AS (
    SELECT
        tenant_id,
        user_id,
        COUNT(*) FILTER (
            WHERE event_name = 'listing_viewed'
        ) AS listing_views_30d,
        COUNT(DISTINCT listing_id) FILTER (
            WHERE event_name = 'listing_viewed'
        ) AS unique_listings_30d,
        COUNT(*) FILTER (
            WHERE event_name = 'landlord_contacted'
        ) AS landlord_contacts_30d,
        COUNT(*) FILTER (
            WHERE event_name = 'booking_requested'
        ) AS booking_requests_30d,
        MAX(event_at) AS last_qualified_event_at
    FROM valid_events
    GROUP BY tenant_id, user_id
)
SELECT
    u.tenant_id,
    u.user_id,
    COALESCE(f.listing_views_30d,0)
        AS listing_views_30d,
    COALESCE(f.unique_listings_30d,0)
        AS unique_listings_30d,
    COALESCE(f.landlord_contacts_30d,0)
        AS landlord_contacts_30d,
    COALESCE(f.booking_requests_30d,0)
        AS booking_requests_30d,
    CASE
        WHEN f.last_qualified_event_at IS NOT NULL
        THEN EXTRACT(
            EPOCH FROM (
                p.snapshot_at - f.last_qualified_event_at
            )
        )/86400.0
        ELSE NULL
    END AS recency_days_in_window,
    CASE
        WHEN f.user_id IS NULL THEN TRUE
        ELSE FALSE
    END AS no_qualified_event_in_window
FROM eligible_users u
CROSS JOIN params p
LEFT JOIN event_features f
  ON f.tenant_id = u.tenant_id
 AND f.user_id = u.user_id
ORDER BY u.user_id;
```

**Vì sao truy vấn này giữ đúng grain?**

- `eligible_users` được giả định đã được kiểm tra **một dòng mỗi user/tenant**.
- `event_features` đã `GROUP BY tenant_id,user_id`, nên **một dòng mỗi user**.
- `LEFT JOIN` không làm mất người **không phát event**.
- Không JOIN trực tiếp từng event vào account rồi đếm `COUNT(*)`.

**Ý nghĩa cột `recency_days_in_window`:** Đây là số ngày từ hoạt động đủ điều kiện **gần nhất trong cửa sổ 30 ngày** tới snapshot. Nếu user không có event trong cửa sổ, cột bằng **NULL**, không phải 0 ngày. Muốn có *true last active age* cho user dormant lâu hơn 30 ngày phải tính từ **lịch sử toàn bộ** hoặc một bảng `last_active_at` đáng tin, **không được ép null thành 0**.

**Cảnh báo QA:** Phép `COUNT(*)` trong event aggregate giả định sự kiện đã được dedup phù hợp và không bị nhân do webhook/SDK retry. Nếu không, số hành động bị phồng dù mỗi user vẫn chỉ có một hàng.

### 9.4. Tách event duplicate, missing và actual zero

Kiểm tra retry nếu `event_id` có mặt:

```sql
SELECT
    tenant_id,
    event_id,
    COUNT(*) AS physical_rows,
    COUNT(DISTINCT (
        canonical_user_id, event_name, event_at, listing_id
    )) AS distinct_key_payloads
FROM product_events
WHERE tenant_id = :tenant_id
  AND event_name IN (
      'listing_viewed',
      'landlord_contacted',
      'booking_requested'
  )
  AND event_id IS NOT NULL
  AND event_at >=
      TIMESTAMPTZ '2026-10-02 00:00:00+07'
  AND event_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY tenant_id, event_id
HAVING COUNT(*) > 1
ORDER BY physical_rows DESC;
```

**Phạm vi 02/10–01/11 là 30 ngày theo lịch** trong ví dụ, không phải “toàn bộ tháng 10”. Cần dùng cùng cửa sổ với bảng đặc trưng, đồng thời kiểm tra `ingested_at`/environment nếu so chính xác với `valid_events` ở mục 9.3. **Không coi mọi duplicate `event_id` là cùng payload**; nếu payload khác, cần điều tra collision.

### 9.5. Feature table mẫu để đọc đúng dữ liệu

Ví dụ độc lập từ bộ L/U, chỉ minh họa cách hiểu schema:

| user_id | listing_views_30d | contacts_30d | booking_requests_30d | recency_days_in_window |
|---|---:|---:|---:|---:|
| U01 | 40 | 5 | 2 | 1 |
| U02 | 8 | 0 | 0 | 12 |
| U03 | 0 | 0 | 0 | **NULL** |
| U04 | 65 | 12 | 3 | 0,5 |

**Bảng bốn user này là ví dụ riêng về feature meaning**, không phải dữ liệu dùng để rút ra số cụm L/U. Nó chưa đủ để khẳng định có bốn phân khúc hay chọn eps.

## 10. Python/scikit-learn: dựng và phân cụm L/U

### 10.1. Tạo tọa độ đúng 26 điểm

Đoạn mã Python dưới là **self-contained** nếu có `numpy`, `pandas`, `matplotlib` và `scikit-learn`. Chạy các đoạn theo thứ tự. Các `assert` là **kết quả kỳ vọng suy ra từ hình học toy**, không phải tuyên bố đã chạy kiểm thử trên một máy sản xuất.

```python
import numpy as np
import pandas as pd

from sklearn.cluster import DBSCAN
from sklearn.metrics import adjusted_rand_score

# Chữ L: 6 điểm nhánh đứng + 4 điểm nhánh ngang.
L_vertical = [(0.0, float(y)) for y in range(6)]
L_horizontal = [(float(x), 0.0) for x in range(1, 5)]
L_points = L_vertical + L_horizontal

# Chữ U: 5 điểm thành trái, 4 điểm đáy, 4 điểm thành phải.
U_left = [(10.0, float(y)) for y in range(5)]
U_bottom = [(float(x), 0.0) for x in range(11, 15)]
U_right = [(14.0, float(y)) for y in range(1, 5)]
U_points = U_left + U_bottom + U_right

noise_points = [(7.0, 4.0), (7.0, 5.0), (16.0, 7.0)]

X = np.asarray(
    L_points + U_points + noise_points,
    dtype=float,
)
ground_truth_for_toy = (
    ["L"] * len(L_points)
    + ["U"] * len(U_points)
    + ["noise"] * len(noise_points)
)

assert X.shape == (26, 2)
assert len(L_points) == 10
assert len(U_points) == 13
assert len(noise_points) == 3
assert len(set(map(tuple, X))) == 26
assert np.isfinite(X).all()

print("L:", len(L_points))
print("U:", len(U_points))
print("Noise candidates:", len(noise_points))
```

**Tọa độ được tạo theo các nhóm để học và kiểm tra.** Trong sử dụng không giám sát thực tế, không có `ground_truth_for_toy` sẵn. Không dùng nhãn do mình tạo để “chứng minh” chất lượng phân khúc người dùng thật.

### 10.2. DBSCAN với eps=1,05 và min_samples=3

```python
model = DBSCAN(
    eps=1.05,
    min_samples=3,
    metric="euclidean",
)
model.fit(X)

labels = model.labels_
core_index = set(
    model.core_sample_indices_.tolist()
)
core_mask = np.array([
    i in core_index for i in range(len(X))
])
noise_mask = labels == -1
border_mask = (labels != -1) & (~core_mask)

# Không phụ thuộc nhãn 0 hay 1 được gán cho L/U.
cluster_ids = sorted(set(labels) - {-1})
cluster_sizes = sorted(
    [int((labels == c).sum()) for c in cluster_ids]
)

assert len(cluster_ids) == 2
assert cluster_sizes == [10, 13]
assert int(core_mask.sum()) == 19
assert int(border_mask.sum()) == 4
assert int(noise_mask.sum()) == 3
assert 19 + 4 + 3 == 26
assert set(map(tuple, X[noise_mask])) == {
    (7.0, 4.0), (7.0, 5.0), (16.0, 7.0)
}

# Vì tọa độ được thiết kế đúng hai cụm + noise,
# các nhãn toy được tái hiện hoàn toàn (bất kể số nhãn).
assert np.isclose(
    adjusted_rand_score(
        ground_truth_for_toy, labels
    ),
    1.0,
)

print({
    "clusters_excluding_noise": len(cluster_ids),
    "cluster_sizes": cluster_sizes,
    "core_points": int(core_mask.sum()),
    "border_points": int(border_mask.sum()),
    "noise_points": int(noise_mask.sum()),
    "noise_rate": float(noise_mask.mean()),
})
```

**Kết quả mong đợi:** **2 cụm 10 và 13**, **19 core**, **4 border**, **3 noise**, **noise rate≈11,54%**. Nhãn số của hai cụm chỉ là ID thuật toán; không có thứ tự “tốt/xấu”.

### 10.3. Kiểm tra lân cận theo tay từ tọa độ

```python
from sklearn.metrics import pairwise_distances

D = pairwise_distances(X, metric="euclidean")
N = (D <= 1.05).sum(axis=1)  # Tính cả chính mình.

assert np.all(np.diag(D) < 1e-10)
assert (N[core_mask] >= 3).all()
assert (N[border_mask] < 3).all()
assert (N[noise_mask] < 3).all()
assert int(np.sum(N >= 3)) == 19

# Hai đầu của L: (0,5) và (4,0) là border.
point_to_index = {
    tuple(point): i for i, point in enumerate(X)
}
assert border_mask[point_to_index[(0.0, 5.0)]]
assert border_mask[point_to_index[(4.0, 0.0)]]
assert border_mask[point_to_index[(10.0, 4.0)]]
assert border_mask[point_to_index[(14.0, 4.0)]]

# N01 và N02 là láng giềng của nhau nhưng thiếu core.
i1 = point_to_index[(7.0, 4.0)]
i2 = point_to_index[(7.0, 5.0)]
assert np.isclose(D[i1, i2], 1.0)
assert N[i1] == N[i2] == 2

print("Distribution of neighborhood sizes:")
print(pd.Series(N).value_counts().sort_index())
```

**Không dùng `N_i<min_samples` để tuyên bố tất cả điểm là noise:** những điểm chưa đủ core **vẫn có thể là border** khi nằm gần core của một cụm. Đó là lý do thuật toán cần cả kiểm tra lân cận và khả năng tiếp cận core.

### 10.4. Bảng điểm với nhãn cụm và loại điểm

```python
result = pd.DataFrame({
    "point_id": [
        f"P{i:02d}" for i in range(1, len(X)+1)
    ],
    "x": X[:, 0],
    "y": X[:, 1],
    "cluster_label": labels,
    "point_type": np.where(
        core_mask, "core",
        np.where(border_mask, "border", "noise")
    ),
})

assert result["point_id"].is_unique
assert result["point_type"].value_counts().to_dict() == {
    "core": 19, "border": 4, "noise": 3
}

print(result)
print(
    result.groupby(
        ["cluster_label", "point_type"]
    ).size()
)
```

**Không gắn nhãn nghiệp vụ cho cụm 0/1 từ thứ tự xuất hiện.** Muốn biết cụm nào có hành vi tìm kiếm nhiều hoặc tỷ lệ booking cao, phải JOIN `cluster_label` với **features gốc, sau khi đã tính đúng grain**, rồi báo median/IQR và business outcomes.

### 10.5. Vẽ hình cụm theo đúng tọa độ

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))

for lab in sorted(set(labels)):
    mask = labels == lab
    ax.scatter(
        X[mask, 0],
        X[mask, 1],
        s=65,
        marker="x" if lab == -1 else "o",
        label="noise" if lab == -1 else f"cluster {lab}",
    )

# Chú thích bốn điểm border (không tạo cụm mới).
for idx in np.flatnonzero(border_mask):
    ax.annotate(
        "border",
        (X[idx, 0], X[idx, 1]),
        xytext=(4, 5),
        textcoords="offset points",
        fontsize=8,
    )

ax.set(
    xlabel="Tọa độ hành vi x (không thứ nguyên)",
    ylabel="Tọa độ hành vi y (không thứ nguyên)",
    title="DBSCAN: cụm chữ L, chữ U và điểm noise",
)
ax.set_aspect("equal", adjustable="box")
ax.legend()
plt.tight_layout()
plt.show()
```

Hình có **hai cụm có hình dạng khác nhau** và ba điểm noise. **Đây không phải bản đồ hay tọa độ vị trí người thuê**. Nếu pipeline thực tế tạo đặc trưng nhiều chiều, biểu đồ 2D chỉ là một phép chiếu và cần chú thích phương pháp chiếu.

### 10.6. K-distance plot với `k=min_samples=3`

```python
from sklearn.neighbors import NearestNeighbors

k = 3
nn = NearestNeighbors(
    n_neighbors=k, metric="euclidean"
)
nn.fit(X)
distances, indices = nn.kneighbors(X)
k_distances = np.sort(distances[:, -1])

assert len(k_distances) == 26
assert np.all(np.diff(k_distances) >= -1e-12)
assert np.isclose(k_distances, 1.0).sum() == 19
assert np.isclose(k_distances, 2.0).sum() == 4
assert (k_distances > 2.0).sum() == 3

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(
    np.arange(1, len(k_distances)+1),
    k_distances, marker="."
)
ax.axhline(
    1.05, linestyle="--", label="eps=1.05"
)
ax.set(
    xlabel="Thứ tự điểm sau khi sắp k-distance",
    ylabel="Khoảng cách tới láng giềng thứ 3 (kể cả mình)",
    title="3-distance plot của dữ liệu L/U",
)
ax.legend()
plt.tight_layout()
plt.show()
```

Trong toy, **19 core points có 3-distance=1**, bốn border endpoints có 3-distance=2, còn ba noise candidates có 3-distance lớn hơn 2. `eps=1,05` chỉ vừa vượt khoảng cách láng giềng trực giao, nên giữ các core chain. **Trong dữ liệu thật, elbow không phải một tiêu chuẩn tự động chắc chắn**; cần kiểm tra độ nhạy tham số và tính diễn giải.

## 11. Python: hai vòng đồng tâm và giới hạn của K-means

Ví dụ này **độc lập** với bộ L/U 26 điểm. Tất cả tọa độ đều do công thức hình học tạo ra.

### 11.1. Dựng đúng 50 điểm

```python
from sklearn.cluster import KMeans

def circle_points(radius, n):
    theta = 2*np.pi*np.arange(n)/n
    return np.column_stack([
        radius*np.cos(theta),
        radius*np.sin(theta),
    ])

inner = circle_points(radius=2.0, n=16)
outer = circle_points(radius=5.0, n=32)
extra_noise = np.array([
    [0.0, 0.0],
    [8.0, 0.0],
])

X_rings = np.vstack([
    inner, outer, extra_noise
])
true_rings = (
    ["inner"]*16
    + ["outer"]*32
    + ["noise"]*2
)

assert inner.shape == (16, 2)
assert outer.shape == (32, 2)
assert X_rings.shape == (50, 2)
assert len(true_rings) == 50

inner_spacing = 4*np.sin(np.pi/16)
outer_spacing = 10*np.sin(np.pi/32)

assert np.isclose(inner_spacing, 0.780361288, atol=1e-6)
assert np.isclose(outer_spacing, 0.980171403, atol=1e-6)
assert inner_spacing < 1.25
assert outer_spacing < 1.25
assert 5-2 > 1.25

print({
    "inner_spacing": inner_spacing,
    "outer_spacing": outer_spacing,
    "radial_gap": 5-2,
})
```

Độ dài dây cung cho biết **hai điểm kề nhau trên mỗi vòng đều nằm trong bán kính 1,25**. Kết hợp bản thân, mỗi điểm vòng có ít nhất ba điểm trong lân cận nên đủ core với `min_samples=3`.

### 11.2. DBSCAN trên vòng đồng tâm

```python
ring_fit = DBSCAN(
    eps=1.25,
    min_samples=3,
    metric="euclidean",
).fit(X_rings)

ring_labels = ring_fit.labels_
ring_cluster_ids = sorted(
    set(ring_labels) - {-1}
)
ring_sizes = sorted([
    int((ring_labels == c).sum())
    for c in ring_cluster_ids
])
ring_noise = int((ring_labels == -1).sum())

assert len(ring_cluster_ids) == 2
assert ring_sizes == [16, 32]
assert ring_noise == 2
assert len(ring_fit.core_sample_indices_) == 48
assert np.isclose(
    adjusted_rand_score(true_rings, ring_labels), 1.0
)

print({
    "cluster_sizes": ring_sizes,
    "noise": ring_noise,
    "core": len(ring_fit.core_sample_indices_),
})
```

**Kết quả mong đợi:** **vòng trong 16, vòng ngoài 32, 2 noise**, 48 điểm vòng đều là core. Trong ví dụ này một vòng bao quanh vòng kia, nhưng không có core–core path nối hai vòng vì khoảng cách giữa chúng **lớn hơn eps**.

### 11.3. So K-means bằng cách loại riêng noise

Để kiểm tra giới hạn hình học của K-means, hãy **chỉ so phân hoạch hai vòng của 48 điểm**. Nếu đưa thêm hai noise points vào, K-means vẫn buộc gán chúng cho một tâm, đó là một vấn đề **khác**.

```python
X_48 = X_rings[:48]
true_48 = ["inner"]*16 + ["outer"]*32

km = KMeans(
    n_clusters=2,
    random_state=42,
    n_init=10,
)
km_labels = km.fit_predict(X_48)

db_48 = DBSCAN(
    eps=1.25, min_samples=3,
).fit_predict(X_48)

ari_kmeans = adjusted_rand_score(
    true_48, km_labels
)
ari_dbscan = adjusted_rand_score(
    true_48, db_48
)

assert np.isclose(ari_dbscan, 1.0)
assert ari_kmeans < 1.0

print({
    "ARI_DBSCAN_two_rings": ari_dbscan,
    "ARI_KMeans_two_rings": ari_kmeans,
})
```

**Vì sao `ari_kmeans<1` ở ví dụ này?** Một phân hoạch của K-means với **hai tâm Euclidean** tạo **hai nửa mặt phẳng theo biên trung trực**, nên không thể đặt toàn bộ vòng ngoài về một phía mà vẫn giữ toàn bộ vòng trong ở phía kia. **Không cần khẳng định một giá trị ARI cụ thể**: kết quả số phụ thuộc cách fit/khởi tạo và độ chính xác dữ liệu, nhưng sự bất khả phân tuyến tính của hai vòng là giới hạn hình học cơ bản.

Trong sản phẩm thực, **không có nhãn “vòng trong/vòng ngoài”** để tính ARI như trên. Đây chỉ là phép kiểm tra một giả thiết hình học đã biết trong dữ liệu nhân tạo.

### 11.4. Vẽ hai mô hình cạnh nhau

```python
fig, axes = plt.subplots(1, 2, figsize=(12, 5))

axes[0].scatter(
    X_48[:,0], X_48[:,1],
    c=db_48, s=35
)
axes[0].set_title("DBSCAN: tách hai vòng")

axes[1].scatter(
    X_48[:,0], X_48[:,1],
    c=km_labels, s=35
)
axes[1].scatter(
    km.cluster_centers_[:,0],
    km.cluster_centers_[:,1],
    marker="x", s=100,
    label="K-means centers"
)
axes[1].set_title("K-means K=2: chia theo tâm")
axes[1].legend()

for ax in axes:
    ax.set_aspect("equal", adjustable="box")
    ax.set(xlabel="x", ylabel="y")

plt.tight_layout()
plt.show()
```

**Cần đọc đúng sự khác biệt:** DBSCAN nhận ra cấu trúc **hai miền mật độ dạng vòng**, K-means chia theo các vùng gần tâm. Hình được tạo **chỉ để minh họa khả năng biểu diễn**, không làm bằng chứng thuật toán nào phù hợp dữ liệu hành vi nhiều chiều chưa được kiểm tra.

## 12. Python: thử độ nhạy tham số

### 12.1. Grid nhỏ có đủ cảnh báo

```python
settings = [
    (0.85, 3),
    (1.05, 3),
    (1.30, 3),
    (1.05, 4),
    (1.50, 4),
]

rows = []
for eps, m in settings:
    fitted = DBSCAN(
        eps=eps,
        min_samples=m,
        metric="euclidean",
    ).fit(X)

    pred = fitted.labels_
    non_noise = sorted(
        set(pred) - {-1}
    )
    sizes = sorted([
        int((pred == k).sum())
        for k in non_noise
    ])

    rows.append({
        "eps": eps,
        "min_samples": m,
        "n_clusters": len(non_noise),
        "n_noise": int((pred == -1).sum()),
        "noise_rate": float((pred == -1).mean()),
        "cluster_sizes": sizes,
        "n_core": len(fitted.core_sample_indices_),
    })

sensitivity = pd.DataFrame(rows)
reference = sensitivity.loc[
    sensitivity["eps"].eq(1.05)
    & sensitivity["min_samples"].eq(3)
].iloc[0]

assert int(reference["n_clusters"]) == 2
assert int(reference["n_noise"]) == 3
assert reference["cluster_sizes"] == [10, 13]
assert int(reference["n_core"]) == 19

print(sensitivity.to_string(index=False))
```

**Không có kết quả in sẵn cho các cấu hình khác ngoài reference.** Người học cần chạy code để biết chúng tạo bao nhiêu cụm/bao nhiêu noise; không dùng một bảng tham số đề xuất như báo cáo thực nghiệm đã được kiểm thử.

### 12.2. Chọn cấu hình bằng mục tiêu, không phải noise thấp nhất

Với mỗi cấu hình, nên bổ sung các câu hỏi:

- Có cụm nào chỉ gồm **2–3 người** mà sản phẩm không thể hành động được không?
- Có cấu hình nào **gộp L và U** qua một cầu điểm thưa không?
- Bao nhiêu người bị gán noise; họ có cần xem thêm hay không?
- Có cấu hình nào phân hoạch **thay đổi đột ngột** nếu eps đổi 5–10%?
- Khác biệt trên **đặc trưng hành vi gốc** có ổn định qua kỳ theo dõi không?

Nếu mục tiêu là nghiên cứu nhóm người dùng, đôi khi **giữ một phần noise** hữu ích hơn ép tất cả user thành các cụm không đáng tin.

### 12.3. Silhouette cần điều kiện rõ

```python
from sklearn.metrics import silhouette_score

assigned = labels != -1
assigned_labels = labels[assigned]

# Silhouette chỉ được tính trên điểm đã được gán cụm.
# Điều này đánh giá phân hoạch của subset ấy, không toàn population.
n_points = int(assigned.sum())
n_clusters = len(set(assigned_labels))

if 2 <= n_clusters < n_points:
    silhouette_on_assigned = silhouette_score(
        X[assigned],
        assigned_labels,
        metric="euclidean",
    )
else:
    silhouette_on_assigned = np.nan

print({
    "assigned_points": n_points,
    "excluded_noise_points": int((~assigned).sum()),
    "silhouette_on_assigned": silhouette_on_assigned,
})
```

**Không so trực tiếp silhouette của hai cấu hình nếu chúng giữ hai subset khác nhau mà không công bố coverage**: cấu hình gắn nhiều user khó vào noise có thể làm score trên subset còn lại cao hơn, nhưng không có nghĩa phân khúc toàn population tốt hơn.

## 13. Python: ví dụ biến đổi đặc trưng hành vi

Đây là một **tình huống minh họa khác**, không phải tọa độ L/U. Mục tiêu là xem quy trình xử lý thang đo trước DBSCAN; **không đặt kỳ vọng số cụm** cho 10 user toy.

### 13.1. Đặc trưng nguyên thủy và dấu hiệu missing

```python
from sklearn.preprocessing import RobustScaler

features = pd.DataFrame({
    "user_id": [
        f"U{i:02d}" for i in range(1, 11)
    ],
    "listing_views_30d": [
        1, 2, 3, 5, 8, 12, 18, 30, 65, 0
    ],
    "landlord_contacts_30d": [
        0, 0, 0, 1, 1, 2, 3, 5, 12, 0
    ],
    "booking_requests_30d": [
        0, 0, 0, 0, 1, 0, 1, 2, 3, 0
    ],
    "recency_days_in_window": [
        21.0, 16.0, 12.0, 10.0, 8.0,
        5.0, 3.0, 2.0, 1.0, np.nan,
    ],
})

assert len(features) == 10
assert features["user_id"].is_unique
assert features["recency_days_in_window"].isna().sum() == 1

count_cols = [
    "listing_views_30d",
    "landlord_contacts_30d",
    "booking_requests_30d",
]

assert (features[count_cols] >= 0).all().all()

# Để minh họa một chính sách đo lường:
# null recency => "không biết thời điểm trong cửa sổ",
# dùng một proxy capped (31 ngày) kèm cờ missing.
X_behavior = pd.DataFrame(index=features.index)

for col in count_cols:
    X_behavior[f"log1p_{col}"] = np.log1p(
        features[col].astype(float)
    )

X_behavior["recency_capped_proxy"] = (
    features["recency_days_in_window"]
    .fillna(31.0)
)
X_behavior["recency_missing_flag"] = (
    features["recency_days_in_window"]
    .isna().astype(int)
)

scaler = RobustScaler()
X_scaled = scaler.fit_transform(X_behavior)

assert X_scaled.shape == (10, 5)
assert np.isfinite(X_scaled).all()

print(X_behavior)
print(X_scaled)
```

**Cực kỳ quan trọng:** `31.0` ở đây là **sentinel/capped proxy có ghi chú**, **không phải “lần hoạt động cuối cách 31 ngày” được quan sát thực**. U10 có **0 hoạt động hợp lệ** trong cửa sổ và recency không được quan sát, nên cờ `recency_missing_flag=1` có nghĩa. Trong production, nếu có user với **`listing_views>0` nhưng `recency=NULL`**, đó là **bất nhất dữ liệu cần QA**; không được che bằng sentinel để chạy phân cụm.

Ví dụ này chỉ minh họa **cách tạo cờ không hoạt động và biến đổi đặc trưng**; nó không cung cấp bằng chứng rằng các nhãn cụm tiếp theo là phân khúc kinh doanh tốt.

### 13.2. Khi áp dụng cho dữ liệu thật

```python
# CHỈ dùng sau khi dữ liệu/identity/measurement QA đạt.
# eps phải được chọn trên X_scaled, không dùng eps=1.05
# chỉ vì tọa độ L/U trước đó dùng giá trị này.
exploratory_fit = DBSCAN(
    eps=1.2,
    min_samples=3,
    metric="euclidean",
).fit(X_scaled)

features["exploratory_label"] = exploratory_fit.labels_
print(features[[
    "user_id", "exploratory_label"
]])
```

**Không gán ý nghĩa business cho nhãn trên tập 10 user này.** Đây chỉ là minh họa API và thang đo. `eps=1,2` cũng là **tham số giả định để thử**, không phải tham số đã được tối ưu hoặc kiểm định.

### 13.3. Phân tầng giá trị và bias khi dùng nhãn để ra quyết định

Sau khi có nhãn phân cụm từ dữ liệu thật đã QA:

1. JOIN nhãn vào bảng features gốc theo `snapshot_at, tenant_id, canonical_user_id`.
2. Tính **median, Q1/Q3, tỷ lệ có booking, thời gian hoạt động, quy mô từng cụm**.
3. Xem tỷ lệ user thuộc noise; kiểm tra missing/identity pattern.
4. Lấy mẫu tình huống **đã ẩn danh phù hợp** để chuyên gia sản phẩm đọc hành trình.
5. Dùng **thử nghiệm can thiệp** nếu muốn đánh giá nhóm nào hưởng lợi từ hỗ trợ tìm kiếm/gợi ý.

**Đặc biệt với sản phẩm thuê nhà**, không dùng thông tin nhạy cảm hoặc các proxy nhân khẩu để **phân biệt đối xử trong quyền tiếp cận nhà ở**. Phân khúc phải đáp ứng chính sách riêng tư, công bằng, bảo mật và các nghĩa vụ pháp lý áp dụng; phân cụm chỉ mô tả dữ liệu đầu vào, **không biện minh cho quyết định loại trừ người dùng**.

## 14. R: tái tạo phân cụm chữ L/U bằng gói `dbscan`

Đoạn R dùng **base R** để tạo và kiểm tra tọa độ, và dùng gói **`dbscan`** cho thuật toán. Cần cài gói trong môi trường R của người học trước khi chạy. **Bài này không thực thi R hay cài gói**.

Trong gói `dbscan` của R, tham số tương ứng `min_samples` thường được đặt tên là **`minPts`**, và **noise thường mang nhãn `0`** thay vì `−1` như scikit-learn. Không cộng nhãn noise vào số cụm.

### 14.1. Khởi tạo đúng 26 điểm

```r
if (!requireNamespace("dbscan",quietly=TRUE)) {
  stop("Can co goi 'dbscan' trong moi truong R.")
}

# 6 điểm nhánh đứng + 4 nhánh ngang.
L_vertical <- cbind(
  x=rep(0,6), y=0:5
)
L_horizontal <- cbind(
  x=1:4, y=rep(0,4)
)
L_points <- rbind(L_vertical,L_horizontal)

# 5 điểm thành trái + 4 đáy + 4 thành phải.
U_left <- cbind(
  x=rep(10,5),y=0:4
)
U_bottom <- cbind(
  x=11:14,y=rep(0,4)
)
U_right <- cbind(
  x=rep(14,4),y=1:4
)
U_points <- rbind(
  U_left,U_bottom,U_right
)

noise_points <- matrix(
  c(7,4,7,5,16,7),
  ncol=2,byrow=TRUE,
  dimnames=list(NULL,c("x","y"))
)

X <- rbind(
  L_points,U_points,noise_points
)
storage.mode(X) <- "double"

stopifnot(
  nrow(L_points)==10L,
  nrow(U_points)==13L,
  nrow(noise_points)==3L,
  nrow(X)==26L,
  ncol(X)==2L,
  !anyNA(X),
  all(is.finite(X)),
  nrow(unique(as.data.frame(X)))==26L
)

print(X)
```

### 14.2. Chạy DBSCAN và đếm nhãn

```r
fit <- dbscan::dbscan(
  X, eps=1.05, minPts=3
)
labels <- fit$cluster

# R dbscan: noise = 0; cụm thường là 1, 2, ...
cluster_ids <- sort(unique(labels[labels>0]))
cluster_sizes <- sort(
  as.integer(table(labels[labels>0]))
)
noise_n <- sum(labels==0L)

stopifnot(
  length(cluster_ids)==2L,
  identical(cluster_sizes,c(10L,13L)),
  noise_n==3L,
  sum(cluster_sizes)+noise_n==26L
)

print(list(
  n_clusters=length(cluster_ids),
  cluster_sizes=cluster_sizes,
  n_noise=noise_n,
  noise_rate=noise_n/length(labels)
))
```

**Tổng phải là 10+13+3=26.** Trong R, label 0 là noise; trong scikit-learn, label −1 là noise. **Không ghép hai bảng nhãn theo giá trị số nguyên** để so cụm, mà nên so bằng overlap of user IDs hoặc một metric bất biến với đổi nhãn.

### 14.3. Tự tính core, border và noise bằng ma trận khoảng cách

```r
D <- as.matrix(stats::dist(X,method="euclidean"))
neighbor_counts <- rowSums(D <= 1.05)

core <- neighbor_counts >= 3L
border <- labels != 0L & !core
noise <- labels == 0L

stopifnot(
  sum(core)==19L,
  sum(border)==4L,
  sum(noise)==3L,
  sum(core)+sum(border)+sum(noise)==26L
)

# Các điểm biên mong đợi theo hình học.
expected_border <- matrix(
  c(0,5,4,0,10,4,14,4),
  ncol=2,byrow=TRUE
)
actual_border <- X[border,,drop=FALSE]

point_key <- function(M) {
  paste(M[,1],M[,2],sep=":")
}
stopifnot(
  setequal(
    point_key(actual_border),
    point_key(expected_border)
  )
)

print(table(
  point_type=ifelse(
    core,"core",
    ifelse(border,"border","noise")
  )
))
```

Ở toy có **19 core, 4 border, 3 noise**, không có điểm chưa phân loại. Lưu ý `neighbor_counts<3` **chưa đủ nói là noise** vì các điểm border cũng không đủ hàng xóm để là core.

### 14.4. K-distance bằng base R

```r
# Khoảng cách tới điểm thứ ba nếu tính cả bản thân.
k_dist <- apply(
  D,1,function(v) sort(v)[3]
)
sorted_k_dist <- sort(k_dist)

stopifnot(
  sum(abs(sorted_k_dist-1)<1e-8)==19L,
  sum(abs(sorted_k_dist-2)<1e-8)==4L,
  sum(sorted_k_dist>2.0)==3L
)

plot(
  sorted_k_dist,
  type="b",pch=16,
  xlab="Thứ tự điểm sau khi sắp xếp",
  ylab="3-distance (kể cả điểm hiện tại)",
  main="K-distance plot của chữ L/U"
)
abline(h=1.05,lty=2)
```

**K-distance plot là công cụ chọn ứng viên `eps`**, không thể tự đảm bảo có một elbow rõ với dữ liệu sản phẩm thật. Mỗi lần thay scaling, metric hay minPts phải đánh giá lại.

### 14.5. Vẽ các nhãn DBSCAN bằng R

```r
plot(
  X,
  col=as.integer(factor(labels)),
  pch=ifelse(labels==0L,4,19),
  asp=1,
  xlab="x — tọa độ hành vi giả định",
  ylab="y — tọa độ hành vi giả định",
  main="DBSCAN: L, U và noise"
)

for (i in which(border)) {
  text(
    X[i,1],X[i,2],
    labels="border",pos=4,cex=.7
  )
}
```

Tọa độ này chỉ minh họa **hình dạng hình học**; không xem các giá trị x/y là vĩ độ, kinh độ hay số lần xem listing trong sản phẩm thật.

## 15. R: hai vòng đồng tâm và phân chia theo tâm

### 15.1. Dựng vòng và chạy DBSCAN

```r
circle_points <- function(radius,n) {
  theta <- 2*pi*(0:(n-1L))/n
  cbind(
    x=radius*cos(theta),
    y=radius*sin(theta)
  )
}

inner <- circle_points(radius=2,n=16)
outer <- circle_points(radius=5,n=32)
extra <- matrix(
  c(0,0,8,0),
  ncol=2,byrow=TRUE,
  dimnames=list(NULL,c("x","y"))
)

X_rings <- rbind(inner,outer,extra)

stopifnot(
  nrow(inner)==16L,
  nrow(outer)==32L,
  nrow(X_rings)==50L
)

ring_fit <- dbscan::dbscan(
  X_rings,eps=1.25,minPts=3
)
ring_labels <- ring_fit$cluster

ring_cluster_sizes <- sort(
  as.integer(table(
    ring_labels[ring_labels>0]
  ))
)
ring_noise <- sum(ring_labels==0L)

stopifnot(
  identical(ring_cluster_sizes,c(16L,32L)),
  ring_noise==2L,
  sum(ring_cluster_sizes)+ring_noise==50L
)

print(list(
  ring_cluster_sizes=ring_cluster_sizes,
  ring_noise=ring_noise
))
```

**Kết quả mong đợi:** hai cụm vòng 16/32 điểm và hai noise. Không cộng 50 điểm vòng với 26 điểm L/U: đó là **hai bộ dữ liệu giả định độc lập**.

### 15.2. Đặt K-means bên cạnh DBSCAN

```r
# Chỉ dùng 48 điểm thuộc hai vòng, loại hai noise.
X_48 <- X_rings[1:48,,drop=FALSE]

set.seed(42)
km <- stats::kmeans(
  X_48,centers=2,nstart=10
)

db_48 <- dbscan::dbscan(
  X_48,eps=1.25,minPts=3
)

stopifnot(
  all(db_48$cluster>0L),
  length(unique(db_48$cluster))==2L,
  length(unique(km$cluster))==2L
)

par(mfrow=c(1,2))

plot(
  X_48,
  col=db_48$cluster,pch=19,asp=1,
  xlab="x",ylab="y",
  main="DBSCAN: hai vòng"
)

plot(
  X_48,
  col=km$cluster,pch=19,asp=1,
  xlab="x",ylab="y",
  main="K-means: chia theo tâm"
)
points(
  km$centers[,1],km$centers[,2],
  pch=4,cex=2,lwd=2
)

par(mfrow=c(1,1))
```

**Không có kết luận rằng mọi thuật toán dựa trên tâm đều thất bại với mọi hình cong.** Ví dụ vòng đồng tâm chỉ cho thấy một giới hạn hình học cụ thể của **K-means Euclidean K=2**, trong khi DBSCAN tách các miền mật độ này.

## 16. Diễn giải cụm và kiểm soát vận hành

### 16.1. Từ nhãn không giám sát tới một segment được giải thích

Một bảng kết quả nên có dạng:

| Trường | Ý nghĩa |
|---|---|
| `snapshot_at` | Mốc dùng để tạo features và fit phân cụm. |
| `tenant_id` / `canonical_user_id` | Khóa join được quản trị, đúng grain một user tại snapshot. |
| `cluster_model_version` | Mã pipeline: features, scaler, metric, params và thư viện. |
| `cluster_label` | Nhãn thuật toán, gồm −1/noise hoặc 0/noise tùy công cụ. |
| `point_type` | Core/border/noise nếu định nghĩa và API hỗ trợ. |
| `features_snapshot_version` | Version bảng đặc trưng nguồn. |
| `assigned_by` | Fit DBSCAN, re-fit hay một quy tắc gán điểm mới. |
| `qa_status` | Có đủ dữ liệu và tracking đáng tin để diễn giải hay không. |

Sau khi JOIN với dữ liệu gốc:

- Tính số user/cụm và **tỷ lệ noise của toàn population**.
- Báo **median/IQR** của views, contacts, bookings, recency.
- Quan sát chất lượng listing được đề xuất, conversion lead/booking **ở cửa sổ ngoài tập features** nếu mục tiêu là ra hành động.
- Kiểm tra các cụm có đại diện cho **hành trình hoặc nhu cầu có thể phục vụ** hay chỉ phản ánh thiết bị, quốc gia, tiền tệ hay cách đo.
- Không đặt tên theo màu của biểu đồ hoặc ID số cụm.

### 16.2. Những nhãn mô tả có điều kiện

**Ví dụ cách viết đúng:**

> “Cụm A (được gán bằng DBSCAN ở snapshot đã nêu) có median số lần xem listing 30 ngày cao hơn cụm B, trong khi phân phối liên hệ chủ nhà khác nhau. Cần kiểm chứng sự khác biệt và tính ổn định qua cohort/time trước khi dùng nhãn vận hành.”

**Ví dụ cách viết sai:**

> “Cluster 0 là những người thuê chắc chắn sẽ chuyển đổi vì nằm ở nửa trên biểu đồ.”

DBSCAN không học nhãn “sắp thuê”, không đưa ra **xác suất chuyển đổi được hiệu chỉnh**, và không khẳng định causal benefit của một hành động.

### 16.3. Kế hoạch thử nghiệm giá trị kinh doanh

Giả sử product team muốn thay đổi gợi ý listing cho một phân khúc:

1. **Freeze phiên bản segmentation và điều kiện đủ thành viên trước khi phân treatment**.
2. Định nghĩa outcome như **tỷ lệ liên hệ chủ nhà hợp lệ trong 14 ngày**, thay vì chỉ xem nhiều listing hơn.
3. Phân ngẫu nhiên user trong segment thành **treatment/holdout**, với quy tắc tránh cross-device contamination.
4. Theo dõi guardrails: spam liên hệ, phản hồi chủ nhà, khiếu nại, trải nghiệm và công bằng tiếp cận.
5. Đánh giá **incremental effect** và uncertainty theo thiết kế phù hợp, không suy ra từ sự khác nhau giữa các cụm trước can thiệp.
6. Nếu segment drift theo thời gian, ghi rõ policy giữ nhãn cố định trong thí nghiệm để không gây selection động.

**Khác biệt trung bình giữa các cluster trước treatment không phải hiệu quả của chính segment hoặc một chiến dịch**.

### 16.4. Giám sát drift

Khi fit lại phân khúc hàng tuần/tháng:

| Tín hiệu | Cần xem gì? |
|---|---|
| **Số cụm** | Tăng/giảm vì population, parameter hay tracking drift? |
| **Noise rate** | Có tăng sau app release khiến nhiều user không khớp? |
| **Cluster sizes** | Một cụm nuốt gần hết dữ liệu, các cụm khác tan biến? |
| **Feature distributions** | Có thay đổi đơn vị, nguồn, missing hoặc hành vi thực? |
| **Overlap of membership** | Những user đủ điều kiện ở hai kỳ có đổi cụm mạnh không? |
| **Core/border ratios** | Cụm có trở nên thưa, nhiều điểm biên hơn không? |
| **Business outcomes** | Những cụm được diễn giải có còn dẫn tới hành động phù hợp không? |
| **Fairness/privacy** | Việc sử dụng nhãn có vi phạm mục tiêu công bằng và quyền riêng tư không? |

**Cluster label 0 ở snapshot mới không bảo đảm là cùng nhóm với cluster label 0 snapshot cũ.** Để đo drift cần căn chỉnh bằng overlap, profile và mô hình/feature version — không nối chuỗi nhãn số như thể chúng có định danh cố định.

### 16.5. Mức độ mở rộng và chi phí

Về lý thuyết, DBSCAN cần truy vấn láng giềng; chi phí phụ thuộc:

- Số điểm `n`, số chiều, metric, cấu trúc index, phân phối dữ liệu và độ lớn `eps`.
- Có cấu trúc tìm kiếm láng giềng hiệu quả hay phải tính nhiều khoảng cách.
- Số hàng xóm lưu cho mỗi điểm; với vùng rất dày và eps lớn, danh sách hàng xóm có thể rất lớn.

Với một số triển khai (ví dụ dạng danh sách hàng xóm) bộ nhớ có thể tiến tới **`O(n^2)`** trong tình huống xấu; không nên hứa DBSCAN luôn tuyến tính. Trước khi phân cụm hàng triệu users:

- Cân nhắc sample đại diện, partition có kiểm chứng hoặc approximate neighbor search khi phù hợp.
- So chi phí index/query với batch budget.
- Xem metric có hỗ trợ cấu trúc tìm láng giềng hiệu quả không.
- Quản lý versioning và theo dõi stability sau khi scale.

**Không tự chia dữ liệu thành các partition không giao nhau rồi ghép nhãn cụm bằng số nguyên**, vì core chains có thể bắc qua ranh giới partition.

## 17. Những sai lầm thường gặp khi phân cụm theo mật độ

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| **DBSCAN phải nhập số cụm `K`** | Thuật toán tìm số miền mật độ từ `eps/min_samples` | Chọn metric, scaler, eps và min_samples; báo số cụm phát hiện. |
| Coi core cần **3 người hàng xóm khác điểm** khi `min_samples=3` | Theo quy ước dùng ở đây, **bản thân cũng được tính** | Core cần ≥3 **bao gồm bản thân**, tức ≥2 điểm khác trong eps. |
| Gọi mọi điểm thiếu core là noise | Điểm không đủ core vẫn có thể gần một core | Phân biệt **border** với **noise**. |
| Coi border là lõi để kéo dài cụm | Border không phải điểm để mở rộng density chain | Chỉ mở rộng theo core, nhận border như điểm đích. |
| Gán N01/N02 thành một cụm khi m=3 chỉ vì chúng gần nhau | Hai điểm chỉ có neighborhood size 2 | Kiểm tra đúng min_samples; không tạo core thì không có cụm riêng. |
| Dùng `eps=1,05` từ tọa độ toy cho views/contacts thật | Đơn vị và scale khác | Tuning lại trên feature space đã xử lý. |
| Không chuẩn hóa khi một biến dao động 0–100.000 còn biến khác 0–5 | Euclidean bị một chiều chi phối | Xét log1p, robust/standard scaling hoặc feature weights có lý do. |
| Xem không gian UMAP 2D như metric thật | Projection có thể bóp méo density/neighborhood | Kiểm tra structure ở không gian metric dùng fit. |
| Chọn eps càng lớn càng tốt để ít noise | Có thể nối hai nhóm khác nhau thành một cụm | So cluster count, sizes, membership, stability, coverage. |
| Chọn eps cực nhỏ để “tách sạch mọi thứ” | Có thể biến gần hết điểm thành noise | Dùng k-distance + kiểm tra nhạy tham số. |
| Một eps luôn xử lý tốt mọi mật độ | Nhóm thưa dễ vỡ, nhóm dày dễ nối | Cân nhắc HDBSCAN/OPTICS và kiểm chứng kết quả. |
| Đọc core/border/noise như “tốt/bình thường/xấu” | Là nhãn hình học, không phải chất lượng người dùng | Chỉ đặt nghĩa sau kiểm tra features và outcomes độc lập. |
| Gọi noise là gian lận/bot ngay | Cấu hình mật độ không xác minh nguyên nhân | Audit data quality riêng, bảo vệ người dùng. |
| Dùng `COUNT(*)` events làm số user phân khúc | User có nhiều events bị nhân | Một hàng trên `canonical_user_id` tại snapshot. |
| Bắt đầu từ chỉ user phát event rồi gọi toàn bộ account base | Người dormant không được đưa vào | Chốt population và LEFT JOIN features. |
| `NULL recency=0` | 0 ngày nghĩa là hoạt động ngay, ngược với không có sự kiện | Ghi missing flag/capped proxy hoặc chính sách chính xác. |
| Dùng booking trong tương lai để phân cụm ở thời điểm quá khứ | Rò rỉ thông tin outcome, không thể dùng khi triển khai | Chỉ features quan sát được trước snapshot. |
| Trộn nhiều currency hoặc time zone mà không chuẩn hóa | Khoảng cách vô nghĩa | Chuẩn hóa đơn vị, thời gian và data contract. |
| Chạy raw event JOIN nhân bản user rồi DBSCAN | Người nhiều event có trọng số mật độ giả | Aggregate user-level trước khi fit. |
| Lấy trung bình của chữ U làm “khách điển hình” | Tâm có thể nằm ở vùng trống | Dùng medoid, feature profiles và representative real rows. |
| Coi cluster IDs `0/1` có thứ hạng cố định | ID số thay đổi khi re-fit/thứ tự xử lý | Align dựa vào membership và profile, lưu model version. |
| K-means K=2 luôn tìm ra hai vòng vì có hai cụm | Biên Voronoi tuyến tính không tách được hai vòng lồng nhau | Dùng density/topology-aware approach phù hợp. |
| Đánh giá DBSCAN chỉ bằng silhouette cao nhất | Silhouette có bias với non-convex shapes | Kết hợp stability, coverage, profile, outcomes và constraints. |
| Coi noise là cụm thông thường khi tính silhouette mà không chú thích | Đổi bài toán đánh giá | Báo rõ loại noise hay giữ và điều kiện metric. |
| So silhouette khi mỗi setting loại những user khác nhau | Coverage không đồng nhất | Báo `n_assigned/n_total` và tập đánh giá. |
| Đưa nhãn toy L/U vào pipeline thật để tune | Rò rỉ “ground truth” tự tạo | Toy chỉ dùng để kiểm tra phương pháp; thật cần external validation. |
| Giả định DBSCAN có `predict` tự nhiên như K-means | DBSCAN fit clusters trên tập điểm hiện tại | Thiết kế rõ quy tắc gán mới hoặc re-fit có monitoring. |
| Đòi HDBSCAN chắc chắn tìm “số cụm đúng” | Thuật toán vẫn phụ thuộc metric, scaling và parameters | Kiểm tra stability, noise, business semantics. |
| Không báo cụm nhỏ và noise | Người dùng bị bỏ khỏi báo cáo | Báo mẫu số, size, coverage và rủi ro bị loại. |
| Dùng nhãn cụm để hạn chế quyền tiếp cận thuê nhà | Phân khúc không tự hợp thức hóa quyết định nhạy cảm | Kiểm tra pháp lý, công bằng, consent, privacy và mục tiêu phục vụ. |
| Đọc khác biệt giữa các cụm là tác động của chiến dịch | Cụm là nhóm tự chọn theo features, có confounding | Thử nghiệm holdout/randomization khi muốn đo incremental lift. |

## 18. Bài tập tự luyện

**Bài 1–9 và 16–18** dùng đúng **26 điểm L/U/noise** đã nêu ở mục 3, trừ khi đề ghi điều kiện thay đổi riêng. **Bài 10–12** dùng đúng **50 điểm hai vòng đồng tâm** ở mục 4. **Bài 13–15** là những tình huống độc lập; không ghép các điểm/bản ghi của chúng vào bộ toy L/U hoặc bộ hai vòng. Các câu hỏi giả định thay đổi tham số không cập nhật dữ liệu gốc.

### Bài 1 — Phân loại core/border/noise bằng tay

Với Euclidean, `eps=1,05`, `min_samples=3` tính cả điểm hiện tại, hãy xác định loại của `(0,0)`, `(0,2)`, `(0,5)`, `(4,0)`, `(10,4)` và `(7,4)`. Nêu số điểm trong lân cận của từng điểm.

### Bài 2 — Cụm hình dạng khác nhau

Vì sao nhánh L có thể thành một cụm dù đầu `(0,5)` cách điểm `(4,0)` khá xa? Vì sao hai thành trên của U thuộc cùng cụm mà không cần khoảng cách trực tiếp giữa hai đầu dưới eps?

### Bài 3 — Kiểm tra tổng và noise rate

Tính số core, border, noise, tổng points và noise fraction ở cấu hình toy. Vì sao không tính noise là “cụm thứ ba”?

### Bài 4 — Hai điểm noise gần nhau

N01=(7,4) và N02=(7,5) cách nhau bao nhiêu? Vì sao vẫn là noise khi `m=3`? Nếu **chỉ đổi `min_samples` thành 2**, với `eps` giữ nguyên 1,05, hai điểm có thể trở thành một cụm độc lập không?

### Bài 5 — Thay eps quá nhỏ

Với chính 26 tọa độ, chọn `eps=0,85`, `min_samples=3`. Có cặp hai tọa độ khác nhau nào nằm trong bán kính đó không? Mỗi điểm có bao nhiêu láng giềng nếu tính cả chính mình? Hệ quả với DBSCAN?

### Bài 6 — Thay min_samples quá lớn

Giữ `eps=1,05` nhưng tăng `min_samples=4`. Có điểm nào trong L/U có đủ **bốn điểm trong lân cận** không? Dự đoán kết quả và giải thích vì sao đó không phải bằng chứng toàn bộ users thực sự “không có nhóm”.

### Bài 7 — Ngưỡng chéo

Với cùng các tọa độ nguyên, khoảng cách giữa hai điểm chéo kề nhau là bao nhiêu? Tại sao tăng `eps` từ 1,05 lên **1,30** không thêm liên kết chéo? Khi vượt khoảng `1,414`, cấu trúc lân cận có thể đổi như thế nào?

### Bài 8 — K-distance plot

Trong bộ L/U, 3-distance (tính cả chính mình) bằng bao nhiêu ở core điển hình có hai hàng xóm trực giao? Bao nhiêu ở một đầu nhánh chỉ có một láng giềng khác? Tại sao các giá trị đó gợi ý nhưng không tự chứng minh `eps` tối ưu?

### Bài 9 — Ngữ nghĩa noise

Viết một đoạn 3–4 câu mô tả N01/N02/N03 cho product team mà **không** dùng các nhãn “gian lận” hoặc “dữ liệu sai” khi chưa có QA. Đề xuất ít nhất hai bước điều tra tiếp theo.

### Bài 10 — Vòng đồng tâm và khoảng cách kề

Với vòng trong `r=2,n=16` và vòng ngoài `r=5,n=32`, tính khoảng cách hai điểm kề nhau trên mỗi vòng theo `2r\sin(\pi/n)`. So với `eps=1,25`, mỗi điểm vòng có thể trở thành core với `min_samples=3` không?

### Bài 11 — Kết quả hai vòng

Hai vòng cách nhau tối thiểu bao nhiêu? Hai điểm `(0,0)` và `(8,0)` có nằm gần core vòng nào trong eps 1,25 không? Tính số cụm và noise trong bộ 50 điểm.

### Bài 12 — K-means K=2 và cấu trúc vòng

Giải thích vì sao **hai tâm Euclidean** không thể phân chia chính xác **toàn bộ vòng trong** với **toàn bộ vòng ngoài** bằng một đường thẳng. Hãy viết một giới hạn của việc dùng ARI=1 trên dữ liệu toy để kết luận về dữ liệu người dùng thật.

### Bài 13 — Scaling và trọng số (ví dụ độc lập)

Ba điểm hành vi `A=(100,1)`, `B=(110,1)`, `C=(100,5)`. Tính `d(A,B)` và `d(A,C)` bằng Euclidean gốc. Vì sao thứ tự gần/xa không chứng minh “views quan trọng hơn contacts”?

### Bài 14 — Mật độ khác nhau (ví dụ độc lập)

Nhóm A có khoảng cách hàng xóm điển hình 0,1–0,2, nhóm B 0,8–1,1. Một eps chung có rủi ro gì? Hãy nêu điều kiện cân nhắc HDBSCAN/OPTICS và những giới hạn còn lại của chúng.

### Bài 15 — Feature engineering (ví dụ độc lập)

Một user không có qualified event 30 ngày gần nhất và `recency_days_in_window=NULL`. Có nên điền 0 không? Hãy đề xuất cách lưu missingness, khác biệt giữa “không có hoạt động” và “tracking mất”, và cách tránh leakage khi làm segmentation để dùng cho chiến dịch tháng sau.

### Bài 16 — So sánh R và Python

Trong Python/scikit-learn, noise thường có nhãn nào? Trong R gói `dbscan` noise thường có nhãn nào? Vì sao không nên so `cluster_label=0` của hai bảng như thể chúng cùng chỉ một cụm?

### Bài 17 — Silhouette và phân khúc phi lồi

Nếu DBSCAN trả hai cụm L/U và 3 noise, tại sao chỉ dùng silhouette trên 23 người được gán cụm chưa đủ kết luận mô hình tốt? Nêu ít nhất bốn kiểm tra bổ sung.

### Bài 18 — Báo cáo và quyết định

Viết đoạn 6–8 câu cho nhóm sản phẩm gồm: số điểm mỗi cụm, core/border/noise, eps/min_samples, một ưu điểm hình học so với tâm cụm, một hạn chế khi mật độ khác nhau, tối thiểu một bước QA và một lưu ý về việc dùng phân khúc để hỗ trợ người thuê. Không tự khẳng định đã tìm được các nhóm khách thật.

## 19. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm</summary>

**Bài 1.** Với eps 1,05 và m=3:

- `(0,0)` có bản thân, `(0,1)` và `(1,0)`: **3 điểm → core**.
- `(0,2)` có bản thân, `(0,1)` và `(0,3)`: **3 điểm → core**.
- `(0,5)` có bản thân và `(0,4)`: **2 điểm → border**, vì `(0,4)` là core.
- `(4,0)` có bản thân và `(3,0)`: **2 điểm → border**.
- `(10,4)` có bản thân và `(10,3)`: **2 điểm → border**.
- `(7,4)` có bản thân và `(7,5)`: **2 điểm → noise** vì không gần core.

**Bài 2.** DBSCAN dùng chuỗi những **core points liên thông** qua các bước khoảng cách ≤eps, nên hai đầu L có thể rất xa nhau nhưng vẫn thuộc cùng một cụm. Hai thành của U được nối qua **các core ở đáy**, không cần hai đầu U gần nhau hoặc nằm quanh một tâm.

**Bài 3.** L **8 core +2 border=10**. U **11 core +2 border=13**. Có **3 noise**, tổng **19 core+4 border+3 noise=26**. Tỷ lệ noise `3/26≈11,54\%`. Noise là nhãn **chưa được nhận vào vùng density-connected**, không tự là một cụm mật độ thứ ba.

**Bài 4.** Khoảng cách N01–N02 = **1**. Với `m=3`, mỗi điểm chỉ có bản thân + một láng giềng nên không là core, cũng không nằm gần core L/U → đều noise. Nếu đổi **m=2** giữ eps=1,05, mỗi điểm có đủ **2** trong lân cận và hai điểm tạo **một cụm hai điểm**, tách khỏi L/U; N03 vẫn noise. Chính sách cho cụm hai người có đáng dùng hay không phải đánh giá riêng.

**Bài 5.** Các tọa độ khác nhau trong bộ toy có khoảng cách nhỏ nhất **1**. Nếu `eps=0,85`, mọi điểm chỉ có **bản thân** trong lân cận, ít hơn min_samples=3. **Không có core**, toàn bộ **26 điểm noise**; không nên gọi đây là kết luận dữ liệu không có nhóm khi tham số quá chặt.

**Bài 6.** Với eps 1,05, một điểm ở nhánh (kể cả các góc) có tối đa **3 điểm** trong lân cận tính cả bản thân. Khi `min_samples=4`, **không có core**, nên **26 điểm noise**. Điều này phản ánh **cấu hình**, không nói mọi nhóm hành vi thật đều không tồn tại.

**Bài 7.** Khoảng cách chéo trực giao `\sqrt2≈1,414`, lớn hơn 1,30, nên việc tăng eps **1,05→1,30** không bổ sung liên kết giữa các tọa độ khác nhau của toy (các khoảng cách gần nhất theo các nhánh vẫn là 1). Khi eps vượt `\sqrt2`, một số cặp theo đường chéo trở thành hàng xóm, có thể làm nhiều điểm core hơn hoặc thay đổi vùng liên thông. **Không kết luận số cụm mới khi chưa tính**.

**Bài 8.** Core có bản thân và ít nhất hai điểm cách 1, nên 3-distance = **1** trong toy. Đầu nhánh có một điểm khác cách 1, điểm tiếp theo cách **2**, nên 3-distance = **2**. K-distance plot gợi ý vùng eps nhưng vẫn phụ thuộc metric, scaling, noise, số chiều và mục đích kinh doanh; không phải bài toán chọn eps tự động không sai.

**Bài 9.** Ví dụ: “Ở cấu hình Euclidean eps=1,05 và min_samples=3, ba điểm N01/N02/N03 không được gán vào hai miền mật độ L/U. N01 và N02 ở gần nhau nhưng không đủ số láng giềng để trở thành core. Đây chỉ là trạng thái hình học theo bộ tọa độ hiện tại, chưa có bằng chứng lỗi dữ liệu hoặc hành vi bất thường. Cần kiểm tra phân phối đặc trưng gốc, identity/telemetry và độ nhạy khi thay eps/min_samples trước khi quyết định cách xử lý.”

**Bài 10.** Vòng trong `4\sin(\pi/16)≈0,780`, vòng ngoài `10\sin(\pi/32)≈0,980`. Cả hai nhỏ hơn eps **1,25**; mỗi điểm vòng có bản thân và hai láng giềng kề (mỗi phía) nên đủ `min_samples=3` → **core**.

**Bài 11.** Khoảng cách xuyên bán kính giữa hai vòng tối thiểu **3**. Tâm `(0,0)` cách vòng trong 2>1,25, còn `(8,0)` cách điểm vòng ngoài gần nhất `(5,0)` là 3>1,25. Có **hai cụm gồm 16 và 32 core**, **2 noise**, tổng **50**.

**Bài 12.** Hai tâm K-means Euclidean chia mặt phẳng thành hai vùng hai bên **một đường biên thẳng**. Vòng ngoài bao quanh vòng trong, nên không thể giữ tất cả vòng ngoài cùng một phía mà chuyển toàn bộ vòng trong sang phía khác. ARI=1 khi DBSCAN tái tạo hai vòng dựng sẵn chỉ chứng minh **phép chia đúng với nhãn toy đã định nghĩa**, không chứng minh phân khúc người dùng thật có cấu trúc hoặc giá trị tương tự.

**Bài 13.** `d(A,B)=10`, `d(A,C)=4`. Không suy được 10 lượt xem quan trọng hơn 4 liên hệ trong nghiệp vụ: Euclidean gốc phụ thuộc **đơn vị và thang đo**. Cần thảo luận biến đổi, chuẩn hóa, trọng số và tiêu chí giá trị sản phẩm.

**Bài 14.** `eps` nhỏ phù hợp nhóm A có thể khiến B bị phân mảnh/noise; `eps` lớn để nối B có thể ghép A với điểm cầu hoặc làm mất ranh giới. HDBSCAN/OPTICS hỗ trợ xem cấu trúc mật độ nhiều mức, nhưng vẫn phụ thuộc metric/scale/parameters, có thể loại noise và không tự bảo đảm cụm đúng hay có tác động nhân quả.

**Bài 15.** **Không điền 0 cho recency** vì 0 nghĩa “vừa hoạt động”. Nếu không có event thật trong cửa sổ, giữ **NULL + no-event flag** hoặc một **capped proxy có chú thích**; nếu thiếu vì tracking lỗi, phải xử lý measurement quality trước. Features và scaler dùng cho can thiệp thời điểm `T` chỉ lấy dữ liệu quan sát **trước T**, không rò rỉ bookings/outcomes sau T.

**Bài 16.** Trong scikit-learn DBSCAN, noise **−1**; trong R `dbscan` thường là **0**. Cluster IDs của hai triển khai không có ý nghĩa chung và có thể hoán đổi giữa lần fit; cần so theo **membership/overlap hoặc ARI**, không ghép raw label number.

**Bài 17.** Silhouette trên 23 điểm đã gán **loại 3 noise khỏi population**, và Euclidean silhouette có thể ít phù hợp với các nhóm phi lồi. Cần báo **coverage/noise rate, cluster sizes, stability qua tham số/snapshot, feature profiles, identity/telemetry QA và khả năng hành động/outcomes**.

**Bài 18.** Ví dụ: “DBSCAN trên 26 điểm hành vi 2D giả định, với khoảng cách Euclidean, eps=1,05 và min_samples=3, tạo hai cụm 10 điểm hình chữ L và 13 điểm hình chữ U. Trong 26 điểm có 19 core, 4 border và 3 noise chưa thuộc miền mật độ. Khả năng đi theo chuỗi core giúp thuật toán nhận dạng các hình phi lồi mà không buộc mọi người về một tâm. Ba điểm noise không tự chứng minh lỗi hoặc gian lận. Một eps chung sẽ kém phù hợp nếu các nhóm trong dữ liệu thật có mật độ quá khác nhau, khi ấy cần so HDBSCAN/OPTICS và độ nhạy cấu hình. Trước khi dùng cho sản phẩm, cần kiểm tra grain/user identity, event contract, scaling và số người noise. Chỉ nên đặt tên phân khúc sau khi xem đặc trưng gốc và phải tránh các ứng dụng thiếu công bằng hoặc loại trừ người thuê. Không thể kết luận từ hình học toy rằng đã tìm được các phân khúc thật.”

</details>

## Checklist chuẩn bị và công bố một phân khúc theo mật độ

- [ ] Đã xác định **câu hỏi kinh doanh**: khám phá hành vi, phát hiện nhóm hiếm hay phục vụ một can thiệp cụ thể.
- [ ] Đã chốt **population, tenant, grain một user/snapshot, cửa sổ và timezone**.
- [ ] Đã dùng **đặc trưng có nghĩa nghiệp vụ**, không đưa ID làm tọa độ.
- [ ] Đã chuẩn hóa event semantics, dedup transport retries, kiểm tra missing và dữ liệu test/bot.
- [ ] Đã tách **không có activity thật** khỏi **tracking không quan sát được**.
- [ ] Đã chốt snapshot, cắt đặc trưng **trước outcome**, tránh future leakage.
- [ ] Đã kiểm tra đơn vị, skew, outliers, currency và sự mất cân bằng thang đo giữa các biến.
- [ ] Đã giải thích feature transformation, scaler, feature weights, metric và phiên bản pipeline.
- [ ] Nếu dùng embedding/reduction, đã kiểm tra **mức độ bảo toàn khoảng cách/lân cận**.
- [ ] Đã nêu `eps` và `min_samples` cùng quy ước **tính cả query point**.
- [ ] Phân biệt **core, border, noise**, không gọi border là noise.
- [ ] Không áp đặt trước số cụm `K` cho DBSCAN; số cụm được thuật toán phát hiện theo cấu hình.
- [ ] Đã thử k-distance plot và sensitivity grid hợp lý, không tuyên bố elbow là giải pháp tối ưu tự động.
- [ ] Có so sánh **hình dạng phi lồi** với hạn chế của phân hoạch theo tâm.
- [ ] Đã kiểm tra mật độ có **quá khác nhau** giữa các nhóm khiến một eps chung thất bại không.
- [ ] Cân nhắc HDBSCAN/OPTICS khi phù hợp, nhưng không cho là đảm bảo tìm cụm “đúng”.
- [ ] Có **noise count/rate, cluster count/sizes**, cùng mẫu số toàn population.
- [ ] Đã kiểm tra bất biến tổng số điểm, không làm mất user khi JOIN event/features.
- [ ] Nếu dùng silhouette, đã nêu rõ **noise được xử lý thế nào** và giới hạn với cụm phi lồi.
- [ ] Có đánh giá stability theo tham số, lấy mẫu và snapshot; không coi nhãn số là cố định qua kỳ.
- [ ] Mọi **nhãn nghiệp vụ** dựa trên phân phối features gốc, ví dụ thực và kiểm chứng chuyên môn.
- [ ] Có monitoring tracking drift, cluster drift, feature drift, schema/model version.
- [ ] Có phương án cho user mới/không thuộc cụm; không tự ép mọi người vào cụm gần nhất.
- [ ] Đã xem rủi ro privacy, fairness, access control; tránh phân biệt đối xử trong tiếp cận nhà ở.
- [ ] Nếu cần quyết định can thiệp, có thiết kế đánh giá **incremental outcomes** và guardrails, không quy causal effect từ clustering.

## Ghi nhớ

**DBSCAN phân cụm dựa trên các miền điểm đủ dày và liên thông, nên có thể nhận ra các nhóm chữ L, chữ U hoặc vòng tròn mà một tâm trung bình không mô tả tốt.** Với `min_samples=3` **tính cả bản thân** và `eps=1,05` trong bộ 26 điểm giả định, kết quả là **hai cụm gồm 10 và 13 điểm**, **19 core**, **4 border** và **3 noise** — noise chiếm **3/26≈11,54%** nhưng **không tự là dữ liệu sai**. Trong ví dụ 50 điểm độc lập, hai vòng đồng tâm có **16 và 32 điểm core**, cùng **2 noise**; DBSCAN tách được hai vòng dù K-means Euclidean với hai tâm không thể chia chính xác hai vòng lồng nhau bằng một đường thẳng. **Hình dạng phi lồi khác với mật độ không đồng đều**: một `eps` toàn cục có thể thất bại khi các nhóm quá dày/thưa khác nhau, khi đó nên đánh giá thêm HDBSCAN/OPTICS. Đối với **DATA_ANALYTICS**, hãy bắt đầu từ grain và đặc trưng hành vi đúng, kiểm soát metric/scaling/tham số, giữ toàn bộ noise trong báo cáo, đánh giá tính ổn định và giải thích ý nghĩa bằng dữ liệu nghiệp vụ. **Phân cụm tạo giả thuyết về các nhóm hành vi, không tự chứng minh nguyên nhân hay hợp thức hóa quyết định bất công đối với người dùng.**





