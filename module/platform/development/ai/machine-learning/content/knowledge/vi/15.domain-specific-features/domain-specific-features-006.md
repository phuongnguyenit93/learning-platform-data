# Đặc trưng địa lý bằng khoảng cách, vùng và quan hệ không gian

Vị trí có thể giải thích nhiều khác biệt mà các biến thông thường không thể hiện. Hai điểm giao dịch có cùng số lượt ghé thăm nhưng một điểm nằm gần ga tàu, trường học và khu dân cư; điểm còn lại nằm xa các tiện ích. Hai học viên có cùng thời lượng truy cập nền tảng nhưng sống ở các khu vực có chất lượng kết nối và múi giờ khác nhau. Trong các tình huống đó, vị trí, khoảng cách, vùng và quan hệ với những địa điểm xung quanh có thể trở thành **đặc trưng theo miền (domain-specific features)** hữu ích.

Đặc trưng địa lý không đơn giản là đưa kinh độ và vĩ độ vào mô hình. Tọa độ là cách biểu diễn vị trí; mô hình thường cần những đại lượng có ý nghĩa hơn như khoảng cách tới một địa điểm, số tiện ích trong bán kính, khu vực hành chính, thời gian di chuyển, mật độ hoặc mức độ kết nối với các vùng lân cận.

Bài học thuộc chương **Đặc trưng theo miền** của module **AI_MACHINE_LEARNING**. Module hướng dẫn chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài này tập trung vào cách chuyển dữ liệu vị trí thành đặc trưng có ý nghĩa, đồng thời kiểm soát sai số đo, quy mô địa lý, quyền riêng tư và rò rỉ dữ liệu không gian.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu điểm, đường, vùng và raster; xác định hệ tọa độ tham chiếu phù hợp.
2. Tính và lựa chọn khoảng cách địa lý phù hợp với câu hỏi nghiệp vụ.
3. Tạo đặc trưng vùng như mã khu vực, membership, khoảng cách tới ranh giới và thống kê vùng.
4. Tạo đặc trưng quan hệ không gian như láng giềng gần nhất, số điểm trong bán kính, mật độ, vùng lân cận và thời gian di chuyển.
5. Phân biệt khoảng cách đường chim bay với khoảng cách mạng lưới đường hoặc thời gian di chuyển.
6. Nhận diện sai số geocoding, tọa độ thiếu, sai hệ quy chiếu, hiệu ứng ranh giới và vấn đề đơn vị vùng.
7. Thiết kế train/test split có xét tự tương quan không gian và nguy cơ rò rỉ giữa các địa điểm gần nhau.
8. Sử dụng Python với pandas, GeoPandas, PyProj và scikit-learn để tạo một số đặc trưng địa lý phổ biến.
9. Diễn giải giới hạn của đặc trưng địa lý, tránh suy luận nhân quả hoặc kết luận về cá nhân từ thống kê vùng.

## 2. Các dạng dữ liệu địa lý

Dữ liệu địa lý mô tả vị trí và hình dạng của đối tượng trên bề mặt Trái Đất hoặc trong một hệ tọa độ quy ước.

| Dạng hình học | Mô tả | Ví dụ | Đặc trưng có thể tạo |
| --- | --- | --- | --- |
| **Point (điểm)** | Một vị trí có tọa độ. | Cửa hàng, trạm xe buýt, địa chỉ, thiết bị. | Khoảng cách, láng giềng, số điểm lân cận. |
| **LineString (đường)** | Một tuyến gồm nhiều đoạn nối. | Đường phố, tuyến xe buýt, sông. | Khoảng cách tới tuyến, chiều dài, khả năng tiếp cận. |
| **Polygon (vùng)** | Một miền có ranh giới khép kín. | Phường, quận, tỉnh, vùng phục vụ. | Mã vùng, diện tích, thống kê vùng, membership. |
| **MultiPolygon** | Nhiều polygon tạo thành một đối tượng. | Quần đảo, vùng hành chính có nhiều phần tách rời. | Membership, diện tích tổng, khoảng cách tới phần gần nhất. |
| **Raster (lưới ô)** | Dữ liệu được lưu trên các ô lưới. | Độ cao, nhiệt độ, mật độ dân số, ảnh vệ tinh. | Giá trị tại ô, trung bình vùng, gradient, khoảng cách tới ngưỡng. |

Một điểm có thể đại diện cho vị trí của một cơ sở, một địa chỉ được geocode hoặc tâm của một vùng. Những cách biểu diễn đó không tương đương. Ví dụ, centroid của một huyện không phải vị trí thực của mọi người trong huyện.

### 2.1. Hình học và thuộc tính

Một đối tượng địa lý thường có hai phần:

- **Geometry:** tọa độ và hình dạng.
- **Attributes:** mã, tên, loại đối tượng, thời gian hiệu lực, trạng thái và các thuộc tính mô tả khác.

Ví dụ một bảng điểm:

~~~text
site_id | site_type | longitude | latitude
S001    | store     | 106.7000  | 10.7760
S002    | station   | 106.6810  | 10.8010
~~~

Ví dụ bảng vùng:

~~~text
region_id | region_name | geometry
R01       | Region A    | Polygon(...)
R02       | Region B    | Polygon(...)
~~~

Khi kết hợp hai bảng, cần biết một điểm thuộc vùng nào, vùng có hiệu lực trong thời gian nào và hệ tọa độ của hai lớp có tương thích không.

## 3. Hệ tọa độ tham chiếu (CRS)

**Coordinate Reference System (CRS)** quy định cách tọa độ gắn với vị trí trên Trái Đất hoặc trên mặt phẳng. Nếu CRS sai hoặc bị nhầm, các phép đo khoảng cách và phép nối không gian có thể sai dù con số tọa độ nhìn vẫn hợp lệ.

### 3.1. Geographic CRS và Projected CRS

| Loại CRS | Tọa độ | Đơn vị thường gặp | Dùng khi |
| --- | --- | --- | --- |
| **Geographic CRS** | Kinh độ, vĩ độ | Độ | Lưu trữ vị trí toàn cầu, trao đổi dữ liệu, tính khoảng cách geodesic. |
| **Projected CRS** | Tọa độ trên mặt phẳng | Mét hoặc feet | Đo khoảng cách, diện tích và thực hiện phép toán hình học trong một vùng phù hợp. |

EPSG:4326 là một geographic CRS phổ biến dùng kinh độ/vĩ độ theo WGS 84. Các con số như 106,7 và 10,8 là độ, không phải mét. Không được lấy hiệu hai tọa độ rồi xem kết quả là khoảng cách mét.

Một projected CRS như UTM biểu diễn vị trí trên mặt phẳng theo mét. Tuy nhiên, phép chiếu gây biến dạng; một hệ UTM phù hợp với vùng địa lý cục bộ, không phải lựa chọn mặc định cho mọi điểm trên toàn cầu.

### 3.2. Gán CRS khác với chuyển CRS

Hai thao tác thường bị nhầm:

- **Set/assign CRS:** khai báo hệ tọa độ mà các con số hiện có đang sử dụng.
- **Reproject/transform CRS:** chuyển tọa độ từ hệ này sang hệ khác.

Nếu dữ liệu đã là longitude/latitude WGS 84 nhưng thiếu metadata, có thể gán CRS phù hợp sau khi xác minh hợp đồng dữ liệu. Nếu gán EPSG:3857 cho tọa độ độ kinh/vĩ độ mà không chuyển đổi, điểm sẽ nằm sai vị trí. Ngược lại, reproject từ CRS không đúng cũng tạo kết quả sai.

### 3.3. Kiểm tra thứ tự trục và miền tọa độ

Trong nhiều bảng, thứ tự cột là longitude rồi latitude; một số chuẩn hoặc API có quy tắc trục khác. Cần đọc tài liệu nguồn và kiểm tra:

- Longitude thường nằm trong khoảng từ -180 đến 180 độ.
- Latitude thường nằm trong khoảng từ -90 đến 90 độ.
- Với khu vực Việt Nam, longitude thường lớn hơn latitude về trị tuyệt đối; nhưng không dùng điều này thay cho kiểm tra CRS.
- Tọa độ 0,0 thường là giá trị mặc định/lỗi trong nhiều hệ thống, không phải vị trí thực mặc định.
- Điểm nằm trên biển, ngoài phạm vi dịch vụ hoặc xa vùng dự kiến cần được kiểm tra, không tự động loại bỏ.

### 3.4. Chọn phép chiếu cho phép đo

Đối với khu vực nhỏ, có thể chọn projected CRS phù hợp với vùng nghiên cứu rồi đo khoảng cách Euclidean theo mét. Với vùng rộng hoặc xuyên nhiều múi chiếu, dùng geodesic distance hoặc phương pháp phù hợp phạm vi.

Trong GeoPandas, có thể ước lượng UTM cho một vùng compact:

~~~python
metric_crs = points.estimate_utm_crs()
points_metric = points.to_crs(metric_crs)
~~~

Chỉ dùng cách này khi tập điểm nằm trong một vùng địa lý đủ gọn và UTM được ước lượng phù hợp. Với dữ liệu xuyên nhiều vùng, cực hoặc phạm vi toàn cầu, cần chọn CRS hoặc phép đo khác theo mục tiêu.

## 4. Khoảng cách địa lý

Khoảng cách là đặc trưng địa lý phổ biến, nhưng cần xác định **khoảng cách giữa những đối tượng nào, đo theo đường nào và dùng đơn vị gì**.

### 4.1. Khoảng cách Euclidean trong mặt phẳng

Với hai điểm trên hệ tọa độ phẳng có đơn vị mét:

