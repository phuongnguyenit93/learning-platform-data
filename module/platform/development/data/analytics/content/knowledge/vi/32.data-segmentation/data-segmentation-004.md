# K-means và lựa chọn số cụm theo nhiều tiêu chí

Một nền tảng cho thuê muốn hiểu **những kiểu hành vi tìm nhà** khác nhau: có người chỉ ghé xem vài tin, có người tìm kiếm đều đặn, có người liên hệ rất nhiều, và cũng có người xem hàng trăm tin nhưng ít gửi yêu cầu. Nếu chỉ chia nhóm theo một ngưỡng như “xem trên 50 tin”, chúng ta có thể bỏ lỡ **các tổ hợp hành vi**. Thuật toán **K-means** giúp phân nhóm dựa trên nhiều biến số cùng lúc, nhưng một câu hỏi khó hơn việc chạy thuật toán là:

> **Nên chọn bao nhiêu cụm (`k`) để kết quả vừa mô tả dữ liệu tương đối tốt, vừa ổn định, vừa đủ rõ ràng và hữu ích cho quyết định kinh doanh?**

Chọn `k` bằng đúng một điểm số — chẳng hạn “elbow nhìn có vẻ ở 4” hoặc “silhouette cao nhất” — có thể dẫn tới các cụm **không ổn định, quá nhỏ, khó diễn giải hoặc thiếu giá trị vận hành**. Bài này trình bày cách lựa chọn `k` theo **nhiều tiêu chí**, trong bối cảnh chương **Phân khúc dữ liệu** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python/R khám phá dữ liệu, kiểm tra tính hợp lý và chỉ đưa ra khuyến nghị trong phạm vi bằng chứng hỗ trợ.

Toàn bộ số liệu trong bài là **dữ liệu minh họa được tạo cho mục đích học tập**. Các nhóm hành vi, tên trường, mã SQL và ví dụ quyết định **không phải dữ liệu khách hàng thật**, không khẳng định có bốn nhóm tự nhiên tồn tại trong một thị trường cụ thể.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích bài toán phân khúc **không giám sát**, mục tiêu của K-means và vai trò của số cụm `k`.
2. Chọn **đơn vị phân tích, cohort, thời điểm chốt dữ liệu** và các đặc trưng phù hợp mục tiêu kinh doanh.
3. Nhận diện tác động của **thang đo, ngoại lệ, phân phối lệch, tương quan biến, dữ liệu thiếu và rò rỉ thời gian**.
4. Hiểu **centroid, inertia/WCSS, khoảng cách Euclid** và giới hạn hình học của K-means.
5. Tính, đọc và so sánh **elbow**, **silhouette**, **Calinski–Harabasz** và **Davies–Bouldin** đúng hướng tối ưu.
6. Đánh giá **độ ổn định** trước seed/khởi tạo và tái lấy mẫu bằng **Adjusted Rand Index (ARI)** trên cùng tập tham chiếu.
7. Kiểm tra **kích thước cụm, tính diễn giải, khả năng phân biệt, quyền riêng tư, sự công bằng và khả năng triển khai**.
8. Chọn `k` bằng **quy trình quyết định đa tiêu chí**, nhận diện đánh đổi thay vì coi một score là chân lý.
9. Thực hiện mô phỏng tự chứa bằng **NumPy/pandas/scikit-learn** và phép tính K-means bằng **R**.
10. Đặt tên cụm theo **hành vi thực được quan sát**, không theo số hiệu label hoặc phỏng đoán đặc điểm nhạy cảm.
11. Đánh giá các cụm bằng **hành vi tương lai ngoài cửa sổ tạo đặc trưng**, không biến đánh giá thành leakage.
12. Viết báo cáo có thể tái lập và một **khuyến nghị sử dụng phân khúc có điều kiện**.

## 2. Khi nào K-means phù hợp với câu hỏi kinh doanh?

Ví dụ câu hỏi chính:

> “Trong nhóm người tìm thuê có hoạt động hợp lệ 30 ngày gần nhất, có những **mẫu kết hợp** giữa mức hoạt động, tìm kiếm, lượt xem tin, liên hệ hợp lệ và độ gần của lần dùng cuối không? Chúng ta có thể mô tả chúng thành vài nhóm đủ lớn để thiết kế nghiên cứu sản phẩm tiếp theo không?”

Đây là **phân khúc mô tả**, không phải dự báo một nhãn đã biết hay chứng minh một can thiệp làm tăng conversion.

| Mục tiêu | K-means có thể hỗ trợ? | Điều không được suy ra |
| --- | --- | --- |
| Nhóm người có **hành vi số học tương tự** | **Có**, nếu khoảng cách và biến phù hợp | Không chứng minh có “tính cách” cố định |
| Tạo nhóm có hồ sơ hành vi dễ đọc | **Có**, sau profiling và kiểm toán | Không bảo đảm mỗi cụm là một nhu cầu độc nhất |
| Xem cụm nào có mức liên hệ nền khác | **Có**, phân tích mô tả | Không suy nguyên nhân của khác biệt |
| Dự đoán ai sẽ liên hệ trong 7 ngày tới | **Có thể dùng nhãn cụm như một feature**, cần đánh giá ngoài mẫu | K-means **không tự** là mô hình xác suất conversion |
| Chứng minh gửi thông báo cho cụm A sẽ hiệu quả | **Không** chỉ từ phân cụm | Cần A/B hoặc thiết kế nhân quả phù hợp |
| Tạo cụm từ danh mục, text, quan hệ mạng tùy ý | Không trực tiếp bằng Euclid thông thường | Cần biểu diễn/thuật toán và đánh giá phù hợp |

Nếu business chỉ cần ngưỡng rõ như “người có ≥5 liên hệ hợp lệ trong 30 ngày”, **rule-based segmentation** có thể minh bạch và ổn định hơn K-means. Không dùng clustering chỉ để tăng độ phức tạp.

## 3. Định nghĩa đơn vị, quần thể và thời điểm chốt trước khi học cụm

Với ví dụ nền tảng cho thuê, định nghĩa:

| Thành phần | Quy tắc minh họa |
| --- | --- |
| **Đơn vị phân tích** | **Một `user_id` người tìm thuê**, một dòng/người |
| **Thời điểm snapshot** | `2026-12-01 00:00 UTC` |
| **Lookback 30 ngày** | `[2026-11-01 00:00 UTC, 2026-12-01 00:00 UTC)` |
| **Eligibility** | Người tìm thuê có **ít nhất một hoạt động hợp lệ** trong 30 ngày, thuộc phạm vi được phép phân tích |
| **Số đơn vị trong dữ liệu học tập** | **480 người**, mỗi người xuất hiện đúng một dòng |
| **Feature sources** | Các sự kiện và kết quả sản phẩm **đã xảy ra trong lookback** |
| **Không dùng trong training** | Event tương lai `[2026-12-01,2026-12-08)`; nhãn profile giả định của bộ mô phỏng |
| **Mục đích** | Mô tả các mức độ sử dụng khác nhau, không phải gắn nhãn nguyên nhân |

Mốc **snapshot** quyết định hai điều rất quan trọng: dữ liệu nào là **quá khứ có thể sử dụng** và dữ liệu nào là **tương lai không được rò vào mô hình**.

### 3.1. Vì sao không gom người tìm thuê và chủ tin cùng một bảng?

Người tìm thuê có hành vi tìm/xem/liên hệ; chủ tin đăng có hành vi cập nhật tin, xác nhận availability hoặc xử lý yêu cầu. Nếu ép họ vào cùng tập feature mà 50% biến luôn bằng 0 vì **không áp dụng với vai trò đó**, K-means thường chỉ tái hiện **phân loại vai trò**. Khi mục tiêu là phân khúc người tìm thuê, trước hết chọn đúng **cohort cùng công việc sử dụng**; nếu cần clustering toàn nền tảng, phải thiết kế không gian đặc trưng phù hợp các vai trò và ghi rõ giới hạn.

### 3.2. Vì sao không lấy một dòng mỗi event?

K-means xem **mỗi hàng là một điểm**. Nếu tạo 10.000 hàng event nhưng muốn nhóm **người**, người nhiều event đóng góp nhiều điểm và thuật toán đang nhóm **sự kiện**, không nhóm người. Cần tổng hợp event **theo user** ở cùng lookback, rồi kiểm tra `COUNT(DISTINCT user_id)` trước khi phân cụm.

## 4. Năm đặc trưng số học của bộ dữ liệu minh họa

| Feature | Định nghĩa tại snapshot | Miền giá trị và lưu ý |
| --- | --- | --- |
| `active_days_30d` | Số ngày UTC khác nhau có hoạt động hợp lệ | **1–30 ngày** trong cohort đang hoạt động |
| `searches_30d` | Số lượt tìm kiếm có chủ đích, hợp lệ | Số đếm ≥0, có thể lệch phải |
| `detail_views_30d` | Số lượt mở chi tiết tin hợp lệ | Số đếm ≥0, dễ có người xem rất nhiều |
| `valid_contacts_30d` | Số yêu cầu liên hệ được xác nhận hợp lệ | Số đếm ≥0, **không** phải tỷ lệ chuyển đổi |
| `recency_days` | Số ngày tròn từ **hoạt động hợp lệ cuối** tới snapshot | **0–29 ngày** trong bộ ví dụ |

Các cột có **đơn vị khác nhau**: ngày, lượt tìm kiếm, lượt xem tin, số liên hệ. Dù tất cả đều là số, chúng **không thể đưa thẳng vào khoảng cách Euclid rồi coi mỗi cột có trọng số cân bằng**.

### 4.1. Số sự kiện không luôn biểu thị giá trị cao

Người có **100 lượt xem nhưng 0 liên hệ** có thể đang tìm rất kỹ, không thấy nguồn cung phù hợp, đang so sánh, hoặc chỉ duyệt tham khảo. Không tự gọi họ “khách hàng giá trị thấp” vì số liên hệ bằng 0; cần nhìn **nhu cầu, chất lượng kết quả và cơ hội chuyển đổi**.

Ngược lại, người có nhiều `valid_contacts_30d` không nhất thiết tốt hơn cho mọi mục tiêu: có thể tạo quá nhiều yêu cầu không phù hợp, hoặc phải thử nhiều lần vì nguồn cung kém. Một phân khúc là **mô tả hình thái hành vi**, không tự là thứ hạng giá trị đạo đức hay giá trị kinh tế.

### 4.2. Cân nhắc biến trùng thông tin

`searches_30d` và `detail_views_30d` thường cùng tăng với mức hoạt động. Nếu đưa cả hai vào K-means, khía cạnh “mức độ sử dụng” có thể được **trọng số gián tiếp hai lần**. Hãy xem hệ số tương quan, ý nghĩa biến và thử bỏ bớt biến/nhóm biến trước khi chốt mô hình.

## 5. Dữ liệu học tập: bốn khuôn hành vi tạo dữ liệu, không phải đáp án clustering

Để người học có thể chạy ví dụ tự chứa, ta **sinh 480 người** từ **bốn công thức giả định, mỗi công thức 120 người**. Đây là cách tạo dataset đa dạng, **không có nghĩa K-means phải tìm đúng bốn cụm**.

| Khuôn sinh dữ liệu *ẩn* | `active_days_30d` trung tâm | `searches_30d` | `detail_views_30d` | `valid_contacts_30d` | `recency_days` |
| --- | ---: | ---: | ---: | ---: | ---: |
| A — tương tác ít, lâu chưa quay lại | 2 | 3 | 6 | 0 | 20 |
| B — tìm hiểu mức vừa | 7 | 15 | 34 | 1 | 9 |
| C — thường xuyên liên hệ | 12 | 25 | 64 | 8 | 3 |
| D — xem rất nhiều, ít liên hệ | 14 | 43 | 130 | 1 | 3 |

**Đây là các tâm dùng để sinh dữ liệu kèm nhiễu ngẫu nhiên, không phải trung bình mẫu sau khi sinh**. Dữ liệu bị chặn ở các miền hợp lệ, nên trung bình thực có thể lệch khỏi tâm. Ký hiệu A–D chỉ để **giải thích cách mô phỏng**; trường `generating_pattern` sẽ **không** được đưa vào tập đặc trưng dùng K-means hoặc dùng để chọn `k`.

Nếu thuật toán trả 3 cụm, đó không tự là lỗi: hai khuôn có thể chồng lấn ở không gian chuẩn hóa. Nếu trả 5 cụm, thuật toán có thể tách một khuôn thành hai vùng có ý nghĩa thống kê; điều cần xem là **tính ổn định và mục tiêu kinh doanh**, không cưỡng ép mô hình khớp dữ liệu sinh.

## 6. K-means tối ưu đại lượng nào?

Cho dữ liệu số đã biến đổi/chuẩn hóa `x_1,\dots,x_n\in\mathbb{R}^p` và số cụm `k`:

\[
\boxed{
J_k=\sum_{j=1}^{k}\sum_{i\in C_j}
\lVert x_i-\mu_j\rVert_2^2
}
\]

Trong đó:

- `C_j` là tập điểm được gán cho cụm `j`;
- `\mu_j` là **trung bình tọa độ** của các điểm trong cụm;
- `\lVert x_i-\mu_j\rVert_2^2` là **bình phương khoảng cách Euclid**;
- `J_k` thường được gọi là **WCSS**, **within-cluster sum of squares** hoặc **inertia**.

K-means tìm cách làm **tổng sai lệch bình phương trong từng cụm nhỏ nhất**; nó **không tối ưu trực tiếp** conversion, lifetime value, fairness, độ ổn định hay chi phí chiến dịch.

### 6.1. Các bước thuật toán Lloyd

1. Chọn `k` tâm khởi tạo, thường theo **k-means++**.
2. **Assignment:** gán mỗi điểm vào tâm gần nhất theo Euclid.
3. **Update:** lấy trung bình các điểm được gán làm tâm mới.
4. Lặp assignment/update cho tới khi thay đổi nhỏ, hội tụ hoặc hết `max_iter`.
5. Lặp với nhiều khởi tạo `n_init` và thường giữ nghiệm có **inertia thấp nhất**.