\[
d_E(P_1,P_2)=
\sqrt{(x_2-x_1)^2+(y_2-y_1)^2}.
\]

Phép đo này phù hợp khi tọa độ đã ở projected CRS thích hợp cho vùng nghiên cứu. Không áp dụng trực tiếp công thức này lên longitude/latitude tính bằng độ rồi diễn giải kết quả là mét.

### 4.2. Khoảng cách Haversine

Với hai điểm trên bề mặt gần cầu, Haversine ước lượng khoảng cách cung lớn:

\[
a=\sin^2\left(\frac{\Delta\varphi}{2}\right)
+\cos(\varphi_1)\cos(\varphi_2)
\sin^2\left(\frac{\Delta\lambda}{2}\right),
\]

\[
d_H=2R\arcsin(\sqrt a),
\]

trong đó:

- \(\varphi_1,\varphi_2\) là vĩ độ theo radian.
- \(\lambda_1,\lambda_2\) là kinh độ theo radian.
- \(\Delta\varphi=\varphi_2-\varphi_1\), \(\Delta\lambda=\lambda_2-\lambda_1\).
- \(R\) là bán kính Trái Đất quy ước, thường xấp xỉ 6.371.000 mét.

Haversine tính khoảng cách đường chim bay trên mặt cầu xấp xỉ. Nó không tính đường phố, sông, cầu, địa hình, cấm đường hay phương tiện di chuyển.

### 4.3. Geodesic distance trên ellipsoid

Trái Đất không phải hình cầu hoàn hảo. Geodesic distance tính đường ngắn nhất trên một ellipsoid tham chiếu như WGS 84, thường chính xác hơn Haversine cho phép đo địa lý nghiêm túc. PyProj cung cấp Geod để tính geodesic:

~~~python
from pyproj import Geod

geod = Geod(ellps="WGS84")
lon1, lat1 = 106.7000, 10.7760
lon2, lat2 = 106.6810, 10.8010

azimuth_forward, azimuth_back, distance_m = geod.inv(
    lon1, lat1, lon2, lat2
)
print("Geodesic distance (m):", distance_m)
~~~

Kết quả là khoảng cách ellipsoid theo mét. Độ chính xác thực tế vẫn phụ thuộc độ chính xác tọa độ đầu vào.

### 4.4. Khoảng cách đường chim bay và khoảng cách mạng lưới

| Đặc trưng | Cách tính | Câu hỏi phù hợp |
| --- | --- | --- |
| Straight-line distance | Euclidean projected hoặc geodesic | Hai địa điểm gần nhau đến mức nào theo không gian? |
| Road-network distance | Đường đi ngắn nhất trên mạng lưới đường | Đi theo đường bộ phải đi bao xa? |
| Travel time | Tối ưu theo thời gian trên mạng lưới và điều kiện di chuyển | Mất bao lâu để đến nơi? |
| Transit accessibility | Kết hợp tuyến, điểm dừng, lịch và thời gian chờ | Có thể đến bằng phương tiện công cộng thuận tiện không? |

Hai địa điểm cách nhau 1 km theo đường chim bay có thể cách nhau 5 km theo đường bộ nếu bị ngăn bởi sông hoặc đường cao tốc. Nếu mục tiêu là giao hàng, cấp cứu hoặc tiếp cận dịch vụ, thời gian di chuyển thường phù hợp hơn khoảng cách hình học.

### 4.5. Tạo đặc trưng khoảng cách tới địa điểm tham chiếu

Với điểm của đối tượng \(i\) và một địa điểm tham chiếu \(r\):

\[
d_{i,r}=\operatorname{distance}(P_i,P_r).
\]

Ví dụ:

- Khoảng cách tới trạm xe buýt gần nhất.
- Khoảng cách tới cơ sở y tế gần nhất.
- Khoảng cách tới trung tâm dịch vụ.
- Khoảng cách tới cơ sở cùng loại gần nhất.
- Khoảng cách tới bờ biển, sông hoặc đường chính.

Chọn điểm tham chiếu phải có căn cứ. Nếu mô hình dự báo khả năng sử dụng dịch vụ, khoảng cách tới cơ sở đang hoạt động ở thời điểm dự báo có thể hữu ích; dùng vị trí của cơ sở mở trong tương lai sẽ gây leakage.

### 4.6. Biến đổi khoảng cách

Khoảng cách thường lệch phải: nhiều điểm ở gần, một số điểm ở rất xa. Có thể dùng:

\[
\log(1+d),\qquad \frac{1}{1+d},\qquad
\mathbf 1(d\le r).
\]

Mỗi biến đổi có cách diễn giải khác nhau:

- \(\log(1+d)\) giảm ảnh hưởng của khoảng cách rất lớn.
- \(1/(1+d)\) biểu diễn mức gần, nhưng cần thống nhất đơn vị và cách xử lý \(d=0\).
- Indicator trong bán kính \(r\) mô tả việc có nằm trong ngưỡng tiếp cận hay không.

Không chọn ngưỡng bán kính sau khi xem test. Bán kính nên dựa trên nghiệp vụ, nghiên cứu trước hoặc lựa chọn trong train/validation.

## 5. Đặc trưng theo vùng địa lý

Nhiều quyết định được tổ chức theo vùng: phường, quận, tỉnh, khu vực phục vụ, vùng khí hậu hoặc vùng bán kính quanh một cơ sở. Từ tọa độ điểm, ta có thể xác định vùng chứa điểm và gắn thuộc tính của vùng vào bản ghi.

### 5.1. Point-in-polygon

Cho điểm \(P_i\) và tập vùng polygon \(\{R_1,\ldots,R_m\}\), đặc trưng membership có thể là:

\[
\operatorname{region}(P_i)=R_j
\quad\text{nếu }P_i\in R_j.
\]

Ví dụ:

- Mã phường/quận của một địa chỉ.
- Vùng phục vụ của một chi nhánh.
- Khu vực hành chính tại thời điểm giao dịch.
- Vùng rủi ro ngập lụt hoặc vùng phủ sóng.

Một điểm có thể nằm ngoài mọi polygon nếu lớp vùng không bao phủ toàn bộ khu vực hoặc tọa độ bị lỗi. Cũng có thể có nhiều polygon chồng lấn. Không được giả định mỗi điểm luôn có đúng một vùng.

### 5.2. Điểm nằm trên ranh giới

Các phép hình học có thể xử lý điểm trên biên khác nhau:

- **within:** điểm nằm bên trong vùng, thường không coi điểm nằm chính xác trên biên là within.
- **contains:** polygon chứa điểm theo quy tắc hình học tương ứng.
- **intersects** hoặc **covers:** có thể tính cả điểm chạm ranh giới, tùy predicate.

Nếu điểm nằm trên ranh giới giữa hai vùng, có thể có nhiều kết quả hoặc không có kết quả tùy phép nối. Cần định nghĩa chính sách:

1. Chọn vùng theo mã hành chính chính thức của địa chỉ.
2. Dùng quy tắc ưu tiên đã được thống nhất.
3. Gắn nhãn boundary/ambiguous và không ép về một vùng nếu chưa đủ bằng chứng.

Không tùy tiện chọn polygon đầu tiên mà thư viện trả về; thứ tự dữ liệu không phải quy tắc nghiệp vụ.

### 5.3. Mã vùng và phân cấp hành chính

Một vùng có thể có phân cấp:

\[
\text{địa chỉ}\rightarrow\text{phường/xã}
\rightarrow\text{quận/huyện}
\rightarrow\text{tỉnh/thành}.
\]

Có thể tạo các đặc trưng:

- region_id ở nhiều cấp.
- Loại vùng đô thị/nông thôn nếu định nghĩa rõ.
- Diện tích vùng.
- Mật độ dân số hoặc mật độ cơ sở.
- Khoảng cách tới trung tâm vùng.
- Thuộc vùng dịch vụ hoặc vùng rủi ro.

Mã vùng thường là biến phân loại, không phải số liên tục. Không bình phương mã quận 1, 2, 3 như một đại lượng có thứ tự. Có thể one-hot encode, target encode trong pipeline có kiểm soát hoặc dùng phương pháp xử lý categorical phù hợp.

### 5.4. Thống kê vùng và chuẩn hóa mẫu số

Thay vì chỉ gắn mã vùng, có thể gắn thống kê tổng hợp:

- Số cơ sở trên km².
- Số trạm dịch vụ trên 10.000 dân.
- Tỷ lệ hộ có kết nối internet.
- Trung vị thời gian di chuyển tới cơ sở.
- Số sự kiện trên số người đủ điều kiện.

Ví dụ mật độ điểm:

\[
\operatorname{density}(R_j)=
\frac{\#\{\text{điểm trong }R_j\}}
{\operatorname{area}(R_j)}.
\]

Nếu mục tiêu là khả năng tiếp cận của dân cư, số cơ sở trên 10.000 dân có thể phù hợp hơn số cơ sở trên km². Chọn mẫu số theo cơ chế nghiệp vụ; mật độ theo diện tích và tỷ lệ theo dân số trả lời các câu hỏi khác nhau.

Khi tính diện tích polygon, không lấy diện tích trực tiếp từ longitude/latitude theo độ. Dùng equal-area projected CRS phù hợp với vùng nghiên cứu hoặc phép tính diện tích geodesic trên ellipsoid. Một projected CRS dùng tốt cho khoảng cách cục bộ chưa chắc bảo toàn diện tích; cần chọn theo phép đo đang thực hiện.

### 5.5. Dùng centroid cẩn thận

Centroid là điểm hình học trung tâm của một đối tượng, thường dùng để đại diện vùng trong bản đồ hoặc phép tính gần đúng. Nhưng centroid của polygon lõm hoặc vùng có hình dạng phức tạp có thể nằm ngoài polygon. Nếu cần một điểm chắc chắn nằm trên hoặc trong vùng, có thể dùng representative point/point on surface tùy thư viện.

Centroid cũng không nhất thiết là trung tâm dân cư hoặc trung tâm hoạt động. Để đo khả năng tiếp cận, nên cân nhắc phân bố dân cư, vị trí các điểm phát sinh nhu cầu hoặc mạng lưới giao thông thay vì chỉ dùng centroid.

### 5.6. Vùng có hiệu lực theo thời gian

Ranh giới hành chính, vùng phục vụ hoặc vùng rủi ro có thể thay đổi. Khi phân tích lịch sử, cần lưu:

- Mã vùng và phiên bản hình học.
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Nguồn dữ liệu và ngày cập nhật.
- Quy tắc xử lý sự kiện trước/sau thay đổi ranh giới.

Nếu dùng polygon hiện tại để gắn nhãn cho mọi dữ liệu lịch sử, một địa chỉ có thể bị gán vào vùng chưa tồn tại tại thời điểm sự kiện. Đối với dự báo, thuộc tính vùng phải phản ánh thông tin có sẵn tại prediction time.

## 6. Quan hệ không gian giữa các đối tượng

Vị trí của một đối tượng có ý nghĩa một phần vì những gì nằm xung quanh nó. Quan hệ không gian có thể được mô tả bằng láng giềng gần nhất, số điểm trong bán kính, k-nearest neighbors, vùng tiếp giáp hoặc khoảng cách tới các loại địa hình/đường.

### 6.1. Láng giềng gần nhất

Với điểm \(P_i\) và tập điểm tham chiếu \(Q\), khoảng cách tới láng giềng gần nhất:

\[
d_{\min}(P_i,Q)=\min_{q\in Q}d(P_i,q).
\]

Ví dụ:

- Khoảng cách tới trạm xe buýt gần nhất.
- Khoảng cách tới bệnh viện gần nhất.
- Khoảng cách tới cửa hàng cùng loại gần nhất.
- Khoảng cách tới điểm có dịch vụ cụ thể gần nhất.

Nếu tập tham chiếu rỗng hoặc không có điểm trong phạm vi hợp lệ, kết quả là missing/undefined chứ không phải 0. Cần quy định cách xử lý và có thể thêm cờ không tìm thấy điểm tham chiếu.

### 6.2. Số điểm trong bán kính

Với bán kính \(r\), số điểm tham chiếu quanh \(P_i\):

\[
C_i(r)=\sum_{j=1}^{N}
\mathbf 1\big(d(P_i,Q_j)\le r\big).
\]

Ví dụ số cửa hàng trong bán kính 500 m, số trạm y tế trong 2 km hoặc số trường học trong 3 km. Nên tạo nhiều bán kính nếu nghiệp vụ có nhiều ngưỡng tiếp cận; mỗi ngưỡng cần được định nghĩa trước hoặc lựa chọn trong validation.

Khi đếm láng giềng của chính tập điểm đang xét, phải quyết định có tính điểm \(i\) vào chính nó hay không. Nếu đếm mật độ cửa hàng quanh từng cửa hàng, thường cần loại chính nó khỏi số lượng láng giềng.

### 6.3. Mật độ kernel

Số điểm trong bán kính dùng ngưỡng cứng: điểm ngay ngoài bán kính không được tính, điểm ngay trong bán kính được tính như nhau. Kernel density estimation (KDE) gán trọng số giảm dần theo khoảng cách:

\[
\hat\rho(P_i)=
\sum_{j=1}^{N}
K\left(\frac{d(P_i,Q_j)}{h}\right),
\]

trong đó \(K\) là kernel và \(h\) là bandwidth. KDE tạo bề mặt mật độ mượt hơn, nhưng kết quả nhạy với bandwidth, kernel, biên vùng và mật độ lấy mẫu. Nếu cần mật độ theo đơn vị diện tích, phải dùng cách chuẩn hóa phù hợp.

### 6.4. K-nearest neighbors

Thay vì bán kính cố định, k-nearest neighbors (kNN) lấy \(k\) điểm gần nhất:

\[
\mathcal N_k(P_i)=
\underset{A\subseteq Q,\ |A|=k}{\operatorname{arg\,min}}
\sum_{q\in A}d(P_i,q).
\]

Nói cách khác, \(\mathcal N_k(P_i)\) là tập gồm đúng \(k\) điểm tham chiếu có khoảng cách nhỏ nhất tới \(P_i\); nếu có các điểm đồng hạng ở ranh giới thứ \(k\), cần quy tắc xử lý tie.

Có thể tạo:

- Khoảng cách tới láng giềng thứ nhất, thứ ba hoặc thứ năm.
- Trung bình khoảng cách tới k láng giềng.
- Số lượng từng loại địa điểm trong k láng giềng.
- Tỷ lệ các loại cơ sở trong khu vực lân cận.

Với k cố định, vùng tìm kiếm rộng hơn ở khu vực thưa và hẹp hơn ở khu vực dày. Đây là đặc điểm cần lưu ý khi diễn giải khoảng cách kNN.

### 6.5. Quan hệ tiếp giáp vùng

Hai polygon có thể được xem là láng giềng nếu:

- Chia sẻ một đoạn biên (rook contiguity).
- Có ít nhất một điểm chung trên biên (queen contiguity).
- Nằm trong một khoảng cách định trước (distance-based neighbors).

Từ quan hệ tiếp giáp có thể tạo:

- Số vùng kề.
- Danh sách vùng kề.
- Tỷ lệ vùng kề có đặc điểm nhất định.
- Giá trị trung bình có trọng số từ các vùng kề.

Quy tắc contiguity cần được chọn theo hình học và câu hỏi. Các vùng đảo có thể không có láng giềng tiếp giáp dù có liên kết giao thông thực tế.

### 6.6. Spatial weights matrix

Ma trận trọng số không gian \(W=[w_{ij}]\) mô tả mức liên hệ giữa đối tượng \(i\) và \(j\). Ví dụ:

- \(w_{ij}=1\) nếu hai vùng tiếp giáp, ngược lại bằng 0.
- \(w_{ij}=1/d_{ij}\) nếu hai điểm ở khoảng cách hữu hạn, ngược lại bằng 0.
- Chỉ giữ k láng giềng gần nhất.

Có thể chuẩn hóa theo hàng để tổng trọng số mỗi hàng bằng 1:

\[
w_{ij}^{*}=\frac{w_{ij}}{\sum_j w_{ij}},
\]

nếu tổng hàng dương. Đối tượng không có láng giềng cần quy tắc riêng; không chia cho 0.

### 6.7. Spatial lag

Với một biến \(x\) được quan sát tại các đối tượng, spatial lag của đối tượng \(i\):

\[
(Wx)_i=\sum_jw_{ij}x_j.
\]

Nó mô tả mức giá trị của biến ở các láng giềng theo ma trận trọng số. Ví dụ có thể tính mức độ hoạt động trung bình ở các khu vực lân cận hoặc số cơ sở dịch vụ tại vùng kề.

**Cảnh báo cho học máy:** nếu \(x\) là nhãn mục tiêu hoặc một thống kê được tính từ nhãn, chỉ dùng thông tin láng giềng đã có sẵn tại prediction time và được phép quan sát. Tính spatial lag từ toàn bộ nhãn, bao gồm test hoặc tương lai, sẽ gây leakage. Trong bài toán dự báo, phải tạo spatial feature theo cách có thể tái hiện tại thời điểm triển khai.

## 7. Tự tương quan không gian và cụm địa lý

Các quan sát gần nhau thường giống nhau hơn các quan sát ở xa do cùng điều kiện hạ tầng, môi trường, kinh tế hoặc cơ chế vận hành. Hiện tượng này gọi là **spatial autocorrelation**.

### 7.1. Spatial autocorrelation

Tự tương quan không gian mô tả mức độ các giá trị tại một vị trí liên hệ với giá trị ở những vị trí lân cận. Có thể gặp:

- **Positive spatial autocorrelation:** vùng có giá trị cao nằm gần vùng cao, vùng thấp nằm gần vùng thấp.
- **Negative spatial autocorrelation:** vùng cao thường nằm cạnh vùng thấp.
- **Không có cấu trúc rõ:** giá trị không thể hiện mẫu hình không gian theo ma trận trọng số đã chọn.

Ví dụ, tỷ lệ sử dụng dịch vụ cao ở một khu vực có thể đi cùng tỷ lệ cao ở các khu vực lân cận do cùng hạ tầng hoặc chiến dịch. Điều đó không chứng minh một khu vực gây ra thay đổi ở khu vực bên cạnh.

### 7.2. Moran's I

Một chỉ số toàn cục thường dùng là Moran's I. Với \(n\) đơn vị không gian, giá trị đã được center \(z_i=x_i-\bar x\), trọng số \(w_{ij}\) và \(S_0=\sum_i\sum_jw_{ij}\):

\[
I=
\frac{n}{S_0}
\frac{\sum_i\sum_jw_{ij}z_iz_j}
{\sum_i z_i^2}.
\]

Giá trị dương thường gợi ý các giá trị tương tự tập trung gần nhau; giá trị âm gợi ý các giá trị khác nhau nằm cạnh nhau. Diễn giải và phân phối tham chiếu phụ thuộc ma trận trọng số, số vùng, dữ liệu và cách kiểm định. Không có một ngưỡng số học cố định áp dụng cho mọi tập dữ liệu.

### 7.3. Local spatial clusters

Một thống kê cục bộ như Local Moran's I hoặc Getis-Ord Gi* có thể giúp xác định cụm:

- **High-high:** vùng giá trị cao cạnh vùng cao.
- **Low-low:** vùng thấp cạnh vùng thấp.
- **High-low:** vùng cao cạnh vùng thấp.
- **Low-high:** vùng thấp cạnh vùng cao.

Các kết quả cục bộ thường cần kiểm soát nhiều phép kiểm định vì mỗi vùng tạo một thống kê. Nên báo cách hiệu chỉnh hoặc xem đây là phân tích khám phá cần xác nhận.

### 7.4. Không dùng spatial lag của nhãn một cách tùy tiện

Trong mô hình dự báo tỷ lệ sự kiện theo vùng, spatial lag của nhãn ở các vùng lân cận có thể rất dự báo tốt. Nhưng nếu nhãn của các vùng lân cận chưa được biết tại thời điểm dự báo, đặc trưng đó không thể sử dụng.

Một số cách hợp lệ tùy bài toán:

- Dùng thống kê vùng lân cận từ kỳ trước đã công bố.
- Dùng dữ liệu vận hành đã sẵn có và không phụ thuộc nhãn tương lai.
- Tính spatial lag trong train bằng quy trình out-of-fold để tránh một dòng góp vào chính đặc trưng của nó.
- Mô hình hóa cấu trúc không gian trực tiếp nếu mục tiêu là suy luận không gian, không phải tạo feature đơn giản.

Phải xác định rõ thông tin nào có sẵn khi mô hình đưa ra dự báo. Tính một đặc trưng được phép trên train nhưng không có ở thời điểm triển khai vẫn là lỗi thiết kế.

## 8. Hiệu ứng quy mô vùng và sai lầm suy luận

Đặc trưng vùng rất dễ bị diễn giải quá mức vì dữ liệu tổng hợp không mô tả chính xác từng cá nhân.

### 8.1. Modifiable Areal Unit Problem (MAUP)

MAUP là vấn đề kết quả phân tích thay đổi khi thay đổi cách chia vùng hoặc quy mô vùng. Hai dạng thường gặp:

- **Scale effect:** kết quả khác khi gộp các đơn vị nhỏ thành đơn vị lớn.
- **Zoning effect:** kết quả khác khi dùng ranh giới vùng khác dù quy mô tương tự.

Ví dụ, tỷ lệ sử dụng dịch vụ có thể khác khi tính theo phường, quận hoặc vùng bán kính 2 km. Các vùng hành chính không nhất thiết phản ánh khu vực sinh hoạt hoặc di chuyển thực tế.

Để giảm rủi ro:

1. Nêu rõ cấp vùng và phiên bản ranh giới.
2. So sánh kết quả ở nhiều cấp hợp lý khi quyết định nhạy với phân vùng.
3. Không coi vùng hành chính là nhóm hành vi tự nhiên.
4. Dùng dữ liệu điểm hoặc lưới khi cần độ phân giải cao và có quyền sử dụng.
5. Báo giới hạn do vùng có kích thước, dân số và hình dạng khác nhau.

### 8.2. Ecological fallacy

**Ecological fallacy** là suy luận đặc điểm cá nhân từ thống kê tổng hợp ở cấp nhóm. Ví dụ một quận có thu nhập trung bình cao không có nghĩa mọi người trong quận đều có thu nhập cao. Một vùng có tỷ lệ sử dụng dịch vụ thấp không có nghĩa mọi cá nhân ở đó ít quan tâm đến dịch vụ.

Đặc trưng vùng có thể hữu ích cho dự báo ở cấp cá nhân, nhưng cần hiểu rằng nó đại diện cho **bối cảnh vùng**, không phải thuộc tính cá nhân được quan sát trực tiếp. Cần kiểm tra hiệu năng và sai lệch theo nhóm, tránh diễn giải thành đánh giá cá nhân.

### 8.3. Boundary effect

Một điểm ở sát ranh giới vùng có thể có dịch vụ gần nhất nằm bên kia biên. Nếu chỉ đếm tiện ích trong polygon chứa điểm, ta bỏ qua những tiện ích ở vùng kề nhưng cách vài mét.

Các cách xử lý:

- Dùng buffer quanh điểm hoặc quanh vùng thay vì chỉ dùng polygon hành chính.
- Tính khoảng cách tới tiện ích gần nhất trên toàn khu vực lân cận.
- Dùng network travel time qua ranh giới.
- Ghi rõ nếu chỉ đếm đối tượng nằm bên trong vùng.

Không cắt dữ liệu tại biên nghiên cứu rồi kết luận vùng sát mép thiếu tiện ích nếu phần ngoài biên không được quan sát.

### 8.4. Centroid và diện tích không phản ánh phân bố bên trong

Hai vùng có cùng diện tích nhưng dân cư có thể tập trung ở hai đầu khác nhau. Khoảng cách từ centroid tới cơ sở có thể không đại diện cho khoảng cách mà cư dân thực sự phải đi.

Nếu có dữ liệu phù hợp, có thể tính:

- Khoảng cách có trọng số theo dân số.
- Trung vị hoặc phân vị khoảng cách từ lưới dân cư tới dịch vụ.
- Tỷ lệ dân số trong vùng tiếp cận theo thời gian.
- Thời gian di chuyển trung bình theo phân bố nhu cầu.

Các đặc trưng này tốt hơn cho câu hỏi tiếp cận dịch vụ, nhưng đòi hỏi nguồn dữ liệu và giả định rõ ràng.

## 9. Chất lượng tọa độ và bất định vị trí

Đặc trưng địa lý chỉ chính xác khi tọa độ đủ đáng tin cậy. Một con số có sáu chữ số thập phân không đảm bảo vị trí được đo chính xác đến từng mét.

### 9.1. Nguồn tọa độ khác nhau

| Nguồn | Đặc điểm | Rủi ro |
| --- | --- | --- |
| GPS/GNSS | Vị trí thiết bị theo thời điểm | Sai số do nhà cao tầng, trong nhà, môi trường và thiết bị. |
| Geocoding địa chỉ | Địa chỉ chuyển thành tọa độ | Có thể trả về tâm đường, tòa nhà hoặc centroid khu vực. |
| Centroid vùng | Điểm đại diện polygon | Không đại diện vị trí thực của từng người hoặc cơ sở. |
| Nhập thủ công | Tọa độ do người dùng nhập | Sai thứ tự trục, lỗi dấu thập phân, độ chính xác không đồng đều. |
| IP geolocation | Vị trí ước lượng từ địa chỉ IP | Có thể chỉ xác định được thành phố hoặc vùng rộng. |

Nên lưu nguồn tọa độ, thời điểm, độ chính xác hoặc mức tin cậy nếu có. Không trộn GPS chính xác với centroid quận mà không đánh dấu loại vị trí.

### 9.2. Sai số tọa độ ảnh hưởng khoảng cách

Giả sử tọa độ điểm có sai số vị trí tối đa gần \(\epsilon\) mét. Khoảng cách giữa hai điểm có thể sai lệch cỡ tối đa khoảng \(\epsilon_1+\epsilon_2\) theo bất đẳng thức tam giác, trong mô hình sai số giới hạn đơn giản.

Nếu hai địa điểm cách nhau 20 m nhưng mỗi tọa độ có sai số hàng trăm mét, thứ hạng láng giềng gần nhất không đáng tin. Không nên tạo feature “cơ sở gần nhất” với độ chính xác giả tạo.

### 9.3. Điểm geocode theo địa chỉ

Geocoder có thể trả:

- Điểm rooftop/building.
- Điểm nội suy trên đoạn đường.
- Centroid khu phố hoặc vùng hành chính.
- Kết quả mơ hồ với nhiều ứng viên.

Nếu chỉ có geocode mức khu vực, khoảng cách tới cửa hàng có thể sai đáng kể. Có thể:

- Lưu geocode precision/type.
- Dùng khoảng cách tới vùng hoặc centroid với nhãn rõ ràng.
- Loại các kết quả không đạt tiêu chuẩn chất lượng đã định.
- Dùng nhiều ứng viên và phân tích độ nhạy nếu bài toán cho phép.

### 9.4. Không biến missing thành tọa độ 0,0

Nếu latitude/longitude bị thiếu, không điền 0,0 rồi tính khoảng cách. Cách làm này tạo một điểm giả ngoài khơi Tây Phi và có thể làm mô hình học tín hiệu sai.

Nên giữ missing, thêm cờ thiếu vị trí nếu hữu ích và xem cơ chế thiếu theo nguồn/nhóm. Chỉ impute tọa độ khi có phương pháp địa lý hợp lệ, chẳng hạn vị trí cấp vùng có nguồn và độ phân giải được ghi rõ.

### 9.5. Kiểm tra tọa độ không hợp lệ

Các kiểm tra cơ bản:

- Latitude, longitude null hoặc ngoài miền.
- Tọa độ trùng bất thường.
- Điểm nằm ngoài vùng hoạt động được kỳ vọng.
- Tọa độ thay đổi đột ngột giữa các lần đo của cùng thiết bị.
- Vị trí không khớp với địa chỉ hoặc mã vùng.
- Điểm nằm trên biển hoặc trong khu vực không thể tiếp cận khi nghiệp vụ yêu cầu vị trí mặt đất.

Điểm trên biển không nhất thiết luôn sai; có thể là tàu, phao hoặc đối tượng hàng hải. Quy tắc kiểm tra phải dựa vào loại đối tượng.

## 10. Quyền riêng tư và sử dụng dữ liệu vị trí

Vị trí có thể là dữ liệu nhạy cảm vì có thể tiết lộ nơi ở, nơi làm việc, lịch trình hoặc thói quen của một cá nhân. Đặc trưng địa lý cần được thiết kế theo mục đích và quyền sử dụng dữ liệu.

### 10.1. Giảm độ chi tiết khi không cần tọa độ chính xác

Nếu mục tiêu chỉ cần bối cảnh khu vực, có thể dùng:

- Mã vùng hành chính thay cho tọa độ chính xác.
- Ô lưới địa lý có kích thước phù hợp.
- Khoảng cách đã làm tròn hoặc phân nhóm theo dải.
- Thống kê tổng hợp theo vùng với ngưỡng số lượng tối thiểu.

Không giữ tọa độ chính xác chỉ vì hệ thống có thể thu thập. Mức chi tiết phải phù hợp mục đích, quyền truy cập và thời gian lưu giữ.

### 10.2. Jitter không phải bảo đảm ẩn danh

Thêm nhiễu ngẫu nhiên vào tọa độ (jitter) có thể làm khó việc nhìn vị trí chính xác trên bản đồ, nhưng không tự động ẩn danh. Nhiều điểm có nhiễu hoặc dữ liệu phụ trợ vẫn có thể giúp suy ra vị trí thật. Nếu cần bảo vệ dữ liệu, phải dùng quy trình đánh giá quyền riêng tư phù hợp; không tuyên bố an toàn chỉ vì đã dịch tọa độ vài trăm mét.

### 10.3. Thống kê vùng nhỏ

Một vùng có rất ít người có thể làm lộ thông tin cá nhân khi công bố số lượng hoặc đặc điểm. Có thể:

- Gộp vùng nhỏ với vùng lân cận hợp lý.
- Ẩn hoặc làm thô thống kê dưới ngưỡng.
- Giới hạn quyền truy cập và log truy vấn.
- Kiểm tra nguy cơ suy luận khi kết hợp nhiều bảng.

Ẩn một ô đơn lẻ nhưng công bố tổng của hàng/cột có thể vẫn cho phép suy ra giá trị ẩn bằng phép trừ. Cần kiểm tra cả các phép tổng hợp liên quan.

## 11. Python: tạo đặc trưng địa lý với GeoPandas

Ví dụ dưới đây minh họa cách tạo geometry từ tọa độ, chuyển sang CRS mét phù hợp cho khu vực compact, tính khoảng cách tới cơ sở gần nhất và gắn mã vùng.

~~~python
import pandas as pd
import geopandas as gpd


# DataFrame đầu vào:
# locations: site_id, longitude, latitude
# facilities: facility_id, longitude, latitude
# regions: region_id, geometry (polygon)

locations = locations.dropna(
    subset=["longitude", "latitude"]
).copy()
facilities = facilities.dropna(
    subset=["longitude", "latitude"]
).copy()

points = gpd.GeoDataFrame(
    locations,
    geometry=gpd.points_from_xy(
        locations["longitude"],
        locations["latitude"],
    ),
    crs="EPSG:4326",
)

facility_points = gpd.GeoDataFrame(
    facilities,
    geometry=gpd.points_from_xy(
        facilities["longitude"],
        facilities["latitude"],
    ),
    crs="EPSG:4326",
)

regions = regions.to_crs(points.crs)

# Chỉ dùng estimate_utm_crs khi dữ liệu thuộc vùng địa lý compact.
metric_crs = points.estimate_utm_crs()
points_m = points.to_crs(metric_crs)
facilities_m = facility_points.to_crs(metric_crs)

# Tìm cơ sở gần nhất theo khoảng cách Euclidean trên projected CRS.
nearest = gpd.sjoin_nearest(
    points_m,
    facilities_m[["facility_id", "geometry"]],
    how="left",
    distance_col="nearest_facility_m",
)

# Gắn vùng bằng point-in-polygon.
regions_m = regions.to_crs(metric_crs)
with_region = gpd.sjoin(
    nearest,
    regions_m[["region_id", "geometry"]],
    how="left",
    predicate="within",
)

print(with_region[
    ["site_id", "facility_id", "nearest_facility_m", "region_id"]
].head())
~~~

### 11.1. Những điều cần kiểm tra trong ví dụ

- Tọa độ đầu vào được xác nhận là longitude/latitude theo EPSG:4326.
- Phép chiếu UTM phù hợp với vùng dữ liệu compact; không dùng một UTM duy nhất cho phạm vi toàn quốc hoặc toàn cầu mà không đánh giá biến dạng.
- Nếu có nhiều cơ sở cùng khoảng cách gần nhất, sjoin_nearest có thể trả nhiều dòng cho một điểm. Cần quy tắc xử lý tie nếu mô hình yêu cầu đúng một dòng mỗi site.
- Nếu một điểm nằm trên ranh giới, predicate within có thể không gán vùng; cần chính sách boundary riêng.
- Nếu vùng có polygon chồng lấn, một điểm có thể xuất hiện nhiều lần sau spatial join.
- Nếu không có cơ sở tham chiếu, distance sẽ missing; không điền 0.

### 11.2. Đếm điểm trong bán kính bằng BallTree

Với tọa độ kinh/vĩ độ, BallTree của scikit-learn hỗ trợ metric haversine khi đầu vào được chuyển sang radian:

~~~python
import numpy as np
from sklearn.neighbors import BallTree

EARTH_RADIUS_M = 6_371_000.0
radius_m = 1_000.0

coords_rad = np.radians(
    points[["latitude", "longitude"]].to_numpy()
)

tree = BallTree(coords_rad, metric="haversine")
neighbors = tree.query_radius(
    coords_rad,
    r=radius_m / EARTH_RADIUS_M,
)

# Ví dụ đếm các điểm lân cận khác, loại chính điểm đang xét.
points["neighbor_count_1km"] = [
    len(indexes) - 1 for indexes in neighbors
]
~~~

Đoạn code đếm điểm trong cùng tập points, bao gồm các điểm trùng tọa độ khác nhau nhưng trừ đi một điểm tự thân. Nếu cần đếm cơ sở tham chiếu từ một tập riêng, xây BallTree từ tọa độ cơ sở rồi query các điểm cần dự báo; khi đó không trừ 1 trừ khi tập hai bên có cùng đối tượng và định nghĩa yêu cầu loại chính nó.

Haversine dùng bán kính Trái Đất quy ước nên là khoảng cách cung lớn xấp xỉ. Nếu yêu cầu chính xác cao hoặc cần đo trên ellipsoid, cân nhắc geodesic. Với vùng compact và CRS mét thích hợp, có thể dùng spatial index hoặc phép đo Euclidean.

### 11.3. Tạo đặc trưng vùng và đếm theo nhóm

Sau khi spatial join, có thể tổng hợp theo vùng:

~~~python
region_summary = (
    with_region.groupby("region_id")
    .agg(
        site_count=("site_id", "nunique"),
        median_nearest_facility_m=("nearest_facility_m", "median"),
        mean_nearest_facility_m=("nearest_facility_m", "mean"),
    )
    .reset_index()
)
~~~

Nếu gắn thống kê vùng vào từng điểm, phải kiểm tra một điểm chỉ được gắn đúng một vùng theo quy tắc đã chọn. Nếu spatial join tạo nhiều dòng do polygon chồng lấn, groupby có thể đếm lặp. Không dùng bảng tổng hợp trước khi giải quyết cardinality.

## 12. Tạo đặc trưng mạng lưới và khả năng tiếp cận

Khoảng cách đường chim bay dễ tính nhưng có thể không phản ánh việc di chuyển thực tế. Khi bài toán phụ thuộc tiếp cận, cần mô hình hóa mạng lưới.

### 12.1. Mạng lưới đường

Một road network có thể được biểu diễn bằng graph:

- Node là giao lộ hoặc điểm nối.
- Edge là đoạn đường.
- Edge weight có thể là chiều dài, thời gian, chi phí hoặc một đại lượng phụ thuộc phương tiện.

Đường đi ngắn nhất theo chiều dài:

\[
\operatorname{dist}_{road}(u,v)
=\min_{\pi:u\rightarrow v}
\sum_{e\in\pi}\operatorname{length}(e).
\]

Đường đi nhanh nhất:

\[
\operatorname{time}(u,v)
=\min_{\pi:u\rightarrow v}
\sum_{e\in\pi}\operatorname{time}(e).
\]

Hai tuyến có chiều dài khác nhau nhưng thời gian có thể đảo chiều do tốc độ, tắc nghẽn, đường một chiều, phí cầu đường hoặc loại phương tiện.

### 12.2. Thời gian di chuyển phụ thuộc thời điểm

Thời gian đi từ A tới B lúc 8 giờ sáng có thể khác lúc 22 giờ. Đặc trưng nên nêu rõ:

- Phương tiện: đi bộ, xe đạp, xe máy, ô tô, phương tiện công cộng.
- Thời điểm khởi hành hoặc khoảng thời gian.
- Có tính tắc nghẽn, lịch tuyến và thời gian chờ hay không.
- Nguồn mạng lưới và ngày cập nhật.

Nếu mô hình dự báo nhu cầu giao hàng ngày mai, không dùng thời gian di chuyển được tính từ dữ liệu giao thông tương lai chưa có tại prediction time. Có thể dùng thời gian lịch sử theo khung giờ hoặc dự báo giao thông được tạo từ nguồn sẵn có.

### 12.3. Accessibility và catchment

Một số đặc trưng khả năng tiếp cận:

- Có ít nhất một cơ sở trong 15 phút di chuyển.
- Số cơ sở trong 30 phút.
- Dân số trong vùng phục vụ.
- Tỷ lệ dân số có thể đến dịch vụ trong ngưỡng thời gian.
- Số dịch vụ khác nhau có thể tiếp cận.

Vùng phục vụ (catchment area) theo mạng lưới khác buffer hình tròn. Một buffer 2 km không tính rào cản, cầu, sông hoặc đường cấm; catchment 15 phút theo mạng lưới phản ánh đường đi có thể sử dụng hơn.

### 12.4. Chi phí và giới hạn dữ liệu mạng

Tạo travel-time features có thể đòi hỏi API định tuyến hoặc dữ liệu mạng đường có giấy phép. Cần:

- Kiểm tra điều khoản sử dụng và giới hạn truy vấn.
- Lưu ngày truy vấn, phiên bản mạng và phương tiện.
- Cache kết quả theo cặp điểm và điều kiện phù hợp.
- Xử lý tuyến không tồn tại hoặc không thể đi.
- Không giả định mọi người dùng có cùng phương tiện hoặc khả năng di chuyển.

Nếu dữ liệu mạng không đủ, dùng khoảng cách geodesic như đặc trưng gần đúng và ghi rõ hạn chế, không gọi nó là thời gian di chuyển.

## 13. Chia tập dữ liệu và rò rỉ không gian

Các quan sát gần nhau thường chia sẻ đặc điểm môi trường và nguồn dữ liệu. Nếu chia ngẫu nhiên từng dòng, điểm train có thể nằm ngay cạnh điểm test. Mô hình được đánh giá trên một vị trí gần như đã thấy bối cảnh của nó, khiến điểm số lạc quan so với triển khai ở khu vực mới.

### 13.1. Spatial leakage

Rò rỉ không gian có thể xảy ra khi:

- Điểm ở cùng một địa chỉ hoặc cùng cụm rất gần nhau xuất hiện trong cả train và test.
- Nhiều bản ghi của cùng một cơ sở được chia sang hai tập.
- Đặc trưng vùng được tính từ nhãn của toàn bộ dữ liệu, gồm cả test.
- Spatial lag dùng kết quả ở vùng test hoặc tương lai chưa có tại thời điểm dự báo.
- Một bản đồ/ranh giới được cập nhật sau thời điểm dự báo nhưng dùng để tạo đặc trưng lịch sử.

Ngay cả khi không dùng nhãn, random split có thể đánh giá sai mục tiêu nếu câu hỏi thực tế là dự báo cho một vùng hoàn toàn mới.

### 13.2. Chọn split theo mục tiêu tổng quát hóa

| Mục tiêu | Thiết kế đánh giá nên cân nhắc |
| --- | --- |
| Dự báo điểm mới xen giữa các điểm đã biết | Random split có thể phù hợp nếu triển khai đúng kiểu nội suy và các phụ thuộc được xử lý. |
| Dự báo cho vùng chưa từng thấy | Holdout theo vùng, group split hoặc leave-one-region-out. |
| Dự báo tương lai tại các vùng hiện có | Time split, rolling-origin; chỉ dùng thông tin không gian sẵn có tại thời điểm đó. |
| Dự báo cho vùng mới trong tương lai | Kết hợp holdout theo vùng và thời gian. |
| Nhiều bản ghi cùng cơ sở/địa chỉ | Chia theo entity/group để tránh cùng đối tượng xuất hiện ở cả hai tập. |

Không có split nào luôn đúng. Phải viết rõ mô hình sẽ được dùng để nội suy ở khu vực đã biết hay ngoại suy sang khu vực mới.

### 13.3. Spatial block split

Một cách tạo nhóm là chia mặt phẳng đã chiếu thành các ô vuông. Các điểm trong cùng ô thuộc cùng block; dùng block làm group để chia train/test.

~~~python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit

# points_m là GeoDataFrame ở projected CRS, đơn vị mét.
block_size_m = 5_000

points_m["block_x"] = np.floor(
    points_m.geometry.x / block_size_m
).astype("int64")
points_m["block_y"] = np.floor(
    points_m.geometry.y / block_size_m
).astype("int64")

points_m["spatial_block"] = (
    points_m["block_x"].astype(str)
    + "_"
    + points_m["block_y"].astype(str)
)

splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.2,
    random_state=42,
)