~~~mermaid
flowchart TD
    A["Chốt cohort + features + scaling"] --> B["Chọn k và khởi tạo k-means++"]
    B --> C["Gán người vào tâm gần nhất"]
    C --> D["Cập nhật centroid"]
    D --> E{"Hội tụ hoặc max_iter?"}
    E -->|Chưa| C
    E -->|Rồi| F["Ghi inertia, labels, sizes, metrics"]
    F --> G["So nhiều k, seeds và sampling"]
    G --> H["Profile + đánh giá vận hành"]
~~~

### 6.2. Tại sao phải thử nhiều khởi tạo?

Hàm mục tiêu K-means **không lồi** đối với cả assignments và centroids, nên thuật toán có thể hội tụ vào **nghiệm cục bộ** khác nhau tùy tâm ban đầu. `random_state` chỉ làm một lần chạy **tái lập được**, không chứng minh phân khúc ổn định. `n_init=20` giúp giảm rủi ro gặp nghiệm khởi tạo kém, nhưng độ ổn định theo **đổi dữ liệu hoặc đổi thời gian** vẫn cần đánh giá riêng.

### 6.3. Nhãn cụm không có thứ tự và không bất biến giữa lần fit

Nếu `cluster=0` trong mô hình hôm nay tương ứng nhóm tìm kiếm ít, một lần fit khác có thể đánh nhãn `cluster=2` cho cùng hình thái. **Số 0, 1, 2, 3 là ID kỹ thuật, không phải thứ hạng**. Muốn so tên cụm qua kỳ, cần matching theo hồ sơ/centroid hoặc quy tắc mapping được kiểm tra, không chỉ join theo số label.

## 7. Hình học của K-means: khi nào nó có thể thất bại?

K-means dựa vào **khoảng cách Euclid và trung bình**. Nó thường phù hợp hơn khi các cụm tương đối **gọn, có dạng gần cầu trong không gian đã chuẩn hóa**, khoảng cách giữa cụm có ý nghĩa, và các điểm không có ngoại lệ quá áp đảo.

Một số trường hợp cần cân nhắc phương pháp khác:

| Dữ liệu/tình huống | Vấn đề với K-means | Hướng thay thế hoặc kiểm tra |
| --- | --- | --- |
| Cụm hình **vòng cung, hai vòng tròn đồng tâm** | Chia theo Voronoi quanh tâm không theo hình phi tuyến | DBSCAN/HDBSCAN, spectral, phân tích cấu trúc |
| Cụm **mật độ rất khác nhau** | Cụm lớn bị chia, cụm nhỏ bị gộp | GMM, density-based, kiểm tra sampling |
| Nhiều **ngoại lệ** | Bình phương khoảng cách làm tâm bị kéo lệch | Robust scaling, xử lý lỗi/outlier, k-medoids |
| Hàng ngàn biến nhiễu | Khoảng cách Euclid khó phân biệt | Feature selection, embedding/PCA có kiểm tra |
| Dữ liệu chủ yếu **nhị phân/danh mục** | Mean và Euclid có thể không đúng ngữ nghĩa | k-modes/k-prototypes, Gower + PAM |
| Nhu cầu **segment cố định, dễ giải thích cho vận hành** | Biên K-means đổi theo tập huấn luyện | Rule-based hoặc mô hình có quy tắc rõ |
| Phải giải thích **quy tắc phân lớp công khai** | Centroid không minh bạch như rule đơn giản | Decision tree surrogate kèm fidelity, hoặc rules |

**Không nên “chữa” mọi vấn đề bằng tăng `k`.** Nếu sai đặc trưng, sai đơn vị hoặc sai metric khoảng cách, chọn số cụm tốt hơn cũng không làm kết luận có nghĩa.

## 8. Vì sao chọn `k` phải dựa nhiều tiêu chí?

Với **`k=1`**, tất cả nằm chung một nhóm, mô tả thô nhưng dễ quản lý. Tăng `k` thường giúp giảm khoảng cách đến tâm, song càng nhiều cụm thì:

- Mô hình **khớp dữ liệu huấn luyện** chi tiết hơn;
- Cụm có thể **nhỏ và không ổn định**;
- Cần nhiều chiến lược nội dung, thử nghiệm và quy trình vận hành hơn;
- Dễ phân tách những khác biệt không quan trọng;
- Dễ làm lộ nhóm nhỏ hoặc tạo phân loại không công bằng nếu thiếu kiểm soát.

Mục tiêu là tìm **đánh đổi hợp lý** giữa độ gọn/separation, tính ổn định, tính diễn giải, quy mô và khả năng hành động — chứ không tối đa một điểm số đơn lẻ.

Các tiêu chí sẽ được dùng:

| Tiêu chí | Câu hỏi | Hướng mong muốn | Hạn chế |
| --- | --- | --- | --- |
| **Inertia/WCSS** | Điểm có gần tâm của mình? | **Thấp hơn** | Luôn có xu hướng giảm khi tăng `k`, không tự xác định `k` tối ưu |
| **Elbow** | Tăng `k` tiếp còn cải thiện nhiều? | Tìm vùng **lợi ích cận biên giảm** | “Khuỷu tay” có thể không rõ và phụ thuộc scale |
| **Silhouette** | Điểm gần cụm mình hơn cụm khác? | **Cao hơn** | Có thể ưu ái ít cụm, hình gần cầu, không biết business |
| **Calinski–Harabasz** | Tách biệt giữa cụm so với phân tán nội cụm? | **Cao hơn** | Có thể thích `k` lớn trong một số hình học |
| **Davies–Bouldin** | Cụm tương tự/đè nhau bao nhiêu? | **Thấp hơn** | Trung bình theo cụm, nhạy hình dạng và scale |
| **Stability (ARI)** | Thay mẫu/seed có giữ assignment gần nhau? | **Cao hơn** | Mô hình ổn định chưa chắc hữu ích; phải so trên cùng điểm |
| **Cluster sizes** | Có nhóm quá nhỏ không? | Phù hợp mục tiêu/kế hoạch | Không có ngưỡng phổ quát |
| **Actionability** | Có thể mô tả, phân biệt và kiểm chứng giá trị? | Rõ, có khả năng triển khai | Cần kiến thức nghiệp vụ, không có metric số hoàn hảo |
| **Governance** | Có vi phạm quyền riêng tư/định kiến? | Rủi ro được kiểm soát | Điểm số thống kê không phát hiện mọi rủi ro |

## 9. Inertia/WCSS và phương pháp elbow

Ở một giá trị `k`:

\[
WCSS(k)=\sum_{j=1}^k\sum_{i\in C_j}
\lVert x_i-\mu_j\rVert_2^2.
\]

Với nghiệm **tối ưu toàn cục**, `WCSS(k+1)\le WCSS(k)` (thêm cụm không khiến mục tiêu tối ưu xấu đi). Trong thực tế, nghiệm K-means từ **khởi tạo cục bộ** có thể không hoàn hảo nên chuỗi ước lượng trên nhiều `k` không giảm trơn tuyệt đối; nếu thấy điểm bất thường, hãy kiểm tra preprocessing, seeds, hội tụ và tăng `n_init`.

Elbow tìm `k` mà **mức giảm WCSS bắt đầu chậm lại đáng kể**.

### 9.1. Một ví dụ số học độc lập

Bảng dưới đây là **một minh họa toán học riêng**, **không phải kết quả chạy mã cho 480 người**:

| `k` | WCSS giả định | Mức giảm so `k` trước | Giảm tương đối |
| ---: | ---: | ---: | ---: |
| 1 | 2.400 | — | — |
| 2 | 1.460 | **940** | **39,17%** |
| 3 | 1.040 | **420** | **28,77%** |
| 4 | 790 | **250** | **24,04%** |
| 5 | 710 | **80** | **10,13%** |
| 6 | 650 | **60** | **8,45%** |

Có thể xem vùng `k=4` là một **ứng viên elbow**, vì `k=5` chỉ giảm thêm 80 đơn vị so với giảm 250 ở `k=4`. Nhưng “khuỷu tay” là **đánh giá hình dạng đường**, không có chứng chỉ thống kê. Cần xem các metric khác, đặc biệt nếu 4 cụm chỉ tạo ra một nhóm 5 người và ba nhóm rất lớn.

### 9.2. Elbow không tự giải thích giá trị `k`

- Đường WCSS đôi khi **giảm mượt** không có elbow nổi bật.
- Mức WCSS phụ thuộc **feature scaling, số biến, số mẫu và đơn vị khoảng cách**.
- Không so inertia giữa hai lần dùng **bộ đặc trưng hoặc scaler khác nhau** như thể một chỉ số tuyệt đối tương đương.
- Việc chuẩn hóa không làm “mất tính chủ quan”; nó chỉ thể hiện **một lựa chọn trọng số biến**.

## 10. Silhouette: gần cụm mình, xa cụm khác?

Với mỗi điểm `i`:

- `a(i)` là **khoảng cách trung bình** từ `i` tới các điểm khác trong **cùng cụm**.
- `b(i)` là khoảng cách trung bình **nhỏ nhất** từ `i` tới các điểm trong **một cụm khác**.

Hệ số silhouette:

\[
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}.
\]

Với điểm là **singleton cluster**, theo quy ước phổ biến đặt `s(i)=0`. Silhouette trung bình lấy trung bình `s(i)` trên các điểm:

- Gần **+1**: điểm tương đối gần cụm mình và xa cụm lân cận.
- Gần **0**: điểm nằm giữa các cụm hoặc hai cụm sát nhau.
- **Âm**: điểm có thể gần một cụm khác hơn cụm đang được gán.

**Silhouette chỉ được định nghĩa khi có ít nhất 2 cụm và ít hơn số điểm**: không thể tính ý nghĩa cho `k=1` hoặc mỗi điểm là một cụm.

### 10.1. Vì sao silhouette cao nhất không tự là đáp án?

K-means có thể tách dữ liệu thành **hai nhóm rất rõ** (ví dụ ít hoạt động và nhiều hoạt động) cho silhouette cao; nhưng doanh nghiệp có thể cần tách nhóm “xem rất nhiều nhưng liên hệ ít” khỏi “liên hệ mạnh” dù silhouette giảm nhẹ ở `k=3` hoặc `k=4`. Ngược lại, thêm quá nhiều cụm cho silhouette thấp và nhóm không ổn định sẽ khó giải thích.

**Câu hỏi:** mức silhouette giảm khi tăng `k` có đánh đổi được với **hồ sơ cụm khác biệt có giá trị** không? Nếu không có lý do rõ, thường nên ưu tiên mô hình đơn giản hơn.

### 10.2. Kiểm tra silhouette theo từng cụm, không chỉ trung bình

Một trung bình `0,45` có thể che một cụm lớn `0,60` và một cụm nhỏ nhiều điểm âm. Cần:

1. Silhouette **mean/median** và **phân phối** theo cụm.
2. Tỷ lệ điểm có `s(i)<0`.
3. Những cụm với `n` nhỏ và silhouette thấp.
4. Trường hợp các điểm phân biệt kém có lý do dữ liệu/feature.

Không tự xem silhouette âm là “người dùng sai”: có thể chỉ là giới hạn của mô hình Euclid với hành vi liên tục.

## 11. Calinski–Harabasz: tương quan between/within

**Calinski–Harabasz (CH)** đánh giá mức tách giữa cụm so với phân tán trong cụm:

\[
CH(k)=\frac{B_k/(k-1)}{W_k/(n-k)},
\qquad 2\le k<n.
\]

Trong đó:

- `B_k` là **between-cluster dispersion**, tổng bình phương khoảng cách từ các tâm tới tâm toàn bộ, có trọng số kích thước cụm.
- `W_k` là **within-cluster dispersion** — cùng loại đại lượng với inertia.
- `n` là số điểm, `k` là số cụm.

**Hướng đọc:** thường **CH cao hơn** cho thấy độ tách tốt hơn tương đối với độ phân tán trong cụm.

**Hạn chế:** CH có thể ưu tiên chia nhỏ khi dữ liệu/hình dạng cụm phù hợp với cách nó đo dispersion; nó cũng không đo việc cluster có tên/hành động kinh doanh hợp lý hay không. Không so CH khi dùng một preprocessing khác mà quên điều kiện.

## 12. Davies–Bouldin: mức tương tự lớn nhất giữa các cụm

**Davies–Bouldin (DB)** dựa trên độ phân tán trong cụm `S_i` và khoảng cách giữa hai tâm `M_{ij}`:

\[
DB(k)=\frac{1}{k}
\sum_{i=1}^{k}
\max_{j\ne i}
\left(\frac{S_i+S_j}{M_{ij}}\right).
\]

Theo cách tính chuẩn, `S_i` thường là **khoảng cách Euclid trung bình từ các điểm cụm i tới tâm i**, còn `M_{ij}` là khoảng cách Euclid giữa hai tâm.

- **DB thấp hơn**: các cụm tương đối **gọn và tách xa** nhau hơn.
- **DB cao hơn**: có một số cụm gần/đè nhau hoặc phân tán lớn.

Nếu hai tâm trùng nhau hoặc dữ liệu suy biến, công thức có thể gặp tình huống không xác định/phi ổn định; công cụ thư viện có thể xử lý kỹ thuật nhưng nên **kiểm tra dữ liệu trùng và số cụm hữu hiệu**.

### 12.1. CH và DB không độc lập tuyệt đối

Cả hai đều phản ánh **độ gọn và phân cách trong không gian Euclid**, nên không phải “hai lá phiếu hoàn toàn độc lập” cho một giá trị `k`. Nếu cả CH và DB cùng ủng hộ `k=4`, đó là tín hiệu hữu ích; nhưng nếu biến đầu vào được chuẩn hóa không hợp lý, cả hai vẫn có thể đồng thuận với một **phân khúc sai câu hỏi**.

## 13. Độ ổn định cụm: thay dữ liệu một chút thì điều gì xảy ra?

Một mô hình có silhouette tốt nhưng thành viên cụm **đổi liên tục** khi thay seed, thay 20% mẫu hoặc cập nhật tháng dữ liệu có thể khó dùng cho:

- Quản lý nhóm người dùng trong CRM.
- Lặp lại thử nghiệm với cùng đối tượng.
- Giải thích biến động quy mô cụm theo tháng.
- Phân bổ nguồn lực theo chân dung người dùng.

Cần đánh giá ít nhất:

1. **Random-start stability:** thử khởi tạo khác nhau cho cùng dữ liệu (ngoài `n_init` bên trong một lần fit).
2. **Subsample stability:** fit trên nhiều tập con rồi **so labels trên cùng một tập người tham chiếu**.
3. **Temporal stability:** áp mô hình cố định lên snapshot khác theo quy tắc, so hồ sơ/di chuyển hợp lý.
4. **Feature stability:** đổi hợp lý bộ biến, trọng số hoặc winsorization và xem cụm có quá nhạy không.

### 13.1. Adjusted Rand Index (ARI)

**ARI** so mức giống nhau của hai phân hoạch trên **cùng một tập điểm**, điều chỉnh mức trùng khớp có thể xảy ra ngẫu nhiên:

- **1**: hai phân hoạch hoàn toàn tương đương.
- **Gần 0**: mức tương đồng gần kỳ vọng ngẫu nhiên trong cơ chế tham chiếu.
- **Âm**: mức phù hợp thấp hơn kỳ vọng ngẫu nhiên; có thể xảy ra.

ARI **bất biến với cách đặt số nhãn cụm** (đổi cluster 0 thành 3 không làm ARI thay đổi).

**Không** tính ARI trực tiếp giữa labels của 100 người sample A và labels của 100 người sample B **khác ID và khác thứ tự**. Hai vector muốn so bằng ARI phải là **assignment cho đúng cùng các đơn vị tham chiếu**.

### 13.2. Một thiết kế kiểm tra stability có thể tái lập

Trong ví dụ code:

1. Chừa một **reference panel** cố định gồm **20% của 480 người = 96 người**.
2. Lặp nhiều lần: lấy **80% từ phần 384 người còn lại**, fit **scaler và K-means** trên tập con.
3. Dùng mô hình mỗi lần để **dự đoán cluster cho đúng 96 người reference**.
4. Tính ARI cho các cặp phân hoạch của **cùng 96 người**.
5. Báo **median/min/percentiles ARI** và nhận diện những `k` nhạy với sampling.

Thiết kế này đánh giá **mức nhất quán assignment trên panel**, không phải một điểm số dự đoán nhãn thật. Nếu panel chỉ 96 người, kết quả cũng có độ biến động; với dữ liệu thật cần đủ mẫu và kiểm tra đại diện của panel.

## 14. Kích thước cụm: có nhóm quá nhỏ hoặc quá lớn?

Ví dụ định nghĩa kiểm tra vận hành:

- **Mỗi cụm tối thiểu 5%** của tập 480 người, tức ít nhất **24 người**; đây là **ngưỡng giả định của bài**, không phải quy tắc khoa học chung.
- Không có cụm đơn lẻ chứa gần như tất cả người dùng trừ khi đó thực sự là kết quả có ý nghĩa.
- Có đủ người trong cụm để **tổng hợp riêng** mà không tiết lộ cá nhân, và đủ quy mô để có hành động sản phẩm.
- Nếu muốn thử nghiệm trong mỗi cụm, cỡ mẫu phải phù hợp **MDE/power** của thử nghiệm; 24 người thường không đủ cho nhiều A/B về conversion.

**Không tự gộp các cụm nhỏ chỉ để đạt ngưỡng** mà không xem tâm/khác biệt. Nếu một nhóm rất nhỏ nhưng có ý nghĩa nghiệp vụ, có thể cần **xử lý quy tắc riêng hoặc mô hình khác** thay vì ép K-means không nhận ra nó.

### 14.1. Balance không phải mục tiêu mặc định của K-means

K-means không yêu cầu mỗi cụm có `n/k` người. Cụm kích thước **260, 110, 75, 35** vẫn có thể phù hợp nếu dữ liệu thể hiện một vùng rất đông và ba vùng nhỏ; kích thước lệch là tín hiệu cần kiểm tra, không tự là lỗi.

Nếu business bắt buộc quy mô cân bằng vì nguồn lực vận hành, đó là một **ràng buộc thiết kế bổ sung**; dùng thuật toán constrained clustering hoặc rule-based planning, không gắn nhãn K-means thông thường là “đã cân bằng”.

## 15. Tính diễn giải và khả năng triển khai cũng là tiêu chí

Sau khi fit `k`, cần lập **cluster profile theo đơn vị gốc**:

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| **Đặc trưng nổi bật** | Cụm nào thực sự khác trung vị chung? |
| **Độ lan rộng** | Mean và median có khác vì outliers? |
| **Tính nhất quán** | Hầu hết người trong cụm có hành vi như tên gọi hay chỉ vài ngoại lệ? |
| **Phân biệt cặp cụm** | Hai cụm có thể ghép mà vẫn giữ câu chuyện kinh doanh? |
| **Hành động tiếp theo** | Có một giả thuyết UX/nguồn cung có thể kiểm chứng không? |
| **Tính sử dụng lâu dài** | Tháng sau, cách gán cụm và mô tả có còn tương đối ổn định? |
| **Rủi ro** | Cụm có chỉ là proxy cho thiết bị/địa bàn/thiếu dữ liệu? |

Không nên đặt tên cụm bằng một kết luận vượt bằng chứng, ví dụ “khách không nghiêm túc”, “người không có khả năng chi trả” hoặc “nhóm dễ thuyết phục”, khi mô hình chỉ có số lượt tìm/xem/liên hệ.

### 15.1. Những tên mô tả tốt hơn

- **“Ít hoạt động gần đây”** thay vì “khách bỏ đi”.
- **“Khám phá ở mức vừa”** thay vì “khách do dự”.
- **“Liên hệ thường xuyên”** thay vì “khách chắc chắn thuê”.
- **“Xem nhiều, ít liên hệ”** thay vì “khách vô giá trị”.

Tên nên bám **đặc trưng đã đo**, có thể đổi sau profiling, và luôn đi kèm **`n` cùng mức độ phân tán**.

## 16. Dữ liệu trước thuật toán: vấn đề quan trọng hơn một điểm số

### 16.1. Kiểm tra missingness và outliers

**0** và **missing** khác nhau. `valid_contacts_30d=0` có thể nghĩa là thực sự không có liên hệ hợp lệ. Nhưng nếu tracking liên hệ bị thiếu ở một phiên bản, `NULL` không được tự gán 0 mà không có QA. Các loại:

- **True zero:** không phát sinh hành động theo nguồn đầy đủ.
- **UNKNOWN:** không có khả năng đo đáng tin.
- **NOT_APPLICABLE:** feature không áp dụng với đối tượng.
- **PENDING:** kết quả chưa chốt ở snapshot.

Không dùng `SimpleImputer(strategy="median")` máy móc nếu thiếu dữ liệu có chọn lọc; một nhóm người thiếu tracking có thể bị đẩy về “cụm trung bình” giả. Cần xác minh nguồn, có thể báo coverage và làm sensitivity theo missingness. Nếu dùng imputation, **fit trên training only** và lưu missing flags khi phù hợp.

Outlier ví dụ một user có **3.000 `detail_views_30d`** có thể do bot, lỗi retry hoặc hành vi thật. Trước khi log/winsorize, kiểm tra **nguồn và định nghĩa**; không loại điểm chỉ vì nó làm silhouette giảm nếu đó là đối tượng kinh doanh hợp lệ.

### 16.2. Log transform khi số đếm lệch phải

Với `x\ge0`:

\[
x'=\log(1+x).
\]

Biến đổi này giữ `0\mapsto0` và làm khác biệt giữa **100 và 1.000 lượt** bớt áp đảo so với biến đếm thô. Trong mã minh họa, áp cho ba biến:

- `searches_30d`,
- `detail_views_30d`,
- `valid_contacts_30d`.

**Không** log `active_days_30d` hoặc `recency_days` trong cấu hình gốc để dễ giải thích; đây là **lựa chọn mô hình**, không phải định luật. Nên xem phân phối trước/sau và chạy sensitivity.

### 16.3. Standardization và khoảng cách Euclid

Với mỗi cột biến đổi `x'_j`:

\[
z_j=\frac{x'_j-\mu_j}{\sigma_j}.
\]

`StandardScaler` biến cột thành mean gần 0, standard deviation gần 1 trên **tập fit**. Khi dùng Euclid, điều này ngăn biến như `detail_views_30d` với miền lớn tuyệt đối tự áp đảo `valid_contacts_30d`. Nhưng standardization **không bảo đảm mọi chiều quan trọng ngang nhau về kinh doanh**; tương quan cao giữa các biến vẫn làm một khía cạnh được nhân trọng số.

**Fit scaler trên dữ liệu dùng huấn luyện**, rồi dùng chính scaler đó để transform những người mới. Không fit một scaler mới riêng cho từng người hoặc cho dữ liệu tương lai nếu mục tiêu là áp cùng hệ thống centroid cố định.

### 16.4. Tránh rò rỉ thông tin tương lai

Nếu muốn đánh giá các cụm có dự báo `valid_contact_confirmed` trong **7 ngày sau snapshot** hay không, không được đưa **chính số liên hệ trong tương lai** vào features dùng clustering. Giữ rõ:

~~~text
LOOKBACK (features)                  FUTURE (evaluation)
2026-11-01 đến trước 2026-12-01      2026-12-01 đến trước 2026-12-08
active days, searches, views,        contact success, retention, outcome
baseline valid contacts, recency     không đi vào fit K-means
~~~

`valid_contacts_30d` trong lookback có thể dùng làm **đặc trưng hành vi nền**, còn kết quả 7 ngày sau dùng cho **hậu kiểm ngoài cửa sổ**, với quyền xử lý hợp lệ và đủ follow-up.

### 16.5. Một feature biến dạng có thể tạo cụm giả

Nếu nhóm Android không phát event `listing_detail_viewed` ở một phiên bản, K-means có thể tách “người không xem tin” chỉ vì **SDK thiếu**, không phải hành vi. Cần so coverage theo platform/version/time trước khi khẳng định các cụm là “kiểu người dùng”.

## 17. Quy trình chọn `k` theo nhiều tiêu chí

Một quy trình an toàn hơn “chạy silhouette và lấy số lớn nhất”:

~~~mermaid
flowchart TD
    A["Câu hỏi kinh doanh và unit/cohort"] --> B["QA feature, leakage, missing/outliers"]
    B --> C["Chốt preprocessing và khoảng k ứng viên"]
    C --> D["Fit nhiều k với đủ khởi tạo"]
    D --> E["Inertia/elbow, silhouette, CH, DB"]
    E --> F["Cluster sizes + âm silhouette + profiling"]
    F --> G["Stability seed/subsample/time"]
    G --> H["So ứng viên theo tiêu chí và rủi ro"]
    H --> I{"Cụm có ích và đủ ổn định?"}
    I -->|Không| J["Xem lại biến, cohort, thang đo hoặc thuật toán"]
    J --> B
    I -->|Có| K["Chốt k, version, thử nghiệm giá trị ngoài mẫu"]
~~~

### 17.1. Đặt phạm vi `k` hợp lý trước khi fit

Trong ví dụ **480 người**, thử `k\in\{2,3,\ldots,8\}`, bên cạnh `k=1` chỉ để xem inertia nền (silhouette/CH/DB không định nghĩa ở `k=1`). Không quét mọi `k` đến 479 chỉ để tìm điểm số cực đại. `k` rất lớn thường tạo cụm nhỏ, khó vận hành và dễ overfit.

Khoảng `2–8` là **quyết định thiết kế của bài**, không phải ngưỡng bắt buộc cho mọi dataset. Với hàng triệu user và nhiều hành vi, có thể thử rộng hơn nhưng phải cân nhắc giải thích/vận hành và sampling.

### 17.2. Không dùng quy tắc xếp hạng máy móc

Silhouette, CH, DB có **thang đo khác nhau** và có thể ưu tiên các cấu trúc khác nhau. Không cộng trực tiếp:

\[
\mathrm{score}=silhouette+CH-DB
\]

vì CH có thể lớn hơn silhouette hàng trăm lần. Nếu tổ chức thật sự xây **multi-criteria decision function**, cần chuẩn hóa mỗi metric, công bố trọng số và lý do nghiệp vụ, đánh giá độ nhạy theo trọng số, và vẫn kiểm tra cụm bằng mắt/định lượng.

Một cách đơn giản hơn là **lọc tiêu chí tối thiểu rồi so ứng viên khả thi**: stability đủ, không quá nhiều cụm nhỏ, silhouette không xấu rõ, hồ sơ phân biệt được và có kế hoạch đánh giá hành động.

## 18. Một bảng quyết định `k`: các tiêu chí có thể bất đồng

Bảng sau là **bảng giả định độc lập để thực hành ra quyết định**, **không phải đầu ra của mã cho 480 người**. Giả sử phép tính dùng `n=480`, năm cột chuẩn hóa với tổng bình phương quanh trung bình `TSS=2.400` và cùng một tập người, đặc trưng, chuẩn hóa; cột CH được tính nhất quán từ TSS và WCSS theo công thức mục 11:

| `k` | Inertia | Silhouette ↑ | CH ↑ | DB ↓ | Median ARI ↑ | Cụm nhỏ nhất |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 1.440 | 0,46 | 318,67 | 0,98 | 0,95 | 44% |
| 3 | 1.030 | **0,49** | 317,23 | 0,90 | **0,92** | 22% |
| 4 | 785 | 0,45 | **326,43** | **0,84** | 0,86 | 10% |
| 5 | 705 | 0,41 | 285,51 | 0,95 | 0,71 | 4% |
| 6 | 648 | 0,38 | 256,31 | 1,04 | 0,59 | 3% |

Ở đây:

- **`k=3`:** silhouette tốt nhất và stability rất cao, ba nhóm dễ quản lý.
- **`k=4`:** inertia giảm thêm `1030-785=245`, CH tốt nhất và DB thấp nhất, nhưng stability thấp hơn đôi chút.
- **`k=5`:** giảm inertia thêm `785-705=80`, ít lợi ích cận biên, stability giảm và có cụm nhỏ **4%** dưới ngưỡng vận hành minh họa **5%**.

### 18.1. Hai lựa chọn có thể cùng hợp lý

**Chọn `k=3`** nếu nguồn lực sản phẩm chỉ hỗ trợ ba chương trình nghiên cứu, profile của cụm thứ tư không bổ sung hành động rõ, và doanh nghiệp ưu tiên **ổn định + ít nhóm**.

**Chọn `k=4`** nếu một cụm bổ sung có **hành vi khác thật sự**, đủ lớn, việc tách giúp xây giả thuyết sản phẩm khác và mức ARI **0,86** được đánh giá đủ ổn định cho mục tiêu hiện tại.

Không thể chốt một trong hai **chỉ từ bảng giả định này** mà chưa xem **cluster profile và điều kiện vận hành**. Ngay cả khi một mô hình có bốn cụm trong dữ liệu sinh, đó không tự buộc phải chọn `k=4`.

### 18.2. Một template ghi quyết định

> “Sau khi chuẩn hóa cùng năm đặc trưng, so `k=2–8` bằng inertia, silhouette, CH, DB, độ ổn định subsample và quy mô cụm, chúng tôi đưa `k=3` và `k=4` vào shortlist. `k=3` ít nhóm và ổn định hơn; `k=4` tách rõ thêm một hành vi có thể hành động, nhưng cần kiểm tra chi phí triển khai và chất lượng profile. Quyết định cuối sẽ dựa trên kết quả thực của dữ liệu được phép phân tích, không chỉ vào một chỉ số hình học.”

**Đừng biến bảng số này thành kết quả đã thực nghiệm.** Khi chạy dữ liệu mô phỏng ở phần mã tiếp theo, hãy đọc **giá trị được in ra**, không ép chúng phải trùng bảng minh họa độc lập này.

## 19. Python/NumPy/pandas: tạo 480 người tìm thuê giả định

Mã sau **tự chứa**, dùng một random seed để dữ liệu sinh có thể tái lập trong cùng môi trường. Nó tạo **480 dòng, một người một dòng** và bảo đảm các biến đếm không âm, `active_days_30d` nằm từ 1 đến 30, `recency_days` từ 0 đến 29, `valid_contacts_30d≤detail_views_30d`.

**Môi trường minh họa:** Python 3, `numpy`, `pandas`, `scikit-learn`, `matplotlib`. Nội dung bài trình bày mã cho người học tự chạy; không khẳng định các đoạn mã đã chạy trên dữ liệu khách hàng hoặc đã được QA bước chuyên môn.

~~~python
import numpy as np
import pandas as pd

RNG = np.random.default_rng(20261215)
N_PER_PATTERN = 120

FEATURES = [
    "active_days_30d",
    "searches_30d",
    "detail_views_30d",
    "valid_contacts_30d",
    "recency_days",
]
LOG_COLS = [
    "searches_30d",
    "detail_views_30d",
    "valid_contacts_30d",
]

# Mean/SD là tham số sinh dữ liệu trước khi chặn miền.
# Nhãn A-D KHÔNG phải nhãn cluster mà thuật toán được biết.
patterns = [
    ("A", [2, 3, 6, 0, 20], [1.2, 2.0, 4.0, 0.4, 3.0]),
    ("B", [7, 15, 34, 1, 9], [2.0, 5.0, 11.0, 1.0, 3.0]),
    ("C", [12, 25, 64, 8, 3], [3.0, 6.0, 16.0, 2.0, 2.0]),
    ("D", [14, 43, 130, 1, 3], [3.0, 9.0, 24.0, 1.0, 2.0]),
]

rows = []
for code, means, sds in patterns:
    sampled = RNG.normal(
        loc=np.array(means, dtype=float),
        scale=np.array(sds, dtype=float),
        size=(N_PER_PATTERN, len(FEATURES)),
    )
    sampled = np.rint(sampled).astype(int)
    for vec in sampled:
        values = vec.copy()
        values[0] = np.clip(values[0], 1, 30)
        values[1] = max(values[1], 0)
        values[2] = max(values[2], 0)
        values[3] = max(values[3], 0)
        values[3] = min(values[3], values[2])
        values[4] = np.clip(values[4], 0, 29)
        rows.append({
            "user_id": f"renter_{len(rows)+1:04d}",
            **dict(zip(FEATURES, values.tolist())),
            "pattern_for_simulation": code,
        })

df = pd.DataFrame(rows)
assert df.shape[0] == 480
assert df["user_id"].is_unique
assert (df.groupby("pattern_for_simulation").size() == 120).all()
assert df[FEATURES].notna().all().all()
assert (df[FEATURES] >= 0).all().all()
assert df["active_days_30d"].between(1, 30).all()
assert df["recency_days"].between(0, 29).all()
assert (
    df["valid_contacts_30d"] <= df["detail_views_30d"]
).all()

# Đây mới là X sử dụng trong thuật toán:
# KHÔNG đưa user_id hoặc pattern_for_simulation vào K-means.
X_raw = df[FEATURES].astype(float).copy()
assert X_raw.shape == (480, 5)
assert "pattern_for_simulation" not in X_raw.columns

print("N người:", len(df))
print("Thống kê mô tả theo đơn vị gốc:")
print(X_raw.describe().round(2))
print("Tương quan đặc trưng:")
print(X_raw.corr().round(2))
~~~

### 19.1. Vì sao lưu `pattern_for_simulation` nhưng không đưa vào `X`?

Đó là **nhãn biết trước do người viết bài dùng để sinh dữ liệu**, không tồn tại trong hành vi khách hàng thật. Nếu đưa nó vào đặc trưng, mô hình chỉ đang **tái tạo đáp án được cung cấp trước**, không phải khám phá cấu trúc. Nếu dùng nó để chọn `k`, bài toán không còn là **chọn cụm không giám sát thuần túy**.

Giữ cột này **ngoài `X`** để người học sau này có thể tự so mô hình với khuôn mô phỏng trong một **bài phụ về ground truth nhân tạo**, nhưng không dùng làm tiêu chí chính của quy trình chọn `k`.

### 19.2. Bộ dữ liệu giả định không chứa đường đi event-level

Các biến trong `df` là **aggregate 30 ngày**, không phải log sự kiện. Mã không khẳng định đã kiểm tra tất cả event-time joins, deduplication hoặc consistency từ nguồn raw. Trong dữ liệu thật, cần một **feature mart có hợp đồng đo lường** và các bài QA riêng trước khi cho mô hình học.

## 20. Python: biến đổi log và chuẩn hóa đúng một cấu hình

Chọn log-transform cho ba biến count bị lệch và giữ hai biến ngày ở dạng gốc:

~~~python
from sklearn.preprocessing import StandardScaler

def transform_features(frame):
    """Log1p một số count, giữ nguyên day variables."""
    out = frame[FEATURES].astype(float).copy()
    if (out[LOG_COLS] < 0).any().any():
        raise ValueError("Count features must be >=0.")
    out.loc[:, LOG_COLS] = np.log1p(out[LOG_COLS])
    return out

X_transformed = transform_features(df)
scaler = StandardScaler()
X_scaled = scaler.fit_transform(X_transformed)

assert X_scaled.shape == (480, 5)
assert np.isfinite(X_scaled).all()
assert np.allclose(X_scaled.mean(axis=0), 0, atol=1e-10)
assert np.allclose(X_scaled.std(axis=0), 1, atol=1e-10)

print("Biến sau log1p + StandardScaler:", FEATURES)
print("Mean:", X_scaled.mean(axis=0))
print("Std:", X_scaled.std(axis=0))
~~~

### 20.1. StandardScaler trong exploratory clustering và trong triển khai

Ở **bước khám phá nội bộ**, ta fit scaler trên cohort 480 người để so các giá trị `k` với **cùng không gian khoảng cách**. Khi đánh giá **độ ổn định bằng subsample**, ở phần sau sẽ **fit scaler mới trên từng tập huấn luyện**, tránh dùng phân phối của reference panel để chuẩn hóa tập train.

Khi **triển khai** mô hình đã chọn, cần lưu **log transform, thứ tự cột, scaler đã fit, centroid và model version**. Không fit một scaler mới theo từng batch mà vẫn gọi mọi label là một mô hình giống nhau.

### 20.2. Nếu một cột có phương sai gần bằng 0?

Nếu hầu hết người có `valid_contacts_30d=0`, một số rất ít người có nhiều contact, scaler theo độ lệch chuẩn có thể làm outliers vẫn ảnh hưởng lớn. Trước khi fit, kiểm tra **variance, percentiles, outlier share**, cân nhắc feature khác hoặc robust preprocessing. **Không thêm noise vô cớ** để “sửa” cột hằng số; cột không mang thông tin phân biệt nên có thể loại với giải thích.

## 21. Python: thử `k=2–8` và tính bốn tiêu chí nội bộ

Mã tiếp tục từ `X_scaled` ở mục 20. Dùng **cùng tập 480 người, cùng biến đổi/scale**, cố định `n_init=20` để giảm nhiễu do khởi tạo. Các metric:

- `inertia_`: **thấp hơn**;
- `silhouette_score`: **cao hơn**;
- `calinski_harabasz_score`: **cao hơn**;
- `davies_bouldin_score`: **thấp hơn**;
- tỷ lệ thành viên cụm nhỏ nhất `min_cluster_share`: **kiểm tra vận hành**;
- `negative_silhouette_share`: xem tỷ lệ điểm có vị trí không phù hợp với tâm đang gán.

~~~python
from sklearn.cluster import KMeans
from sklearn.metrics import (
    silhouette_score,
    silhouette_samples,
    calinski_harabasz_score,
    davies_bouldin_score,
)

K_VALUES = range(2, 9)
metric_rows = []
models = {}

for k in K_VALUES:
    model = KMeans(
        n_clusters=k,
        init="k-means++",
        n_init=20,          # Số nguyên, không phụ thuộc default.
        max_iter=500,
        random_state=42,
    )
    labels = model.fit_predict(X_scaled)
    actual_k = np.unique(labels).size
    if actual_k != k:
        raise ValueError(f"Degenerate partition for k={k}.")

    cluster_counts = np.bincount(labels, minlength=k)
    point_silhouette = silhouette_samples(
        X_scaled, labels, metric="euclidean"
    )
    metric_rows.append({
        "k": k,
        "inertia": float(model.inertia_),
        "silhouette": float(silhouette_score(
            X_scaled, labels, metric="euclidean"
        )),
        "calinski_harabasz": float(
            calinski_harabasz_score(X_scaled, labels)
        ),
        "davies_bouldin": float(
            davies_bouldin_score(X_scaled, labels)
        ),
        "min_cluster_n": int(cluster_counts.min()),
        "min_cluster_share": (
            float(cluster_counts.min()/len(labels))
        ),
        "max_cluster_share": (
            float(cluster_counts.max()/len(labels))
        ),
        "negative_silhouette_share": float(
            (point_silhouette < 0).mean()
        ),
    })
    models[k] = model

metrics = (
    pd.DataFrame(metric_rows)
    .sort_values("k")
    .reset_index(drop=True)
)
assert metrics["k"].tolist() == list(K_VALUES)
assert len(models) == len(K_VALUES)
assert np.isfinite(metrics[[
    "inertia", "silhouette",
    "calinski_harabasz", "davies_bouldin",
]].to_numpy()).all()
assert metrics["min_cluster_n"].ge(1).all()

print("SCORECARD TRÊN DỮ LIỆU ĐÃ CHUẨN HÓA")
print(metrics.round(4).to_string(index=False))
~~~

### 21.1. Cách đọc output mà không tự chọn theo một cực trị

Đừng viết ngay:

~~~python
# Ví dụ điều KHÔNG nên dùng làm quyết định duy nhất:
only_silhouette_winner = int(
    metrics.loc[metrics["silhouette"].idxmax(), "k"]
)
print("Highest silhouette candidate:", only_silhouette_winner)
# Đây mới là một ỨNG VIÊN, không phải quyết định cuối.
~~~

Hãy so **vùng elbow**, các `k` gần điểm tốt nhất theo silhouette/CH/DB, **độ ổn định** và hồ sơ cụm. Nếu chỉ có một tiêu chí ủng hộ `k=7` nhưng cụm nhỏ nhất chỉ 1% và labels đổi mạnh khi đổi 10% dữ liệu, quyết định dùng `k=7` cần lý do đặc biệt.

### 21.2. Khi chạy trên dữ liệu lớn

Silhouette thường cần khoảng cách giữa rất nhiều cặp điểm, tốn bộ nhớ/thời gian với hàng triệu user. Có thể dùng `silhouette_score(..., sample_size=..., random_state=...)` trên **mẫu đại diện** với nhãn có đủ cụm, hoặc tính theo lô/biến thể xấp xỉ phù hợp. Không giả vờ điểm từ một mẫu nhỏ là điểm chính xác của toàn bộ dân số; ghi sample size và kiểm tra độ nhạy sampling.

## 22. Python: trực quan hóa elbow và các metric

Đồ thị chỉ hỗ trợ nhận diện **trade-off**, không tự quyết định `k`.

~~~python
import matplotlib.pyplot as plt

def metric_chart(frame, col, y_label, direction):
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(frame["k"], frame[col], marker="o", linewidth=2)
    ax.set_xticks(frame["k"].tolist())
    ax.set_xlabel("Số cụm k")
    ax.set_ylabel(y_label)
    ax.set_title(
        f"{y_label} theo k — {direction}"
    )
    ax.grid(alpha=0.2, axis="y")
    fig.tight_layout()
    plt.show()

metric_chart(metrics, "inertia", "WCSS / inertia",
             "thấp hơn; quan sát elbow")
metric_chart(metrics, "silhouette", "Silhouette trung bình",
             "cao hơn")
metric_chart(metrics, "calinski_harabasz", "Calinski–Harabasz",
             "cao hơn")
metric_chart(metrics, "davies_bouldin", "Davies–Bouldin",
             "thấp hơn")
~~~

### 22.1. Vì sao không ép bốn metric lên một trục tung?

WCSS, silhouette, CH và DB có **miền giá trị/chiều tối ưu khác nhau**. Vẽ cùng trục sẽ làm metric nhỏ bị dẹt hoặc phải dùng nhiều trục gây hiểu nhầm. Nên dùng **nhiều panel/biểu đồ riêng với nhãn** và bảng số. Nếu muốn chuẩn hóa điểm để hiển thị chung, ghi rõ phương pháp chuẩn hóa và đừng coi nó là một mục tiêu thống kê đã được định nghĩa sẵn.

## 23. Python: đo ổn định bằng ARI trên reference panel cố định

**Câu hỏi:** nếu lấy các tập người khác nhau trong cùng thị trường, cụm có gán tương đối nhất quán cho **cùng 96 người tham chiếu** không?

Đoạn mã sau:

1. Chọn 96 người làm **reference panel**, không dùng để fit mô hình từng lần.
2. Từ 384 người còn lại, lấy ngẫu nhiên **80%** để fit lại `StandardScaler` và `KMeans`.
3. Dự đoán nhãn cho **đúng 96 người** trong từng lần.
4. Tính `ARI` cho mọi cặp lần fit của **cùng k**.

~~~python
from itertools import combinations
from sklearn.metrics import adjusted_rand_score

stability_rng = np.random.default_rng(20261216)
all_indices = np.arange(len(df))
ref_indices = stability_rng.choice(
    all_indices, size=96, replace=False
)
train_pool = np.setdiff1d(all_indices, ref_indices)
assert len(ref_indices) == 96
assert len(train_pool) == 384

stability_rows = []
N_REPEATS = 12
SUBSAMPLE_N = int(0.80*len(train_pool))  # 307 người.

for k in K_VALUES:
    panel_partitions = []
    for rep in range(N_REPEATS):
        rng_rep = np.random.default_rng(10000 + rep)
        fit_indices = rng_rep.choice(
            train_pool, size=SUBSAMPLE_N, replace=False
        )
        # Quan trọng: fit scaler TRÊN SUBSAMPLE,
        # không fit trước trên 96 người panel.
        scaler_rep = StandardScaler().fit(
            X_transformed.iloc[fit_indices]
        )
        X_fit = scaler_rep.transform(
            X_transformed.iloc[fit_indices]
        )
        X_panel = scaler_rep.transform(
            X_transformed.iloc[ref_indices]
        )
        model_rep = KMeans(
            n_clusters=k,
            init="k-means++",
            n_init=20,
            random_state=20000 + rep,
        ).fit(X_fit)
        panel_partitions.append(
            model_rep.predict(X_panel)
        )

    pair_ari = np.array([
        adjusted_rand_score(
            panel_partitions[a], panel_partitions[b]
        )
        for a, b in combinations(
            range(N_REPEATS), 2
        )
    ])
    assert len(pair_ari) == 66  # 12 choose 2.
    assert np.isfinite(pair_ari).all()
    stability_rows.append({
        "k": k,
        "stability_median_ARI": float(np.median(pair_ari)),
        "stability_p10_ARI": float(np.percentile(pair_ari, 10)),
        "stability_min_ARI": float(pair_ari.min()),
    })

stability = pd.DataFrame(stability_rows)
scorecard = metrics.merge(
    stability, on="k", validate="one_to_one"
)
scorecard["min_share_at_least_5pct"] = (
    scorecard["min_cluster_share"] >= 0.05
)

print("MULTI-CRITERIA SCORECARD")
print(scorecard.round(4).to_string(index=False))
~~~

### 23.1. Đọc kết quả ARI đúng nghĩa

Nếu `k=4` có median ARI cao, điều đó nói rằng **gán nhãn cho 96 người tham chiếu tương đối nhất quán trước thay đổi tập fit** trong thiết kế này. Nó **không** chứng minh:

- Bốn cụm là “bốn loại người tự nhiên” có thật;
- Số cụm tối ưu theo giá trị kinh doanh;
- Kết quả giữ nguyên khi đổi thị trường/phiên bản sản phẩm;
- Mọi người mới đều được phân nhóm chắc chắn;
- Chiến dịch nhắm cụm làm tăng conversion.

ARI cũng phụ thuộc số cụm, cấu trúc và sample panel. Nếu cả 12 lần fit cho ra một cụm lớn và nhiều cụm nhỏ khác nhau, ARI có thể biểu hiện đặc thù cần xem **profile, kích thước và bảng chuyển cụm**, không chỉ median.

### 23.2. Vì sao phải fit lại scaler trong mỗi subsample?

Nếu standardize trước bằng toàn bộ 480 người rồi mới chia train/panel, các thống kê `\mu,\sigma` đã “nhìn thấy” 96 người tham chiếu. Với mục đích ước lượng stability của **toàn pipeline khi đổi tập người**, cần fit cả preprocessing trên từng mẫu fit. Đây không phải rò rỉ target (vì không có target), nhưng vẫn là **sai mô phỏng quy trình triển khai** nếu panel lẽ ra độc lập khỏi toàn bộ fit.

### 23.3. Khi nào báo cáo ARI theo thời gian?

Muốn xem các cụm có ổn định qua các tháng, chọn:

- **Model-fixed assignment:** giữ scaler/centroid của phiên bản gốc, gán dữ liệu tháng sau bằng `predict`; kiểm tra phân bố cụm và drift, với các đối tượng đồng nhất khi so.
- **Refit comparison:** fit một mô hình mới cho tháng sau, ánh xạ profile/centroids và so assignments trên **cùng một panel user hợp lệ** nếu có. Cần kiểm tra ai rời/ai vào cohort.

Không lấy ARI của hai vector labels có hai danh sách người khác nhau rồi gọi đó là “temporal stability”. Việc người thật thay đổi nhu cầu theo thời gian cũng có thể khiến cluster chuyển **hợp lý**; stability quá cao không phải mục tiêu kinh doanh tuyệt đối.

## 24. Python: profiling để chọn giữa các `k` gần nhau

Giả sử `k=3` và `k=4` là **hai ứng viên cần xem sâu**. Điều này **không phải kết luận** rằng hai giá trị này chắc chắn tốt nhất trên dataset đã sinh; hãy đọc `scorecard` rồi điều chỉnh shortlist nếu cần.

~~~python
def build_profile(raw_frame, model, k):
    labeled = raw_frame[
        ["user_id"] + FEATURES
    ].copy()
    labeled["cluster_id"] = model.labels_

    sizes = labeled.groupby("cluster_id").size().rename("n")
    means = labeled.groupby("cluster_id")[FEATURES].mean()
    medians = labeled.groupby("cluster_id")[FEATURES].median()
    out = pd.DataFrame({
        "n": sizes,
        "share": sizes/len(labeled),
    })

    for feat in FEATURES:
        out[f"{feat}_mean"] = means[feat]
        out[f"{feat}_median"] = medians[feat]
    return out.sort_index()

for k in [3, 4]:
    print(f"\nPROFILE FOR k={k}")
    print(build_profile(df, models[k], k).round(2))

# Ví dụ: cụm k=4 ở từng hàng (id, size, means) mang số label kỹ thuật.
candidate_k = 4
selected_model = models[candidate_k]
df_profiled = df.copy()
df_profiled["cluster_id"] = selected_model.labels_
assert df_profiled["cluster_id"].nunique() == candidate_k
assert df_profiled.groupby("cluster_id").size().sum() == 480
~~~

### 24.1. Vì sao profile trong đơn vị gốc?

Một centroid có tọa độ `z_searches=+1{,}2` chỉ cho biết nhóm có số tìm kiếm **cao hơn trung bình khoảng 1,2 SD trong không gian đã biến đổi**, không trực tiếp trả lời “bao nhiêu lượt?”. Muốn đặt tên cụm, hãy xem **mean, median, percentiles theo `searches_30d`, `valid_contacts_30d`... trong đơn vị thật**.

Đặc biệt, đảo `log1p` trên tọa độ centroid đã chuẩn hóa **không cho đúng trung bình số đếm gốc** nói chung. Vì:

\[
\exp\!\left(\frac{1}{n}\sum_i \log(1+x_i)\right)-1
\ne \frac{1}{n}\sum_i x_i
\]

trong đa số trường hợp. Do đó dùng `groupby(cluster)[raw_feature].mean()/median()` để mô tả hành vi thay vì gọi một “centroid đã inverse-transform” là **số trung bình thực**.

### 24.2. Không đặt tên cụm tự động từ label

Không viết:

> “Cluster 0 là khách ít nghiêm túc; cluster 1 là khách cao cấp.”

Viết:

> “Sau khi đối soát median/mean và phân phối, một cụm có **lượt xem tin cao** nhưng **số liên hệ thấp trong 30 ngày**. Nhóm này là đối tượng tốt để **nghiên cứu rào cản giữa xem tin và liên hệ**; chưa thể khẳng định họ ít nhu cầu hay cần can thiệp cụ thể.”

Nếu `k=3` và `k=4` cho gần như cùng một câu chuyện, `k=3` có thể dễ triển khai hơn. Nếu `k=4` tách ra một hành vi có **giả thuyết mới khả kiểm**, đủ lớn và ổn định, `k=4` có thể đáng dùng dù silhouette kém hơn một ít.

## 25. Python: kiểm tra một số điểm có silhouette âm và cụm nhỏ

Một điểm scorecard tổng hợp có thể che các phân vùng yếu. Đoạn sau xem **tỷ lệ silhouette âm trong từng cụm**, median silhouette và kích thước:

~~~python
chosen_k_for_diagnostics = 4  # Ví dụ chẩn đoán, chưa chốt cuối.
fitted = models[chosen_k_for_diagnostics]
labels = fitted.labels_
sil_each = silhouette_samples(
    X_scaled, labels, metric="euclidean"
)

diagnostics = pd.DataFrame({
    "user_id": df["user_id"].to_numpy(),
    "cluster": labels,
    "silhouette": sil_each,
})
cluster_diagnostic = (
    diagnostics.groupby("cluster")
    .agg(
        n=("user_id", "count"),
        silhouette_mean=("silhouette", "mean"),
        silhouette_median=("silhouette", "median"),
        share_negative=(
            "silhouette", lambda s: (s < 0).mean()
        ),
    )
)
cluster_diagnostic["share"] = (
    cluster_diagnostic["n"] / len(df)
)
assert int(cluster_diagnostic["n"].sum()) == len(df)
assert cluster_diagnostic["share"].between(0, 1).all()
print(cluster_diagnostic.round(4))

# Kết hợp với scorecard và hồ sơ để quyết định.
# Không tự loại user có silhouette âm: đó là phần dữ liệu thật.
~~~

### 25.1. Cụm nhỏ nhất có đủ người làm nghiên cứu không?

Ngay cả khi một cụm có trên **24 người** (5% của 480), việc chạy A/B riêng trong cụm với outcome hiếm có thể **không đủ power**. K-means không tự tính sample size cho phép thử. Nếu doanh nghiệp dự định dùng segmentation để phân bổ thử nghiệm, cần ước lượng **quy mô eligible trong tương lai, baseline rate, MDE, thời gian thử nghiệm và sai số do nhiều phép kiểm định**.

## 26. R: dựng dữ liệu tương tự và chạy K-means

Đoạn **base R tự chứa** dưới đây mô phỏng cùng **cấu trúc bốn khuôn, 120 người/khuôn và năm đặc trưng** như Python. Vì bộ sinh số ngẫu nhiên của R khác NumPy, **không đòi các con số metric của R bằng hệt Python** dù seed nhìn tương tự; đây là hai bộ mẫu mô phỏng riêng theo cùng thiết kế, không được cộng lại thành một cohort.

~~~r
set.seed(20261215)

features <- c(
  "active_days_30d",
  "searches_30d",
  "detail_views_30d",
  "valid_contacts_30d",
  "recency_days"
)
log_cols <- c(
  "searches_30d",
  "detail_views_30d",
  "valid_contacts_30d"
)

centers <- rbind(
  c(2, 3, 6, 0, 20),
  c(7, 15, 34, 1, 9),
  c(12, 25, 64, 8, 3),
  c(14, 43, 130, 1, 3)
)
sds <- rbind(
  c(1.2, 2, 4, 0.4, 3),
  c(2, 5, 11, 1, 3),
  c(3, 6, 16, 2, 2),
  c(3, 9, 24, 1, 2)
)

make_pattern <- function(pattern_index) {
  n <- 120L
  # Theo thứ tự cột, mỗi cột có n draws riêng.
  generated <- matrix(
    rnorm(
      n*length(features),
      mean = rep(centers[pattern_index, ], each = n),
      sd = rep(sds[pattern_index, ], each = n)
    ),
    ncol = length(features)
  )
  colnames(generated) <- features
  d <- as.data.frame(round(generated))
  d$active_days_30d <- pmax(1, pmin(30, d$active_days_30d))
  d$searches_30d <- pmax(0, d$searches_30d)
  d$detail_views_30d <- pmax(0, d$detail_views_30d)
  d$valid_contacts_30d <- pmax(
    0, pmin(d$valid_contacts_30d, d$detail_views_30d)
  )
  d$recency_days <- pmax(0, pmin(29, d$recency_days))
  d$pattern_for_simulation <- LETTERS[pattern_index]
  d
}

df <- do.call(rbind, lapply(1:4, make_pattern))
rownames(df) <- NULL
df$user_id <- sprintf("renter_%04d", seq_len(nrow(df)))

stopifnot(
  nrow(df) == 480L,
  !anyDuplicated(df$user_id),
  all(df$active_days_30d >= 1),
  all(df$active_days_30d <= 30),
  all(df$recency_days >= 0),
  all(df$recency_days <= 29),
  all(df$valid_contacts_30d <= df$detail_views_30d)
)

# KHÔNG đưa user_id hay pattern_for_simulation vào X.
X <- df[, features]
X[, log_cols] <- log1p(X[, log_cols])
Z <- scale(X, center = TRUE, scale = TRUE)
stopifnot(
  nrow(Z) == 480L,
  ncol(Z) == 5L,
  all(is.finite(Z))
)

# R stats::kmeans; nstart nhiều để giảm kẹt local optimum.
fit4 <- kmeans(Z, centers = 4, nstart = 20, iter.max = 500)
stopifnot(
  length(fit4$cluster) == 480,
  length(unique(fit4$cluster)) == 4L,
  sum(fit4$size) == 480,
  fit4$tot.withinss >= 0
)
print(fit4$size)
print(fit4$tot.withinss)

# Profile trên số đếm và ngày GỐC, không dùng tọa độ z.
profile <- aggregate(
  df[, features],
  by = list(cluster_id = fit4$cluster),
  FUN = median
)
print(profile)
~~~

### 26.1. R dùng sample SD, Python StandardScaler dùng population SD

`scale(X)` trong R thường chuẩn hóa theo **sample standard deviation** với mẫu số `n-1`, còn `StandardScaler` của scikit-learn dùng độ lệch chuẩn dân số với mẫu số `n`. Vì thế tọa độ có thể khác một hệ số rất nhỏ. Với cùng tập dữ liệu và cùng thang đồng nhất cho tất cả cột, sự khác biệt này thường không làm thay đổi cấu trúc lớn, nhưng không hứa **centroid/score hoàn toàn giống nhau** khi các chi tiết cài đặt, random seeds và thuật toán tối ưu cũng khác.

### 26.2. Điểm số nội bộ của R không cần thêm thư viện

Để người học hiểu công thức, dưới đây tính **silhouette, CH và DB bằng base R**. Phần silhouette tạo ma trận khoảng cách `n×n` nên chỉ phù hợp minh họa vài trăm điểm, **không dùng nguyên xi cho hàng triệu người**.

~~~r
silhouette_mean <- function(Z, cl) {
  D <- as.matrix(dist(Z))
  labels <- sort(unique(cl))
  n <- nrow(Z)
  k <- length(labels)
  if (k < 2 || k >= n) return(NA_real_)

  s <- numeric(n)
  for (i in seq_len(n)) {
    same <- which(cl == cl[i])
    other_same <- same[same != i]
    if (length(other_same) == 0) {
      s[i] <- 0  # Silhouette singleton.
      next
    }
    a <- mean(D[i, other_same])
    b <- min(vapply(
      labels[labels != cl[i]],
      function(g) mean(D[i, which(cl == g)]),
      numeric(1)
    ))
    if (max(a, b) == 0) {
      s[i] <- 0
    } else {
      s[i] <- (b-a)/max(a, b)
    }
  }
  mean(s)
}

ch_score <- function(km, n) {
  k <- length(km$size)
  (km$betweenss/(k-1)) / (km$tot.withinss/(n-k))
}

db_score <- function(Z, cl, centers) {
  k <- nrow(centers)
  spread <- vapply(seq_len(k), function(j) {
    points <- Z[cl == j, , drop = FALSE]
    deviations <- sweep(points, 2, centers[j, ], FUN = "-")
    mean(sqrt(rowSums(deviations^2)))
  }, numeric(1))
  between <- as.matrix(dist(centers))
  similarity <- outer(spread, spread, FUN = "+")/between
  diag(similarity) <- -Inf
  mean(apply(similarity, 1, max))
}

results <- do.call(rbind, lapply(2:8, function(k) {
  set.seed(4000+k)
  km <- kmeans(Z, centers = k, nstart = 20, iter.max = 500)
  data.frame(
    k = k,
    inertia = km$tot.withinss,
    silhouette = silhouette_mean(Z, km$cluster),
    CH = ch_score(km, nrow(Z)),
    DB = db_score(Z, km$cluster, km$centers),
    min_cluster_n = min(km$size),
    min_cluster_share = min(km$size)/nrow(Z)
  )
}))
stopifnot(
  nrow(results) == 7L,
  all(is.finite(as.matrix(results))),
  all(results$min_cluster_n >= 1)
)
print(round(results, 4))
~~~

**Lưu ý kỹ thuật:** nếu dữ liệu có nhiều vector trùng hoặc tâm trùng, phép chia `S_i+S_j` cho khoảng cách tâm bằng 0 trong DB cần một **quy tắc xử lý suy biến rõ**, không chỉ bỏ qua `Inf` tùy tiện. Bộ dữ liệu mô phỏng với nhiễu liên tục/log có mục tiêu minh họa; production cần kiểm tra `n_distinct`, lỗi kích thước và warning của thuật toán.

### 26.3. Nếu muốn đánh giá stability trong R

Có thể dùng `mclust::adjustedRandIndex` **nếu gói được phép cài đặt**, nhưng bản chất phép đánh giá vẫn là: fit nhiều lần trên các subsample, **predict tới cùng reference panel**, rồi so labels trên những người giống hệt nhau. Không cần cài thêm gói nếu mục tiêu là hiểu cách tính chỉ số, vì ARI có thể tính từ bảng contingency. Với hai vectors `a,b` trên cùng panel:

\[
ARI=\frac{
\sum_{ij}\binom{n_{ij}}{2}
-\frac{\left(\sum_i\binom{a_i}{2}\right)
\left(\sum_j\binom{b_j}{2}\right)}{\binom{n}{2}}
}{
\frac{1}{2}\left(\sum_i\binom{a_i}{2}
+\sum_j\binom{b_j}{2}\right)
-\frac{\left(\sum_i\binom{a_i}{2}\right)
\left(\sum_j\binom{b_j}{2}\right)}{\binom{n}{2}}
}.
\]

Trong đó `n_{ij}` là số điểm cùng thuộc cụm i ở phân hoạch A và cụm j ở phân hoạch B; `a_i,b_j` là tổng hàng/cột. Phép tính chỉ hợp lệ khi hai vector có **cùng `n` quan sát được căn cùng đơn vị và thứ tự**, không phải các mẫu khác nhau.

## 27. SQL: xây feature mart trước khi chạy K-means

Một **feature mart user-level** cần giữ đúng grain, snapshot, lookback, quyền xử lý và semantics của event. Ví dụ **PostgreSQL với schema giả định**:

- `renter_snapshot_cohort(user_id, as_of, eligible, allowed_for_analysis)`: đã chọn đúng **một user** tại snapshot và có quyền dùng cho phân tích.
- `qualified_product_events(user_id, event_id, event_name, event_time, qualified)`: event hoặc server confirmation hợp lệ, `event_id` ổn định qua retry.

Mã SQL dưới đây **không phải một truy vấn sản xuất đã được xác nhận**; cần điều chỉnh schema, timezone, trạng thái completeness và phân quyền trước khi sử dụng.

~~~sql
-- PostgreSQL: snapshot = 2026-12-01 00:00 UTC,
-- lookback = [2026-11-01, 2026-12-01).
WITH params AS (
  SELECT
    TIMESTAMPTZ '2026-12-01 00:00:00+00' AS as_of,
    TIMESTAMPTZ '2026-11-01 00:00:00+00' AS start_at
),
cohort AS (
  SELECT c.user_id
  FROM renter_snapshot_cohort AS c
  CROSS JOIN params AS p
  WHERE c.as_of = p.as_of
    AND c.eligible = TRUE
    AND c.allowed_for_analysis = TRUE
  -- Điều kiện tiên quyết: một dòng/user tại snapshot.
),
feature_base AS (
  SELECT
    c.user_id,
    COUNT(DISTINCT
      (e.event_time AT TIME ZONE 'UTC')::date
    ) FILTER (
      WHERE e.event_id IS NOT NULL
    ) AS active_days_30d,
    COUNT(DISTINCT e.event_id) FILTER (
      WHERE e.event_name = 'qualified_search_completed'
    ) AS searches_30d,
    COUNT(DISTINCT e.event_id) FILTER (
      WHERE e.event_name = 'listing_detail_viewed'
    ) AS detail_views_30d,
    COUNT(DISTINCT e.event_id) FILTER (
      WHERE e.event_name = 'valid_contact_confirmed'
    ) AS valid_contacts_30d,
    MAX(e.event_time) AS latest_qualified_event_at
  FROM cohort AS c
  CROSS JOIN params AS p
  LEFT JOIN qualified_product_events AS e
    ON e.user_id = c.user_id
   AND e.qualified = TRUE
   AND e.event_time >= p.start_at
   AND e.event_time < p.as_of
  GROUP BY c.user_id
),
active_renters AS (
  SELECT
    f.user_id,
    f.active_days_30d,
    f.searches_30d,
    f.detail_views_30d,
    f.valid_contacts_30d,
    FLOOR(
      EXTRACT(
        EPOCH FROM (p.as_of-f.latest_qualified_event_at)
      ) / 86400.0
    )::integer AS recency_days
  FROM feature_base AS f
  CROSS JOIN params AS p
  WHERE f.active_days_30d >= 1
)
SELECT *
FROM active_renters
ORDER BY user_id;
~~~

### 27.1. Điều gì phải QA trước khi dùng SQL này?

1. **`cohort` có duy nhất `user_id`:** nhiều snapshot rows có thể làm nhân JOIN, dù `COUNT(DISTINCT event_id)` che một phần lỗi.
2. **`event_id` thực sự duy nhất theo hành vi:** nếu nhiều valid contacts dùng cùng ID, phép distinct sẽ đếm thiếu.
3. **`qualified=TRUE` và event taxonomy:** nếu hoạt động hợp lệ khác chỉ search/view/contact, cần xác định chúng có vào `active_days_30d` hay không.
4. **Server confirmation là outcome hợp lệ:** có chính sách spam/cancel/rollback và nguồn events đúng.
5. **Event timestamp là thời điểm hành vi**, không dùng ingestion time để lôi dữ liệu tương lai vào lookback.
6. **Không coi thiếu telemetry là 0:** nếu một người không được phép/không đủ khả năng đo event thì không nên gắn các biến bằng 0 như sự thật. Cần quality flag và xử lý theo phân quyền.
7. **Mẫu số active vs all registered:** `WHERE active_days>=1` tạo **cohort đang hoạt động**, không đại diện người đã rời sản phẩm.
8. **Thời gian gần mốc 30 ngày:** `recency_days` có thể bằng 30 nếu event đúng mốc đầu `2026-11-01 00:00`; ví dụ Python chặn ở **0–29** để tạo dữ liệu đồ chơi, không ép production SQL về miền đó bằng cách xóa/đổi giờ.
9. **Tính nhất quán giữa view và contact:** nguồn server có thể xác nhận contact dù click view client không ghi được; `contacts≤views` là **ràng buộc của dữ liệu mô phỏng**, không mặc định chân lý cho dữ liệu thực có các đường khác/thiếu event.

### 27.2. Vì sao không tạo nhóm từ một bảng event raw?

Vì một người có 100 lượt xem tin sẽ tạo nhiều dòng hơn người có 2 lượt xem, khiến clustering trên event rows thiên về khối lượng sự kiện. Với K-means trên **user behavior**, phải tổng hợp **một vector/người**. Nếu muốn phân khúc **hành trình** hay **tin đăng**, hãy thay unit, tạo feature mart tương ứng và đổi toàn bộ cách diễn giải.

## 28. Đánh giá phân khúc bên ngoài mục tiêu tối ưu của K-means

Các metric nội bộ cho biết phân vùng **gọn/tách tương đối** trong không gian đã chọn; không trả lời chắc rằng phân khúc giúp ra quyết định.

Một bước đánh giá ngoài cửa sổ có thể là:

1. Chốt mô hình trên lookback kết thúc **2026-12-01**.
2. Với một cohort test/holdout được định nghĩa trước, **gán cụm từ features trước mốc** bằng scaler và centroids đã khóa.
3. Thu kết quả `valid_contact_confirmed` trong **7 ngày sau snapshot** `[2026-12-01,2026-12-08)`, với follow-up và event completeness đầy đủ.
4. Tính **tỷ lệ conversion tương lai** và chất lượng/guardrails theo cụm, có `n` và uncertainty.
5. Kiểm tra mức khác nhau sau khi xét **traffic mix, seasonality, platform và baseline behavior**.
6. Nếu muốn khẳng định **can thiệp theo cụm giúp tăng conversion**, chạy thử nghiệm phân bổ đúng đơn vị, không suy nhân quả từ các tỷ lệ tương lai.

### 28.1. Gợi ý Python cho bước gán cụm và hậu kiểm

Đoạn dưới đây chỉ mô tả **giao diện xử lý khi đã có một bảng future outcome hợp lệ**; không tạo nhãn tương lai giả để làm đẹp kết quả:

~~~python
# Ví dụ schema dự kiến của future_outcomes (không tồn tại sẵn
# trong bài): user_id, had_valid_contact_next_7d, outcome_complete
#
# Khi có dữ liệu thật ĐƯỢC PHÉP dùng và đủ follow-up:
#
# future_outcomes = pd.DataFrame(...)
# assert future_outcomes["user_id"].is_unique
# reported = df_profiled.merge(
#     future_outcomes, on="user_id", how="left",
#     validate="one_to_one",
# )
# reported["y_known"] = reported["outcome_complete"].eq(True)
# diagnostic = reported.groupby("cluster_id").agg(
#     n=("user_id", "size"),
#     n_known_outcomes=("y_known", "sum"),
# )
# Không biến unknown thành conversion=0; nếu tracking khác nhau
# giữa cụm, so tỷ lệ trên người đủ dữ liệu có thể bị thiên lệch.
~~~

Một bảng conversion tương lai khác nhau **không tự chứng minh** cụm là một cơ chế nhân quả, càng không chứng minh nên ưu tiên/loại một nhóm người khỏi dịch vụ.

### 28.2. Khi baseline feature chứa contact, đánh giá tương lai có còn hợp lệ?

`valid_contacts_30d` là **lịch sử trước snapshot** nên có thể dùng để mô tả phân khúc dựa trên hành vi nền. Nhưng nếu mô hình tạo “cụm liên hệ nhiều” bằng feature đó và sau đó phát hiện cụm liên hệ nhiều vẫn liên hệ nhiều trong tương lai, đây phần nào là **sự tiếp diễn/hệ quả dự kiến của feature đã dùng**, không phải một phát hiện hoàn toàn mới. Cần xem **giá trị thêm so với các quy tắc nền đơn giản** như tần suất contact gần đây, và xem nguồn cung/opportunity tác động thế nào.

### 28.3. Kiểm tra drift khi triển khai

Một tháng sau, thống kê:

- Quy mô và tỷ trọng từng cụm.
- Khoảng cách người mới đến centroid, số điểm rất xa mọi tâm.
- Phân phối các features so với training.
- Thay đổi version event/SDK, cửa sổ và coverage.
- Tỷ lệ chuyển cụm ở **cùng người** nếu có quyền và cùng unit.
- Độ khác biệt các profile, hiệu quả nghiên cứu và guardrails.

Nếu cụm đổi lớn sau một bản phát hành tracking, trước hết điều tra **measurement drift**, không vội tuyên bố hành vi người dùng đã thay đổi.

## 29. Công bằng, quyền riêng tư và trách nhiệm khi phân khúc

Phân khúc người dùng là công cụ mô tả/phân tích, không phải căn cứ tự động để phân biệt đối xử về quyền tiếp cận nhà ở hoặc dịch vụ.

- **Data minimization:** chỉ dùng các biến hành vi có mục tiêu, thời hạn và cơ sở xử lý hợp lệ.
- **Không suy thuộc tính nhạy cảm** từ cụm hoặc dùng cụm để thay thế nhãn nhạy cảm nhằm hạn chế quyền tiếp cận.
- **Privacy:** không công bố các cụm quá nhỏ có thể tái nhận diện, không xuất danh sách ID vào báo cáo công khai.
- **Fairness audit có thẩm quyền:** khi đánh giá tác động của chính sách phân cụm tới người dùng, dùng dữ liệu được phép xử lý và kiểm tra các sai lệch đáng kể.
- **Giải thích:** không đặt tên cụm mang định kiến như “ít nghiêm túc” từ số event.
- **Outcome quality:** nếu một chiến dịch chỉ tăng click mà làm giảm chất lượng contact, cần điều chỉnh mục tiêu; không tối ưu proxy máy móc.
- **Human review:** mọi quyết định nhạy cảm về sản phẩm/hạn chế quyền truy cập cần quy trình kiểm tra chính sách, không lấy một cluster ID làm căn cứ đủ.

Một cụm rõ ràng về số học nhưng thiếu căn cứ sử dụng an toàn **không phải một phân khúc thành công**.

## 30. Cách báo cáo `k` đã chọn với điều kiện và caveat

Một mẫu báo cáo cho quản lý:

> “Chúng tôi phân tích các hành vi của **480 người tìm thuê hoạt động trong 30 ngày trước 01/12/2026**, theo năm đặc trưng: ngày hoạt động, tìm kiếm, xem tin, liên hệ hợp lệ và độ gần của lần dùng cuối. Các biến đếm được `log1p` và toàn bộ đặc trưng được chuẩn hóa trước K-means. Chúng tôi so `k=2–8` bằng inertia/elbow, silhouette, Calinski–Harabasz, Davies–Bouldin, độ ổn định subsample (ARI), kích thước và hồ sơ cụm. Giá trị `k` cuối cùng phải dựa trên **số thực chạy được**, giải thích hành vi và khả năng vận hành; không suy số cụm chỉ từ bốn khuôn đã dùng tạo dữ liệu giả.”

Sau khi có kết quả thật, bổ sung:

| Thành phần | Nội dung cần báo |
| --- | --- |
| `k` được chốt | Giá trị, các ứng viên gần nhất và lý do |
| Preprocessing | Feature list, log/scale/weights, missing/outlier policy |
| Internal scores | Inertia, silhouette, CH, DB, mức chênh giữa ứng viên |
| Stability | Phương pháp lấy mẫu, reference panel, median/p10 ARI |
| Quy mô | `n`, tỷ trọng từng cụm, ngưỡng nhóm nhỏ |
| Hồ sơ | Mean/median ở đơn vị thật, điều khác biệt, vùng chồng lấn |
| Hạn chế | Không có nhãn thật, hình học Euclid, temporal drift, quyền riêng tư |
| Business validation | Giả thuyết nghiên cứu, outcome tương lai, thử nghiệm nếu cần nhân quả |
| Reproducibility | `snapshot`, code version, model version, random seed, metric owner |

### 30.1. Không nhất thiết phải có một “chiến thắng tuyệt đối”

Nếu `k=3` và `k=4` đều hợp lệ, có thể báo:

> “`k=3` là lựa chọn đơn giản hơn cho mục đích mô tả ban đầu; `k=4` là phương án chi tiết để kiểm tra thêm một hành vi riêng. Việc dùng `k=4` cho vận hành tùy thuộc phân khúc bổ sung có đủ ổn định, đủ người và tạo ra giả thuyết có thể kiểm chứng hay không.”

Đây là **quy tắc lựa chọn có điều kiện**, không phải lời khẳng định số cụm “thật” tồn tại trong tự nhiên.

## 31. Các lỗi thường gặp khi chọn số cụm

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Chọn `k` chỉ vì “có 4 khuôn sinh dữ liệu” | Dùng nhãn giả định làm ground truth cho phân cụm không giám sát | Chọn theo đặc trưng, metric và mục tiêu; không đưa nhãn mô phỏng vào `X` |
| Luôn chọn `k` có inertia thấp nhất | Inertia giảm khi tăng `k`, cực đoan dẫn tới mỗi người một cụm | Xem **elbow** và các tiêu chí khác |
| Silhouette lớn nhất = đáp án duy nhất | Có thể ưu ái ít cụm/gần cầu, bỏ qua nhóm business hữu ích | So separation, stability, profile và size |
| Nhầm DB “cao hơn là tốt hơn” | DB đo mức tương tự/đè cụm | **DB thấp hơn** thường tốt hơn |
| Nhầm CH “thấp hơn là tốt hơn” | CH là tỉ lệ between/within có bậc tự do | **CH cao hơn** thường tốt hơn |
| Cộng `silhouette + CH − DB` thô | Các điểm số khác thang, CH áp đảo | Chuẩn hóa và nêu trọng số nếu thiết kế score |
| So WCSS của hai tập features khác nhau | Thang và số chiều khác nhau | Cố định preprocessing trong lúc so `k` |
| Không scale features | `detail_views` lấn át biến count nhỏ | Kiểm tra phân phối, `log1p` và scaling |
| Chấp nhận outlier mà không QA | Một lỗi retry có thể kéo tâm mạnh | Phân biệt lỗi đo và hành vi thật |
| Cho `NULL` = 0 ở cột contact | Thiếu tracking bị hiểu thành không liên hệ | Missingness/coverage, imputation có điều kiện |
| Đưa `user_id` hoặc nhãn mô phỏng vào `X` | Khoảng cách dựa vào thứ tự ID/đáp án nhân tạo | Chỉ dùng features hành vi được chốt |
| Đưa outcome sau snapshot vào `X` | Future leakage tạo cụm “dự báo” giả | Chốt lookback, tách outcome kỳ sau |
| Đếm event rows thay user rows | Người hoạt động nhiều được nhân trọng số | Một vector/người, đúng grain |
| Chỉ dùng `random_state=42` và nói “ổn định” | Tái lập không bằng ổn định khi thay dữ liệu | Seeds, subsample ARI, temporal drift |
| Tính ARI trên hai sample khác ID | Không cùng đơn vị tham chiếu | Predict tới **cùng reference panel** |
| Đòi ARI=1 cho mọi lần lấy mẫu | Hành vi/ranh giới có thể mơ hồ hợp lý | Đọc ARI cùng profile, size và mục đích |
| Đổi tên cụm theo số label | Cluster ID không có ngữ nghĩa cố định | Mapping theo profile/centroid có kiểm tra |
| Gọi `inverse_transform` của tâm log là mean raw | Geometric-like đại lượng khác arithmetic mean | `groupby` trên features gốc để báo mean/median |
| Coi nhóm nhỏ là “không có thật” | Có thể là một hành vi hiếm nhưng hợp lệ | Nêu `n`, privacy, power và mục tiêu |
| Tối đa sự cân bằng `n/k` không có yêu cầu | K-means không bị ràng buộc size | Nếu cần, dùng constrained clustering/rules |
| Dùng cluster profile để gán ý định/tính cách | Số event không chứng minh động cơ | Tên trung tính theo hành vi quan sát |
| Thấy conversion tương lai khác rồi khẳng định causal | Các nhóm không được randomize | Hậu kiểm mô tả, thử nghiệm nếu muốn nhân quả |
| Không so với rule-based baseline | K-means phức tạp nhưng có thể không thêm thông tin | So giá trị thêm so một ngưỡng đơn giản |
| Không kiểm tra event version/SDK drift | Tách cụm có thể chỉ là lỗi đo | QA feature mart và snapshot |
| Phân khúc người thành nhóm nhạy cảm không có căn cứ | Rủi ro công bằng và quyền riêng tư | Governance, minimization, audit hợp lệ |

## 32. Bài tập thực hành

Các bài dưới đây dùng **dữ liệu mô phỏng 480 người**, những bảng minh họa toán học được chỉ rõ, hoặc các tình huống độc lập ghi riêng. **Không cộng gộp số liệu từ các ví dụ độc lập**. Hãy giải trước khi xem phần tự đối chiếu.

### Bài 1 — Xác định estimand và đơn vị

Đội sản phẩm muốn phân khúc người tìm thuê theo hành vi 30 ngày qua. Nên dùng một dòng mỗi **user**, **session** hay **event**? Nêu lookback, snapshot và hai trường cần loại khỏi `X` trong mã Python.

### Bài 2 — K-means tối ưu điều gì?

Viết công thức WCSS/inertia, định nghĩa centroid. Nếu mô hình có inertia thấp, có được kết luận nó làm tăng số liên hệ hợp lệ không?

### Bài 3 — Tự tính WCSS trong một ví dụ 2D độc lập

Cho bốn điểm `(0,0),(0,2),(4,0),(4,2)`. Với `k=2`, gán hai điểm `x=0` vào tâm `(0,1)` và hai điểm `x=4` vào tâm `(4,1)`. Tính WCSS. Với `k=1`, tâm là `(2,1)`; tính WCSS. `k=4` có thể đạt WCSS bao nhiêu nếu mỗi điểm một cụm?

### Bài 4 — Tại sao phải chuẩn hóa?

Giả sử `detail_views_30d` dao động 0–500 còn `valid_contacts_30d` chỉ 0–10. Không scale thì Euclid ưu tiên biến nào? `StandardScaler` có bảo đảm hai biến độc lập về thông tin không?

### Bài 5 — `log1p`

Tính gần đúng `\log(1+x)` cho `x=0,9,99`. Vì sao dùng log có thể giảm sự lấn át của người có nhiều lượt xem tin, và nó có biến mọi người thành giống nhau không?

### Bài 6 — Elbow trong bảng riêng mục 9

Từ WCSS **k3=1.040**, **k4=790**, **k5=710**, tính mức giảm tuyệt đối và tương đối khi tăng từ 3→4 và 4→5. Có thể xem `k=4` là một ứng viên elbow không? Vì sao chưa kết luận?

### Bài 7 — Silhouette tại một điểm

Điểm A có `a=2, b=5`; điểm B có `a=4,b=3`. Tính silhouette của từng điểm, diễn giải dấu và phạm vi giá trị.

### Bài 8 — CH và DB

CH và DB đo gì, nên ưu tiên **tăng hay giảm** mỗi chỉ số? Có thể so CH của mô hình dùng chỉ hai features với CH của mô hình dùng năm features như một “chứng cứ tuyệt đối” không?

### Bài 9 — So nhiều `k`

Dùng **bảng giả định ở mục 18**: `k=3` có silhouette và ARI tốt hơn `k=4`, nhưng `k=4` có CH/DB tốt hơn. Nếu tổ chức chỉ đủ nguồn lực làm ba nhóm, phương án nào dễ bảo vệ hơn? Nếu cụm thứ tư tạo được một giả thuyết sản phẩm rõ ràng, điều gì cần kiểm tra trước khi chọn 4?

### Bài 10 — Ngưỡng cụm nhỏ

Cohort có **480 người**, yêu cầu cụm nhỏ nhất ít nhất **5%**. Số người tối thiểu là bao nhiêu? Một cụm có **20 người** đạt không? Nếu có một cụm 35 người, nó chiếm bao nhiêu phần trăm?

### Bài 11 — Ổn định nhãn và ARI

Hai mô hình gán cho **cùng 6 người** các nhãn `A=[0,0,1,1,2,2]` và `B=[2,2,0,0,1,1]`. ARI là bao nhiêu? Nếu hai vectors thuộc sáu người **khác ID**, có được so trực tiếp không?

### Bài 12 — Thiết kế subsample stability

Trong mã Python, tại sao giữ **96 người reference** khỏi tập fit, lấy subsample từ **384 người còn lại**, fit lại scaler và dự đoán trên đúng 96 người? Lý do nào khiến ARI cao chưa đủ chứng minh `k` hữu ích?

### Bài 13 — Tâm cụm và giá trị gốc

Một centroid trong không gian log có `\mathrm{mean}(\log(1+x))`. Vì sao `\exp(\mathrm{mean}(\log(1+x)))-1` không nhất thiết bằng `\mathrm{mean}(x)`? Muốn báo “cụm có trung bình 20 lượt tìm” nên tính thế nào?

### Bài 14 — Một cụm có silhouette âm

Trong cụm X có nhiều người `s(i)<0`, còn các cụm khác có silhouette cao. Có nên loại những người có giá trị âm để tăng điểm số? Đề xuất hai kiểm tra phù hợp hơn.

### Bài 15 — Dữ liệu thiếu

Một phiên bản App không gửi `listing_detail_viewed`, khiến những người trên App có `detail_views_30d` bị lưu bằng 0. Nếu đưa vào K-means, mô hình có thể tạo cụm nào **giả**? Cần làm gì trước khi phân khúc?

### Bài 16 — Future leakage

Mốc snapshot là `2026-12-01 00:00 UTC`. Trong mô hình clustering muốn đánh giá outcome 7 ngày kế, có được đưa `valid_contacts_next_7d` vào `X` không? `valid_contacts_30d` của lookback có thể là feature không?

### Bài 17 — Đặt tên cụm

Một cụm có median `detail_views_30d=120`, median `valid_contacts_30d=1`. Đặt tên cụm ngắn, trung tính; nêu **một giả thuyết nghiên cứu** và **một điều chưa thể khẳng định**.

### Bài 18 — Bốn cụm khác kích thước

Một phân hoạch trên 480 người có sizes **260, 110, 75, 35**. Tính tỷ trọng của cụm lớn nhất và nhỏ nhất. Nó có cân bằng không? Có vi phạm ngưỡng tối thiểu 5% của bài không?

### Bài 19 — R hay Python khác điểm số

Hai người dùng Python và R mô phỏng theo cùng **bốn khuôn hành vi và một seed có giá trị số giống nhau**, nhưng ra chỉ số khác nhau. Hãy nêu ba lý do có thể xảy ra và điều kiện để so code công bằng.

### Bài 20 — Giá trị kinh doanh và nhân quả

Cụm “liên hệ thường xuyên” có conversion 7 ngày tới cao hơn cụm “xem nhiều, ít liên hệ”. Có thể kết luận gửi thêm push cho cụm đầu sẽ làm tăng conversion không? Hãy đề xuất cách kiểm tra có căn cứ.

### Bài 21 — Viết kết luận cho quản lý

Viết **5–7 câu** về cách chọn `k` cho bộ 480 người: nêu unit, lookback, preprocessing, metrics, stability, cluster sizes, caveat và bước hậu kiểm. **Không** tuyên bố một `k` cụ thể là kết quả đã chạy vì bài không cung cấp output thực nghiệm.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Dùng **một dòng mỗi `user_id`**, phân khúc 480 người tìm thuê đủ điều kiện có hoạt động hợp lệ trong `[2026-11-01,2026-12-01)`, snapshot `2026-12-01 00:00 UTC`. Không đưa `user_id` hoặc `pattern_for_simulation` vào `X`. Đếm event/session thay user là đổi đơn vị.

**Bài 2:** `WCSS=\sum_{j=1}^k\sum_{i\in C_j}\|x_i-\mu_j\|^2`, với `\mu_j` là mean vector của cụm `j`. Inertia thấp cho biết điểm gần tâm theo Euclid đã scale, **không** chứng minh tăng conversion hay giá trị kinh doanh.

**Bài 3:** Với `k=2`, bốn điểm mỗi điểm cách centroid của mình 1 đơn vị, bình phương là 1; `WCSS_2=4`. Với `k=1`, mỗi điểm cách tâm `(2,1)` có bình phương `2^2+1^2=5`, nên `WCSS_1=4×5=20`. Với `k=4` một tâm/điểm, `WCSS_4=0`. Điều này cho thấy tối thiểu inertia thuần túy luôn ủng hộ tăng `k`.

**Bài 4:** Không scale, `detail_views_30d` thường áp đảo khoảng cách do miền giá trị lớn hơn. StandardScaler cân bằng **phương sai từng chiều trong tập fit**, nhưng nếu search/views tương quan thì vẫn có thông tin được tính trọng số lặp; scaling không bảo đảm độc lập hay quan trọng ngang nhau về business.

**Bài 5:** `\log(1+0)=0`; `\log(10)\approx2,3026`; `\log(100)\approx4,6052`. Log nén các số lớn, giữ 0 nhưng vẫn bảo toàn thứ tự trong từng biến; người có số đếm khác nhau không tự trở nên giống hệt nhau.

**Bài 6:** 3→4 giảm `1040-790=250`, tỷ lệ `250/1040≈24,04\%`. 4→5 giảm `790-710=80`, tỷ lệ `80/790≈10,13\%`. `k=4` là **ứng viên elbow** vì lợi ích cận biên giảm, nhưng cần silhouette/CH/DB, stability, size và profile.

**Bài 7:** A: `(5-2)/5=+0,6`, gần cụm mình hơn cụm khác. B: `(3-4)/4=-0,25`, gần cụm khác hơn cụm đang gán theo khoảng cách trung bình. Silhouette nằm trong **[-1,1]**, thường càng cao càng rõ; điểm singleton được quy ước 0.

**Bài 8:** CH là tỷ số giữa **between dispersion** và **within dispersion** có điều chỉnh bậc tự do → **cao hơn** thường tốt hơn. DB dùng tỉ số độ phân tán nội cụm trên khoảng cách tâm và láng giềng tương tự nhất → **thấp hơn** thường tốt hơn. Không so giá trị tuyệt đối của hai không gian features/scaling khác nhau như cùng mục tiêu.

**Bài 9:** Nếu vận hành chỉ hỗ trợ ba chương trình, **`k=3`** dễ bảo vệ vì ít nhóm, silhouette/ARI tốt trong bảng giả định. Nếu `k=4` thêm một hành vi hữu ích, phải kiểm tra **cluster profile khác thật, số người đủ, stability qua sampling/time, rủi ro và giá trị thử nghiệm**. Không chọn k4 chỉ vì CH tốt nhất.

**Bài 10:** `0,05×480=24` người tối thiểu. Cụm 20 người **không đạt**; cụm 35 người `35/480≈7,29\%`, đạt ngưỡng minh họa. Đây không phải yêu cầu toán học của K-means.

**Bài 11:** Hai phân hoạch chỉ khác **đổi tên cụm** nên `ARI=1`. Nếu vector A và B không căn trên **cùng sáu người theo cùng thứ tự**, không được so trực tiếp; số lượng phần tử bằng nhau không đủ.

**Bài 12:** Giữ 96 reference cố định giúp các phân hoạch luôn được so trên **cùng người**; fit scaler trên từng train subsample mô phỏng pipeline khi đổi tập người và tránh panel ảnh hưởng preprocessing. Median ARI cao chỉ phản ánh **tính nhất quán assignment** trong thiết kế, không chứng minh mục tiêu kinh doanh, công bằng hay hình học phân khúc phù hợp.

**Bài 13:** Do tính phi tuyến của log/exp, nghịch đảo trung bình log là đại lượng kiểu **trung bình nhân của `1+x` trừ 1**, nói chung khác mean số đếm. Muốn báo mean/median số lượt, dùng **`groupby(cluster)[raw_count].mean()/median()`** trên features gốc.

**Bài 14:** **Không** loại điểm âm chỉ để tăng score vì sẽ xóa những người mô hình xử lý khó. Nên xem **phân phối silhouette theo cụm và khoảng cách đến tâm gần nhất**, đồng thời xem outliers, missing features, mức trùng thông tin hoặc `k` quá lớn/không gian Euclid không phù hợp.

**Bài 15:** Mô hình có thể tạo **“cụm người không xem tin” giả**, thực chất là người chạy phiên bản App bị lỗi tracking. Cần QA event/version, coverage, phân biệt missing với 0, sửa pipeline, làm sensitivity; không dùng cụm đó để đánh giá con người.

**Bài 16:** **Không** đưa `valid_contacts_next_7d` vào `X` trước snapshot vì đó là **future leakage**. `valid_contacts_30d` trong lookback là hành vi nền, có thể làm feature nếu đúng quyền và mục tiêu; outcome tương lai chỉ dùng cho hậu kiểm với follow-up đủ.

**Bài 17:** Tên phù hợp: **“Xem nhiều, ít liên hệ”**. Giả thuyết: có thể cần kiểm tra **độ phù hợp của tin/luồng liên hệ**. Chưa thể khẳng định họ “không nghiêm túc”, “không đủ tiền” hoặc một thay đổi UI cụ thể sẽ tăng conversion.

**Bài 18:** Lớn nhất `260/480≈54,17\%`; nhỏ nhất `35/480≈7,29\%`. Phân hoạch **không cân bằng**, nhưng mọi cụm đều **≥24 người**, nên không vi phạm ngưỡng 5% minh họa. K-means không bắt buộc cân bằng.

**Bài 19:** Khác **bộ sinh ngẫu nhiên** dù seed bằng số, khác cách chuẩn hóa **sample vs population SD**, khác cách khởi tạo/thuật toán/hội tụ và local optima. Để so công bằng cần **cùng dữ liệu đầu vào, cùng features/transform/scale, cùng k, cách tính metric và đủ khởi tạo**, sau đó đối soát với tolerance thay vì bắt labels phải cùng số.

**Bài 20:** **Không.** Những người liên hệ nhiều trong lịch sử có thể tự chọn vào nhóm vì nhu cầu khác. Có thể dùng cụm để **đặt giả thuyết** và lập **A/B ngẫu nhiên trong đối tượng đủ điều kiện**, outcome server hợp lệ, có guardrails và power đủ. Nếu chỉ so conversion tương lai giữa cụm, kết quả là **mô tả liên hệ**, không phải tác động push.

**Bài 21:** Ví dụ: “Chúng tôi chuẩn bị một vector hành vi cho mỗi người tìm thuê, trong cohort **480 người có hoạt động hợp lệ trong 30 ngày tới trước 01/12/2026**. Ba biến đếm được biến đổi `log1p` và năm features được chuẩn hóa trước khi fit K-means. Thử `k=2–8` và so inertia/elbow, silhouette, Calinski–Harabasz, Davies–Bouldin, kích thước và phân bố silhouette từng cụm. Kiểm tra sự ổn định bằng cách fit lại trên subsamples và tính ARI trên **cùng panel 96 người**. Shortlist những `k` không có cụm quá nhỏ, profile có thể phân biệt và phù hợp khả năng nghiên cứu sản phẩm; không dựa vào một score hay nhãn khuôn sinh dữ liệu. Giá trị cuối cùng cần được đối soát bằng **output thực của mã**, với ghi chú rằng K-means phân khúc hành vi chứ không nhận dạng nguyên nhân. Sau khi chốt và version hóa, đánh giá trên outcome của một kỳ tương lai độc lập và chạy thử nghiệm nếu muốn xác nhận hành động theo cụm làm tăng giá trị.”

</details>

## 33. Checklist trước khi chốt mô hình phân cụm

- [ ] **Câu hỏi kinh doanh** và việc sử dụng cụm đã được xác định trước.
- [ ] **Unit** được chốt: một người, tài khoản, listing hay journey; dữ liệu một dòng/đơn vị.
- [ ] Cohort eligibility, snapshot và lookback chính xác, quyền sử dụng dữ liệu hợp lệ.
- [ ] Không dùng ID, nhãn sinh dữ liệu hoặc outcome tương lai làm đặc trưng clustering.
- [ ] Có **metric contract** cho mọi feature: định nghĩa, grain, cửa sổ, source và completeness.
- [ ] Đã phân biệt **true zero, UNKNOWN, NOT_APPLICABLE và PENDING**.
- [ ] Đã xử lý event duplicates, bot, lỗi phiên bản SDK và data quality.
- [ ] Phân phối, biến lệch phải, ngoại lệ và các cặp tương quan cao đã được xem xét.
- [ ] Log-transform/count transforms được chọn có lý do và được ghi phiên bản.
- [ ] Scaling fit đúng tập huấn luyện; không thay scaler âm thầm giữa các lần gán cụm.
- [ ] Hiểu K-means tối ưu **WCSS Euclid**, không phải conversion hay giá trị kinh doanh.
- [ ] Sử dụng đủ khởi tạo `n_init` và random seeds tái lập; kiểm tra local minima/hội tụ.
- [ ] Đã thử một **dải `k` ứng viên** phù hợp n và năng lực vận hành.
- [ ] Đã xem **elbow/inertia**, nhớ WCSS gần như luôn giảm khi `k` tăng.
- [ ] Đã xem **silhouette tổng và theo cụm**, kể cả tỷ lệ điểm âm.
- [ ] Đã xem **CH cao hơn** và **DB thấp hơn** là các chỉ báo hình học.
- [ ] Không cộng các chỉ số thô khác thang mà thiếu quy tắc chuẩn hóa/trọng số.
- [ ] Có **stability** theo seed/subsample, tính ARI trên **cùng reference panel**.
- [ ] Đã xem trường hợp **temporal drift** và thay đổi cohort/phiên bản đo lường.
- [ ] Đã kiểm tra số người/tỷ trọng trong **cụm nhỏ nhất**, privacy và power nghiên cứu.
- [ ] Profile được lập từ **số đếm/ngày gốc**, mean/median, không chỉ từ tọa độ z.
- [ ] Cluster labels được xem là **ID kỹ thuật**, không gắn tên cố định theo số label.
- [ ] Tên cụm mô tả **hành vi đo được**, không quy kết động cơ/đặc điểm nhạy cảm.
- [ ] Đã so giá trị thêm của clustering với **rule-based baseline đơn giản**.
- [ ] Khi `k` mâu thuẫn giữa các tiêu chí, đã ghi **trade-off và quyết định có điều kiện**.
- [ ] Nếu đánh giá outcome sau snapshot, đã tách **future window và completeness**.
- [ ] Không coi khác biệt conversion giữa cụm là bằng chứng causal về một chiến dịch.
- [ ] Có kiểm tra công bằng, quyền riêng tư, giới hạn phân khúc nhỏ và người phê duyệt.
- [ ] Lưu `model_version`, `feature_version`, `data_as_of`, code/seed, scorecard và rationale.

## 34. Ghi nhớ

**K-means nhóm các điểm số học bằng cách giảm tổng bình phương khoảng cách đến centroid trong một không gian đặc trưng đã chọn.** Thuật toán không biết trước mục tiêu kinh doanh, không tự xác định “cụm thật”, và số cluster ID không có nghĩa xếp hạng. Vì vậy **lựa chọn `k` là quyết định đa tiêu chí**: inertia và elbow xem mức khớp, silhouette xem tương đối gọn/tách, **CH cao hơn** và **DB thấp hơn** bổ sung góc nhìn hình học, **ARI trên cùng panel** đo ổn định, còn **quy mô cụm và profiling** cho biết khả năng dùng được.

Với ví dụ **480 người tìm thuê**, năm biến hành vi trong 30 ngày tới trước `2026-12-01` cần được kiểm tra chất lượng, log-transform một số counts, standardize rồi mới fit K-means với `k=2–8`. Dữ liệu được mô phỏng từ **bốn khuôn ban đầu** chỉ để dạy thuật toán, **không buộc người phân tích phải chọn `k=4`**. Một bảng giả định có thể ủng hộ `k=3` vì sự đơn giản/ổn định hoặc `k=4` vì sự khác biệt hồ sơ; quyết định phải dựa trên **kết quả thật của code, sự bền vững của các nhóm và hành động tiếp theo có thể kiểm chứng**.

Quy trình của **DATA_ANALYTICS** là **câu hỏi kinh doanh → unit/cohort/snapshot → feature mart và QA → log/scale/thử `k` → inertia/silhouette/CH/DB → stability/cluster sizes → profiling và đặt tên trung tính → kiểm tra drift/outcome tương lai → khuyến nghị có điều kiện và thử nghiệm nếu cần nhân quả**. Phân khúc tốt không phải phân khúc có score đẹp nhất, mà là phân khúc **đúng đối tượng, ổn định đủ mức, có thể diễn giải, an toàn khi dùng và giúp đặt ra quyết định được đánh giá bằng bằng chứng**.