train_idx, test_idx = next(
    splitter.split(
        points_m,
        y,
        groups=points_m["spatial_block"],
    )
)

train_data = points_m.iloc[train_idx].copy()
test_data = points_m.iloc[test_idx].copy()
~~~

Đây là ví dụ minh họa, không phải công thức chọn block size tối ưu. Block 5 km chỉ có ý nghĩa khi phù hợp phạm vi, mức tự tương quan và khoảng cách sử dụng thực tế. Nếu block quá nhỏ, train và test ở hai ô kề nhau vẫn rất gần; nếu quá lớn, số nhóm ít và phân bố train/test có thể mất cân bằng.

### 13.4. Spatial buffer

Để giảm việc điểm train nằm sát điểm test, có thể tạo vùng đệm quanh test rồi loại các điểm train nằm trong buffer. Bán kính buffer nên dựa trên phạm vi tự tương quan hoặc khoảng cách triển khai cần kiểm tra.

Buffer làm giảm số mẫu train và có thể tăng độ khó đánh giá. Cần báo:

- Kích thước block và buffer.
- Số điểm bị loại.
- Khoảng cách gần nhất giữa train và test.
- Phân bố mục tiêu và đặc trưng theo các tập.

### 13.5. Spatial cross-validation

Thay vì một lần holdout, có thể chia nhiều fold theo vùng/block, mỗi fold giữ một số vùng làm test. Báo trung bình và độ phân tán metric giữa các fold. Nếu một vùng có đặc điểm rất khác, cần báo riêng kết quả vùng đó thay vì chỉ một trung bình.

### 13.6. Kiểm tra residual theo không gian

Sau khi fit, vẽ residual trên bản đồ và xem chúng có tạo cụm không. Nếu vùng sai số dương tập trung cạnh nhau, mô hình có thể bỏ sót cấu trúc không gian hoặc biến bối cảnh. Có thể kiểm tra Moran's I trên residual nếu có ma trận trọng số hợp lý.

Residual có tự tương quan không gian không tự động có nghĩa phải thêm latitude/longitude. Cần tìm nguyên nhân có ý nghĩa: thiếu biến môi trường, khác biệt hạ tầng, sai ranh giới, drift hoặc sai dạng mô hình.

## 14. Danh mục đặc trưng địa lý theo bài toán

Không phải bài toán nào cũng cần cùng một bộ feature. Bắt đầu từ quyết định hoặc hành vi cần dự báo.

| Bài toán | Đặc trưng có thể hữu ích | Cần thận trọng |
| --- | --- | --- |
| Chọn vị trí cơ sở | Dân số tiếp cận, khoảng cách tới đối thủ, travel time, mật độ dịch vụ, vùng phục vụ. | Dữ liệu dân số và đối thủ phải đúng thời điểm, độ phân giải. |
| Dự báo nhu cầu giao hàng | Khoảng cách tới kho, mật độ đơn lịch sử, travel time, vùng giao, độ phủ đường. | Chỉ dùng thông tin có sẵn khi dự báo; traffic tương lai chưa biết có thể leakage. |
| Dự báo nhu cầu dịch vụ | Số cơ sở gần nhất, dân số trong catchment, mức tiếp cận, vùng hành chính. | Mẫu số dân số, thời điểm mở cơ sở, MAUP. |
| Dự báo sự cố hạ tầng | Khoảng cách tới sông/đường/dây truyền tải, độ cao, độ dốc, vùng rủi ro. | Nguồn bản đồ, thời điểm cập nhật và độ chính xác vị trí. |
| Phân tích môi trường | Elevation, land cover, khoảng cách nguồn phát thải, giá trị raster lân cận. | Tính tương quan không gian và sai số đo. |
| Phân tích học tập theo khu vực | Mức tiếp cận internet/dịch vụ, vùng thời gian, bối cảnh địa phương ở mức tổng hợp. | Không suy diễn năng lực cá nhân từ thống kê vùng; bảo vệ vị trí cá nhân. |

### 14.1. Feature dictionary

Mỗi đặc trưng nên có mô tả chuẩn:

| Trường | Ví dụ |
| --- | --- |
| Tên | nearest_clinic_distance_m |
| Định nghĩa | Khoảng cách geodesic từ điểm nhu cầu tới cơ sở y tế gần nhất đang hoạt động tại thời điểm dự báo. |
| Hình học | Point đến Point. |
| Phép đo | Geodesic trên WGS 84. |
| Đơn vị | Mét. |
| Nguồn | Danh mục cơ sở y tế có thời điểm hiệu lực. |
| Thời điểm khả dụng | Danh mục cơ sở đã xác nhận trước prediction time. |
| Xử lý thiếu | Missing + cờ không có cơ sở trong phạm vi dữ liệu. |
| Giới hạn | Không phản ánh đường đi hoặc thời gian chờ. |

Feature dictionary giúp nhóm phát triển hiểu cùng một cách về phép đo, nguồn và giới hạn. Tên biến đơn thuần không đủ để tái lập.

## 15. Quy trình tạo đặc trưng địa lý có thể lặp lại

Một quy trình thực tế có thể đi theo các bước:

1. **Xác định câu hỏi:** mô hình cần dự báo gì và vị trí có vai trò nào?
2. **Xác định đơn vị:** một điểm là người, giao dịch, cơ sở, vùng hay sự kiện?
3. **Xác minh CRS:** nguồn tọa độ, datum, thứ tự trục và đơn vị.
4. **Kiểm tra chất lượng:** null, tọa độ ngoài miền, geocode precision, điểm trùng và phạm vi dữ liệu.
5. **Chọn phép đo:** geodesic, projected Euclidean, network distance hay travel time.
6. **Chọn vùng và thời điểm:** polygon/version có hiệu lực khi nào?
7. **Tạo feature:** khoảng cách, count, density, membership, neighbors, accessibility hoặc spatial lag.
8. **Kiểm tra ranh giới và quy mô:** boundary effect, MAUP, centroid và mẫu số.
9. **Kiểm soát quyền riêng tư:** chỉ giữ mức chi tiết cần thiết.
10. **Chia tập dữ liệu:** spatial/time/group split theo mục tiêu tổng quát hóa.
11. **Đánh giá:** hiệu năng, sai số theo vùng và residual spatial autocorrelation.
12. **Ghi metadata:** nguồn, phiên bản bản đồ, ngày hiệu lực, phép chiếu, tham số và code.

~~~mermaid
flowchart TD
    A["Bài toán và đơn vị dự báo"] --> B["Nguồn vị trí, geometry và CRS"]
    B --> C["Kiểm tra tọa độ và độ chính xác"]
    C --> D["Chọn khoảng cách, vùng hoặc quan hệ"]
    D --> E["Tạo feature tại đúng thời điểm"]
    E --> F["Kiểm tra MAUP, boundary và privacy"]
    F --> G["Spatial / temporal / group split"]
    G --> H["Huấn luyện và đánh giá ngoài mẫu"]
    H --> I["Residual map và kiểm tra spatial autocorrelation"]
    I --> J["Ghi feature dictionary và phiên bản dữ liệu"]
~~~

### 15.1. Tái lập kết quả

Đối với mỗi lần tạo feature, lưu:

- Nguồn tọa độ và nguồn hình học.
- CRS nguồn và CRS đích.
- Ngày tải và phiên bản dữ liệu.
- Phương pháp khoảng cách và đơn vị.
- Bán kính, k, bandwidth hoặc quy tắc contiguity.
- Phiên bản ranh giới và thời gian hiệu lực.
- Quy tắc xử lý tie, boundary, missing và đối tượng ngoài vùng.
- Prediction time và dữ liệu được phép sử dụng.

Nếu nguồn bản đồ cập nhật, cùng một địa chỉ có thể cho khoảng cách hoặc vùng khác. Không thể tái lập feature nếu không lưu phiên bản và ngày dữ liệu.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đo khoảng cách trực tiếp từ kinh độ/vĩ độ như tọa độ mét | Khoảng cách sai đơn vị và sai tỷ lệ theo vĩ độ. | Dùng geodesic/Haversine hoặc projected CRS phù hợp. |
| Gán CRS thay vì chuyển CRS | Điểm có thể bị đặt sai vị trí. | Phân biệt assign CRS với reproject và xác minh nguồn. |
| Dùng một projected CRS cho phạm vi toàn cầu | Biến dạng lớn ở vùng ngoài phạm vi phù hợp. | Chọn phép đo/CRS theo vùng và mục tiêu. |
| Nhầm longitude với latitude | Điểm nằm sai vị trí hoặc ngoài miền. | Kiểm tra thứ tự trục và miền tọa độ. |
| Coi khoảng cách đường chim bay là thời gian di chuyển | Không tính đường đi, rào cản và giao thông. | Dùng network distance hoặc travel time khi câu hỏi cần. |
| Dùng centroid như vị trí thực của mọi người trong vùng | Sai lệch tiếp cận và mất phân bố bên trong vùng. | Dùng điểm dân cư/lưới hoặc ghi rõ đây là đại diện vùng. |
| Dùng polygon hiện tại cho toàn bộ lịch sử | Gán vùng sai tại thời điểm sự kiện. | Quản lý phiên bản và hiệu lực thời gian của ranh giới. |
| Không xử lý điểm nằm trên ranh giới | Một điểm bị gán nhiều vùng hoặc không vùng nào. | Định nghĩa boundary policy rõ ràng. |
| Đếm tiện ích chỉ trong polygon chứa điểm | Bỏ qua dịch vụ ngay bên kia ranh giới. | Dùng buffer, toàn bộ vùng lân cận hoặc network accessibility. |
| So số cơ sở tuyệt đối giữa vùng diện tích/dân số khác nhau | So sánh không công bằng. | Chuẩn hóa theo diện tích, dân số hoặc exposure phù hợp. |
| Điền tọa độ thiếu bằng 0,0 | Tạo vị trí giả và khoảng cách sai. | Giữ missing, cờ thiếu và xử lý theo nguồn. |
| Tin số chữ số thập phân là độ chính xác thật | Tạo feature có vẻ chính xác hơn chất lượng nguồn. | Lưu geocode precision và sai số vị trí. |
| Tạo spatial lag từ nhãn test/tương lai | Leakage trực tiếp từ mục tiêu. | Chỉ dùng thông tin có sẵn tại prediction time; tính out-of-fold khi cần. |
| Random split cho các điểm gần nhau | Test quá giống train, đánh giá lạc quan cho vùng mới. | Spatial/group/time split theo mục tiêu triển khai. |
| Gộp thống kê vùng rồi suy luận cho cá nhân | Ecological fallacy. | Diễn giải là bối cảnh vùng, kiểm tra ở cấp cá nhân khi có dữ liệu hợp lệ. |
| Bỏ qua MAUP | Kết luận thay đổi khi thay cấp vùng hoặc ranh giới. | Báo cấp vùng, thử độ nhạy và giải thích giới hạn. |
| Công bố vị trí quá chi tiết | Có thể tiết lộ nơi ở, lịch trình hoặc danh tính. | Giảm độ phân giải, tổng hợp, kiểm soát truy cập và đánh giá quyền riêng tư. |

## 17. Checklist trước khi đưa đặc trưng địa lý vào mô hình

**Dữ liệu và hệ tọa độ**

- [ ] Biết nguồn, ý nghĩa và thời điểm của từng tọa độ.
- [ ] Xác minh longitude/latitude, datum, CRS và thứ tự trục.
- [ ] Kiểm tra null, giá trị ngoài miền, điểm trùng và vị trí bất thường.
- [ ] Có thông tin geocode precision hoặc mức tin cậy khi cần.
- [ ] Chọn projected CRS phù hợp hoặc geodesic cho phép đo.

**Thiết kế đặc trưng**

- [ ] Khoảng cách đúng đối tượng, phép đo và đơn vị.
- [ ] Phân biệt đường chim bay, đường mạng và thời gian di chuyển.
- [ ] Vùng, ranh giới và dữ liệu tham chiếu có phiên bản/hiệu lực đúng thời điểm.
- [ ] Bán kính, k, bandwidth và quy tắc tiếp giáp có căn cứ.
- [ ] Mẫu số mật độ/tỷ lệ phù hợp với câu hỏi.
- [ ] Missing, không có láng giềng và boundary được xử lý rõ ràng.

**Chất lượng và diễn giải**

- [ ] Đã xem xét MAUP, boundary effect và centroid bias.
- [ ] Không suy luận thuộc tính cá nhân từ thống kê vùng.
- [ ] Đã kiểm tra độ nhạy theo quy mô vùng hoặc tham số lân cận khi cần.
- [ ] Có kiểm tra residual theo không gian và nhóm địa lý.

**Thời điểm, đánh giá và quyền riêng tư**

- [ ] Mọi feature có sẵn tại prediction time.
- [ ] Spatial lag hoặc thống kê vùng không dùng nhãn test/tương lai.
- [ ] Split phản ánh nội suy hay ngoại suy không gian, thời gian và thực thể.
- [ ] Đã đánh giá khoảng cách giữa train/test hoặc spatial block khi cần.
- [ ] Chỉ giữ mức chi tiết vị trí cần thiết và có quyền sử dụng.
- [ ] Lưu nguồn, phiên bản bản đồ, CRS, tham số và code để tái lập.

## 18. Bài tập thực hành

Các số liệu dưới đây là **giả định phục vụ học tập**. Hãy tự giải trước khi xem gợi ý.

### Bài A — Chọn phép đo khoảng cách

Một mô hình dự báo thời gian giao hàng. Kho và khách hàng cách nhau 2 km theo đường chim bay nhưng phải đi vòng qua sông, tuyến đường bộ dài 6 km.

1. Đặc trưng nào phản ánh tốt hơn quãng đường giao hàng?
2. Nếu thời gian giao hàng là mục tiêu, nên cân nhắc đặc trưng nào ngoài khoảng cách?
3. Vì sao khoảng cách geodesic vẫn có thể hữu ích dù không phải quãng đường thực?

### Bài B — Haversine và đơn vị

Hai điểm có tọa độ kinh/vĩ độ. Một người tính hiệu longitude bằng 0,01 rồi nhân 111.000 m để ước lượng khoảng cách.

1. Vì sao cách tính này chưa đủ chính xác?
2. Khoảng cách một độ kinh độ thay đổi theo yếu tố nào?
3. Nêu hai phương pháp phù hợp hơn để tính khoảng cách.

### Bài C — Point-in-polygon

Một điểm nằm đúng trên ranh giới giữa hai phường. Spatial join với predicate within không trả về vùng nào.

1. Điều này có nhất thiết chứng minh tọa độ sai không?
2. Nêu hai chính sách xử lý hợp lệ.
3. Vì sao không nên tùy tiện lấy polygon đầu tiên trong kết quả intersects?

### Bài D — Mật độ và mẫu số

Vùng A có 20 cơ sở trên diện tích 10 km² và dân số 100.000. Vùng B có 30 cơ sở trên diện tích 60 km² và dân số 30.000.

1. Tính mật độ cơ sở/km² của mỗi vùng.
2. Tính số cơ sở trên 10.000 dân.
3. Vùng nào có mật độ theo diện tích cao hơn? Vùng nào có số cơ sở trên đầu người cao hơn?
4. Hai chỉ số có trả lời cùng một câu hỏi không?

### Bài E — Láng giềng và bán kính

Một điểm có 7 cơ sở trong bán kính 1 km và 15 cơ sở trong bán kính 3 km.

1. Tạo hai đặc trưng count.
2. Nếu tính thêm density, có thể dùng mẫu số nào?
3. Vì sao không nên gọi count trong 3 km là mật độ?

### Bài F — Spatial leakage

Một tập dữ liệu có nhiều giao dịch ở cùng một khu phố. Nhóm nghiên cứu chia ngẫu nhiên từng giao dịch vào train/test và đạt AUC 0,95. Khi thử ở một quận mới, AUC giảm còn 0,68.

1. Một nguyên nhân có thể giải thích chênh lệch?
2. Thiết kế đánh giá nào phù hợp hơn nếu mục tiêu là quận mới?
3. Nêu thêm một kiểm tra residual hoặc spatial autocorrelation.

### Bài G — Spatial lag của nhãn

Mục tiêu là dự báo số yêu cầu tại từng vùng trong tháng tới. Một đặc trưng được tính là trung bình số yêu cầu của các vùng kề trong chính tháng tới, dùng dữ liệu đầy đủ sau khi tháng kết thúc.

1. Đặc trưng này có hợp lệ tại thời điểm dự báo đầu tháng không?
2. Đề xuất một phiên bản spatial lag có thể hợp lệ.
3. Nếu mục tiêu là nowcasting và nhãn vùng kề được cập nhật theo thời gian thực, cần ghi rõ điều kiện nào?

### Bài H — MAUP và ecological fallacy

Một phân tích cho thấy quận có thu nhập trung bình cao có tỷ lệ sử dụng dịch vụ cao. Một báo cáo kết luận mọi cá nhân thu nhập cao đều sử dụng dịch vụ nhiều hơn.

1. Đây là lỗi suy luận gì?
2. Vì sao kết quả có thể đổi khi chuyển từ cấp quận sang cấp phường?
3. Nêu cách báo cáo thận trọng hơn.

### Bài I — Chất lượng tọa độ

Một nguồn dữ liệu có 30% địa chỉ được geocode về centroid phường, 50% về đoạn đường và 20% về rooftop.

1. Vì sao không nên coi mọi tọa độ có cùng độ chính xác?
2. Đề xuất một feature chất lượng vị trí.
3. Khi đo khoảng cách tới cơ sở gần nhất, cần báo hoặc kiểm tra điều gì?

### Bài J — Quyền riêng tư

Một nhóm muốn công bố bản đồ điểm nhà của học viên để minh họa mức độ tiếp cận nền tảng.

1. Rủi ro chính là gì?
2. Nêu ba cách giảm chi tiết vị trí.
3. Vì sao jitter tọa độ không tự bảo đảm ẩn danh?

## 19. Gợi ý đáp án và tự đối chiếu

**Bài A.**

1. Quãng đường mạng lưới đường bộ 6 km phản ánh tốt hơn hành trình giao hàng.
2. Travel time theo giờ khởi hành, loại phương tiện, tắc nghẽn, thời gian chờ và điều kiện tuyến đường.
3. Geodesic nhanh, nhất quán và hữu ích làm baseline hoặc đo khoảng cách địa lý tổng quát; nó cũng có thể hữu ích khi nghiên cứu gần đường chim bay.

**Bài B.**

1. Hiệu longitude theo độ chưa chuyển thành mét chính xác và chưa tính vĩ độ, hiệu latitude, độ cong Trái Đất.
2. Một độ longitude thay đổi theo latitude, xấp xỉ tỷ lệ với cos(latitude) trong mô hình cầu.
3. Dùng Haversine/geodesic hoặc chuyển sang projected CRS thích hợp rồi đo Euclidean.

**Bài C.**

1. Không. Điểm có thể nằm chính xác trên biên, và within thường không tính điểm biên là nằm trong polygon.
2. Dùng mã hành chính chính thức của địa chỉ; hoặc gắn nhãn boundary/ambiguous để xử lý theo quy tắc nghiệp vụ. Có thể dùng ưu tiên đã được thống nhất nếu nguồn dữ liệu hỗ trợ.
3. Vì thứ tự polygon trong file không có ý nghĩa địa lý/nghiệp vụ; chọn tùy tiện làm kết quả không tái lập và có thể gán sai vùng.

**Bài D.**

- A: \(20/10=2\) cơ sở/km²; \(20/100.000\times10.000=2\) cơ sở/10.000 dân.
- B: \(30/60=0{,}5\) cơ sở/km²; \(30/30.000\times10.000=10\) cơ sở/10.000 dân.

A có mật độ theo diện tích cao hơn; B có số cơ sở trên đầu người cao hơn. Hai chỉ số khác nhau: một đo mức tập trung theo diện tích, một đo mức cung ứng tương đối theo dân số.

**Bài E.**

1. count_1km = 7 và count_3km = 15.
2. Có thể chia số cơ sở cho diện tích hình tròn \(\pi r^2\) nếu khu vực quan sát đầy đủ và giả định không gian phù hợp; hoặc dùng diện tích vùng/diện tích có thể tiếp cận.
3. Count là số lượng tuyệt đối trong một bán kính, chưa chuẩn hóa theo diện tích hoặc dân số nên không phải mật độ.

**Bài F.**

1. Điểm train và test trong cùng khu phố chia sẻ bối cảnh không gian; mô hình có thể nội suy rất tốt nhưng không tổng quát hóa sang quận mới.
2. Holdout theo quận hoặc spatial block/leave-one-region-out; nếu triển khai tương lai thì kết hợp time split.
3. Vẽ residual trên bản đồ, kiểm tra cụm sai số hoặc Moran's I với ma trận trọng số được định nghĩa trước.

**Bài G.**

1. Không, nếu số yêu cầu tháng tới chưa có tại thời điểm đầu tháng. Đây là leakage từ tương lai.
2. Dùng spatial lag của tháng trước đã hoàn tất và sẵn có; hoặc thống kê lịch sử chỉ dùng dữ liệu đến cuối tháng trước.
3. Phải xác định thời điểm cập nhật, độ trễ dữ liệu, vùng nào đã có nhãn, cách tránh dùng chính mục tiêu cần dự báo và cách mô phỏng đúng trạng thái thông tin ở thời điểm nowcast.

**Bài H.**

1. Ecological fallacy: suy luận hành vi cá nhân từ thống kê tổng hợp cấp quận.
2. Ranh giới và quy mô vùng thay đổi thành phần dân cư, diện tích và cách tổng hợp; đó là MAUP.
3. Báo mối liên hệ ở cấp vùng, nêu cấp vùng và kỳ dữ liệu, tránh kết luận cá nhân; nếu muốn phân tích cá nhân cần dữ liệu cá nhân hợp lệ và thiết kế phù hợp.

**Bài I.**

1. Rooftop chính xác hơn centroid phường; geocode trên đoạn đường là vị trí nội suy, độ sai khác khác nhau.
2. Thêm geocode_type/precision hoặc cờ vị trí là rooftop, street, area centroid.
3. Báo phép đo và độ bất định; phân tích độ nhạy theo nhóm precision hoặc loại các kết quả không đạt chuẩn đã định trước.

**Bài J.**

1. Có thể lộ nơi ở hoặc suy ra danh tính, lịch trình và hành vi của học viên.
2. Tổng hợp theo vùng, chuyển thành lưới lớn hơn, làm tròn khoảng cách hoặc chỉ công bố thống kê có ngưỡng số lượng tối thiểu.
3. Nhiều điểm đã jitter hoặc dữ liệu phụ trợ vẫn có thể giúp suy ra vị trí thật; jitter không thay thế đánh giá quyền riêng tư.

## 20. Ghi nhớ

- **Đặc trưng địa lý không chỉ là kinh độ và vĩ độ.** Khoảng cách, membership vùng, mật độ, láng giềng, catchment và quan hệ tiếp giáp thường gắn trực tiếp hơn với bài toán.
- **CRS và đơn vị quyết định tính đúng của phép đo.** Không đo Euclidean trực tiếp trên độ kinh/vĩ độ; chọn geodesic hoặc projected CRS phù hợp.
- **Khoảng cách đường chim bay khác đường đi và thời gian di chuyển.** Chọn phép đo theo hành vi cần mô tả.
- **Vùng và quan hệ lân cận phụ thuộc ranh giới, quy mô và thời gian.** Cần kiểm tra boundary effect, MAUP, centroid bias và hiệu lực bản đồ.
- **Tọa độ có sai số và độ chính xác không đồng nhất.** Lưu nguồn, geocode precision, missing và quy tắc xử lý.
- **Spatial autocorrelation ảnh hưởng cách đánh giá.** Random split có thể lạc quan; chọn spatial/time/group split theo mục tiêu tổng quát hóa.
- **Không để spatial lag hoặc thống kê vùng lấy nhãn test/tương lai.** Mọi feature phải có sẵn tại prediction time.
- **Vị trí có thể nhạy cảm.** Giảm độ chi tiết và chỉ sử dụng dữ liệu phù hợp mục đích, quyền truy cập và quyền riêng tư.
- Trong module **AI_MACHINE_LEARNING**, đặc trưng địa lý giúp mô hình biểu diễn bối cảnh và khả năng tiếp cận, nhưng chỉ có ích khi phép đo, nguồn dữ liệu, thời điểm và quy trình đánh giá được xác định rõ.
