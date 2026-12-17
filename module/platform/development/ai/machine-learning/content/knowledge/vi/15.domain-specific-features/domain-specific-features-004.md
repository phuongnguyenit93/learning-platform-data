# Biểu diễn ảnh bằng histogram màu, cạnh, HOG và đặc trưng cục bộ

Một mô hình học máy cổ điển thường nhận đầu vào là một vector số có kích thước cố định. Ảnh đầu vào lại là ma trận pixel nhiều chiều; nếu chỉ trải phẳng toàn bộ pixel, vector có thể rất lớn và nhạy với vị trí, ánh sáng, góc chụp hoặc thay đổi nhỏ trong ảnh. **Đặc trưng theo miền** (*domain-specific features*) giúp tóm tắt những tín hiệu có ý nghĩa của ảnh thành các vector gọn hơn, phù hợp với bài toán và dữ liệu đang xét.

Bài này trình bày bốn nhóm biểu diễn ảnh thường dùng:

- **Histogram màu:** tóm tắt phân bố màu.
- **Đặc trưng cạnh và gradient:** mô tả biên, hướng và cấu trúc hình học.
- **HOG (Histogram of Oriented Gradients):** tổng hợp hướng gradient theo các ô không gian.
- **Đặc trưng cục bộ:** phát hiện các điểm hoặc vùng nổi bật, mô tả cấu trúc quanh chúng và so khớp giữa ảnh.

Trong mô-đun **AI_MACHINE_LEARNING**, các biểu diễn này là ví dụ về xây dựng đặc trưng trước khi huấn luyện, so sánh mô hình học máy cổ điển, phân tích sai số và đánh giá khả năng khái quát hóa. Không có đặc trưng nào tốt nhất cho mọi ảnh: lựa chọn cần dựa vào nội dung, điều kiện chụp, mục tiêu dự đoán và cách đánh giá.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích thông tin mà histogram màu, cạnh, HOG và descriptor cục bộ giữ lại hoặc làm mất.
2. Tạo histogram màu đã chuẩn hóa bằng OpenCV.
3. Tính gradient, bản đồ cạnh và histogram hướng cạnh.
4. Cấu hình HOG và tính kích thước descriptor từ cửa sổ, block, cell và số bin.
5. Phân biệt keypoint với descriptor, SIFT với ORB và so khớp descriptor đúng metric.
6. Biến tập descriptor cục bộ có số lượng thay đổi thành vector cố định bằng Bag of Visual Words.
7. Kết hợp nhiều nhóm đặc trưng và đánh giá mô hình mà không làm rò rỉ thông tin giữa train và test.

## 1. Từ ảnh pixel tới vector đặc trưng

### 1.1. Ảnh là dữ liệu nhiều chiều

Ảnh màu có chiều cao \(H\), chiều rộng \(W\) và ba kênh màu. Có thể xem ảnh là tensor:

\[
I\in\mathbb{R}^{H\times W\times 3}.
\]

Ví dụ, ảnh RGB kích thước \(128\times128\) có \(128\times128\times3=49.152\) giá trị pixel. Nếu dùng trực tiếp toàn bộ pixel làm đầu vào, mô hình phải xử lý vector có hàng chục nghìn chiều, trong khi một tập dữ liệu nhỏ có thể không đủ mẫu để học ổn định.

Một phép trích xuất đặc trưng \(f\) chuyển ảnh thành vector:

\[
f(I)=[f_1(I),f_2(I),\ldots,f_d(I)]\in\mathbb{R}^{d}.
\]

Vector này thường có kích thước cố định \(d\), nên có thể đưa vào Logistic Regression, SVM, Random Forest hoặc mô hình cổ điển khác.

### 1.2. Đặc trưng là một giả định về tín hiệu quan trọng

| Nhóm đặc trưng | Tín hiệu giữ lại | Thông tin có thể bị mất |
| --- | --- | --- |
| Histogram màu | Tần suất các màu hoặc tổ hợp màu | Vị trí chính xác của màu trong ảnh |
| Cạnh/gradient | Biên, hướng thay đổi cường độ và cấu trúc | Màu sắc; một phần thông tin kết cấu mịn |
| HOG | Phân bố hướng gradient theo vùng không gian | Màu; vị trí pixel chính xác |
| Keypoint + descriptor | Mẫu cục bộ quanh các điểm nổi bật | Bố cục toàn ảnh nếu chỉ xét từng điểm riêng lẻ |

Một ảnh lá cây có thể được nhận dạng nhờ màu xanh và đường gân; ảnh biển báo có thể phụ thuộc vào biên và hình dạng; ảnh sản phẩm có thể có các góc, họa tiết cục bộ hữu ích khi góc nhìn thay đổi. Đặc trưng cần phản ánh dấu hiệu mà bài toán thực sự cần phân biệt.

### 1.3. Tiền xử lý nhất quán

Trước khi trích xuất, cần quy định:

- Kích thước ảnh và cách resize/crop.
- Không gian màu (BGR, RGB, HSV hoặc grayscale).
- Kiểu dữ liệu và dải giá trị pixel.
- Xử lý ảnh lỗi, ảnh thiếu hoặc ảnh có kênh alpha.
- Quy tắc chuẩn hóa và thứ tự nối các khối đặc trưng.

OpenCV đọc ảnh màu bằng thứ tự kênh **BGR**, trong khi nhiều thư viện hiển thị và mô hình khác thường dùng RGB. Nếu chuyển đổi sai, histogram màu sẽ mô tả sai kênh. Đừng chuyển đổi màu nhiều lần mà không ghi rõ trạng thái hiện tại.

~~~python
import cv2
import numpy as np

def read_bgr(path):
    image = cv2.imread(path, cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(f"Không đọc được ảnh: {path}")
    return image

def to_gray(image_bgr):
    return cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
~~~

## 2. Histogram màu

### 2.1. Ý tưởng

Histogram đếm số pixel rơi vào từng khoảng (*bin*) của một kênh hoặc tổ hợp kênh. Với một kênh cường độ có \(B\) bin:

\[
h_b=\#\{(x,y): I(x,y)\text{ thuộc bin }b\}.
\]

Histogram chuẩn hóa có thể biểu diễn tỷ lệ pixel:

\[
\tilde h_b=\frac{h_b}{\sum_j h_j}.
\]

Tổng các bin của histogram L1-normalized bằng 1 (nếu ảnh có pixel hợp lệ). Vì vậy, có thể so sánh phân bố màu của ảnh có kích thước khác nhau mà không bị chi phối trực tiếp bởi tổng số pixel.

### 2.2. Chọn không gian màu

- **RGB/BGR:** dễ hiểu và trực tiếp từ ảnh, nhưng các kênh có thể thay đổi cùng nhau khi ánh sáng đổi.
- **HSV:** tách Hue (sắc màu), Saturation (độ bão hòa) và Value (độ sáng). Histogram Hue–Saturation thường hữu ích khi màu sắc quan trọng và muốn giảm ảnh hưởng của cường độ sáng.
- **Lab:** tách tương đối thành phần sáng \(L\) khỏi hai trục màu \(a,b\); có thể phù hợp với một số bài toán so sánh màu.

HSV không làm histogram bất biến hoàn toàn với ánh sáng. Hue thiếu ổn định khi saturation rất thấp; vùng tối hoặc gần xám có thể tạo giá trị Hue kém ý nghĩa. Nếu bài toán phụ thuộc mạnh vào độ sáng, không nên bỏ kênh Value mà không kiểm chứng.

### 2.3. Ví dụ: histogram Hue–Saturation

Trong OpenCV với ảnh 8-bit, Hue có dải 0–179 và Saturation có dải 0–255. Dùng 16 bin Hue và 8 bin Saturation tạo vector \(16\times8=128\) chiều.

~~~python
import cv2
import numpy as np

def hsv_histogram(image_bgr, hue_bins=16, saturation_bins=8):
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist(
        [hsv],
        channels=[0, 1],
        mask=None,
        histSize=[hue_bins, saturation_bins],
        ranges=[0, 180, 0, 256],
    )
    hist = cv2.normalize(hist, hist, norm_type=cv2.NORM_L1)
    return hist.reshape(-1).astype(np.float32)

image = read_bgr("sample.jpg")
color_feature = hsv_histogram(image)
print(color_feature.shape)  # (128,)
print(color_feature.sum())  # xấp xỉ 1
~~~

`cv2.calcHist` trả về histogram theo các bin đã khai báo. `cv2.normalize(..., NORM_L1)` chuẩn hóa tổng trị tuyệt đối bằng 1. Kết quả được trải phẳng thành vector một chiều để ghép với đặc trưng khác.

### 2.4. Histogram toàn ảnh và histogram theo vùng

Histogram toàn ảnh không lưu vị trí. Hai ảnh có cùng số pixel đỏ và xanh nhưng bố trí hai màu ở hai nửa khác nhau có thể có histogram giống hệt nhau.

Có thể giữ lại một phần thông tin không gian bằng cách chia ảnh thành lưới, tính histogram cho từng ô rồi nối lại (*spatial histograms* hoặc một dạng spatial pyramid đơn giản). Ví dụ chia ảnh thành lưới \(2\times2\), mỗi ô có 128 bin thì vector có:

\[
4\times128=512\text{ chiều}.
\]

Lưới càng mịn càng giữ nhiều vị trí, nhưng cũng nhạy hơn với dịch chuyển, crop và thay đổi căn chỉnh. Chọn độ phân giải không gian theo mức ổn định của ảnh trong dữ liệu thực.

### 2.5. So sánh histogram

Sau khi chuẩn hóa, có thể dùng khoảng cách hoặc độ tương đồng như:

- Histogram intersection.
- Chi-square distance.
- Bhattacharyya distance.
- Hellinger distance.

Ví dụ OpenCV hỗ trợ:

~~~python
hist_a = hsv_histogram(read_bgr("image_a.jpg"))
hist_b = hsv_histogram(read_bgr("image_b.jpg"))

distance = cv2.compareHist(
    hist_a.reshape(-1, 1),
    hist_b.reshape(-1, 1),
    cv2.HISTCMP_BHATTACHARYYA,
)
print("Bhattacharyya distance:", distance)
~~~

Khoảng cách nhỏ thường biểu thị hai histogram gần nhau hơn theo metric đã chọn. Histogram gần nhau **không đồng nghĩa hai ảnh có cùng vật thể hoặc bố cục**; cần xem kết quả trong ngữ cảnh bài toán.

## 3. Đặc trưng cạnh và gradient

### 3.1. Gradient mô tả mức thay đổi cường độ

Với ảnh grayscale \(I(x,y)\), gradient là vector:

\[
\nabla I(x,y)=
\begin{bmatrix}
G_x(x,y)\\G_y(x,y)
\end{bmatrix},
\]

trong đó \(G_x\) và \(G_y\) là đạo hàm theo chiều ngang và dọc. Độ lớn và hướng:

\[
M(x,y)=\sqrt{G_x^2+G_y^2},
\qquad
\theta(x,y)=\operatorname{atan2}(G_y,G_x).
\]

Độ lớn lớn thường xuất hiện tại vùng cường độ thay đổi nhanh, chẳng hạn biên của vật thể. Hướng gradient cho biết hướng thay đổi sáng/tối; hướng cạnh hình học thường vuông góc với hướng gradient.

### 3.2. Sobel và Canny

- **Sobel:** xấp xỉ đạo hàm theo hai hướng bằng các kernel tích chập; có thể giữ độ lớn/hướng gradient.
- **Canny:** quy trình phát hiện cạnh gồm làm trơn, tính gradient, non-maximum suppression và hysteresis thresholding để tạo bản đồ cạnh mảnh hơn.

Canny cần hai ngưỡng thấp/cao. Ngưỡng quá thấp có thể giữ nhiều cạnh nhiễu; ngưỡng quá cao có thể bỏ mất biên yếu. Cần chọn ngưỡng theo độ phân giải, nhiễu và độ tương phản của ảnh.

~~~python
import cv2
import numpy as np

def edge_features(image_bgr, bins=18):
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 1.0)

    edges = cv2.Canny(gray, threshold1=80, threshold2=160)
    edge_density = np.count_nonzero(edges) / edges.size

    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    magnitude, angle = cv2.cartToPolar(
        gx,
        gy,
        angleInDegrees=True,
    )

    # Dùng hướng không dấu trong [0, 180) và trọng số là độ lớn gradient.
    unsigned_angle = angle % 180.0
    orientation_hist, _ = np.histogram(
        unsigned_angle,
        bins=bins,
        range=(0.0, 180.0),
        weights=magnitude,
    )
    orientation_hist = orientation_hist.astype(np.float32)
    total = orientation_hist.sum()
    if total > 0:
        orientation_hist /= total

    return np.concatenate([
        np.array([edge_density], dtype=np.float32),
        orientation_hist,
    ])

edge_feature = edge_features(image)
print(edge_feature.shape)  # (19,) nếu bins=18
~~~

Vector ví dụ gồm một giá trị mật độ cạnh và 18 bin hướng gradient. Mật độ cạnh là tỷ lệ pixel được Canny đánh dấu; histogram hướng có trọng số theo độ lớn gradient và được chuẩn hóa riêng.

### 3.3. Đặc trưng cạnh theo vùng

Nếu chỉ tính histogram hướng trên toàn ảnh, vị trí cạnh vẫn bị mất. Có thể chia ảnh thành các vùng, tính mật độ cạnh/histogram hướng cho mỗi vùng rồi nối các vector. Ví dụ lưới \(2\times2\), mỗi ô có 19 giá trị sẽ tạo vector \(4\times19=76\) chiều.

Đặc trưng theo vùng giữ được bố cục thô, nhưng cần căn chỉnh ảnh tương đối ổn định. Nếu vật thể di chuyển nhiều trong khung hình, lưới cố định có thể khiến cùng vật thể rơi vào các ô khác nhau.

### 3.4. Giới hạn của đặc trưng cạnh

- Ảnh nhiều họa tiết có thể tạo rất nhiều cạnh dù vật thể không phức tạp.
- Bóng, phản chiếu và nhiễu cảm biến cũng tạo gradient.
- Cạnh không mô tả trực tiếp màu và ý nghĩa ngữ nghĩa.
- Thay đổi độ phân giải hoặc ngưỡng Canny có thể làm mật độ cạnh đổi mạnh.

Vì vậy, cạnh phù hợp hơn khi đường bao, hình dạng hoặc cấu trúc biên mang thông tin phân biệt; không nên coi số lượng cạnh là đại diện chung cho độ phức tạp của vật thể.

## 4. HOG — Histogram of Oriented Gradients

### 4.1. Ý tưởng

HOG mô tả hình dạng cục bộ bằng cách thống kê hướng gradient trong các ô không gian. Một quy trình điển hình:

1. Chuyển ảnh sang grayscale và resize về cửa sổ kích thước cố định.
2. Tính gradient theo hai chiều.
3. Chia ảnh thành các **cell** (ô nhỏ), ví dụ \(8\times8\) pixel.
4. Trong mỗi cell, bỏ phiếu vào các bin hướng gradient; độ lớn gradient thường làm trọng số.
5. Ghép nhiều cell thành **block** và chuẩn hóa block để giảm ảnh hưởng của thay đổi tương phản cục bộ.
6. Nối các vector block thành descriptor HOG.

HOG thường dùng hướng không dấu trong khoảng \(0^\circ\) đến \(180^\circ\), vì biên có thể tạo gradient ngược chiều nhưng cùng định hướng hình học. Một cấu hình phổ biến có 9 bin hướng cho mỗi cell.

### 4.2. Cell, block và chuẩn hóa

Giả sử:

- Cửa sổ ảnh: \(64\times128\) pixel.
- Cell: \(8\times8\) pixel.
- Block: \(2\times2\) cell.
- Block stride: \(1\times1\) cell, tương đương \(8\times8\) pixel.
- Số bin hướng: 9.

Mỗi cell có 9 giá trị. Mỗi block có \(2\times2\times9=36\) giá trị trước chuẩn hóa. Block trượt chồng lấp giúp descriptor có tính ổn định hơn trước thay đổi tương phản cục bộ.

Một cách chuẩn hóa thường gặp là L2-Hys: chuẩn hóa L2, cắt các thành phần quá lớn theo ngưỡng rồi chuẩn hóa L2 lần nữa. Thao tác này làm giảm ảnh hưởng của một vài gradient có độ lớn vượt trội.

### 4.3. Tính kích thước descriptor HOG

Với cửa sổ \(64\times128\), cell \(8\times8\), block \(16\times16\) và stride \(8\times8\):

- Số cell theo chiều ngang: \(64/8=8\).
- Số cell theo chiều dọc: \(128/8=16\).
- Số block ngang: \((64-16)/8+1=7\).
- Số block dọc: \((128-16)/8+1=15\).
- Mỗi block chứa \(2\times2\times9=36\) giá trị.

Tổng số chiều:

\[
7\times15\times36=\boxed{3780}.
\]

Kích thước descriptor phụ thuộc cửa sổ, cell, block, stride và số bin. Khi đổi bất kỳ tham số nào, cần tính lại số chiều và dùng cùng cấu hình ở train lẫn inference.

### 4.4. Ví dụ HOG bằng OpenCV

~~~python
import cv2
import numpy as np

def create_hog():
    return cv2.HOGDescriptor(
        _winSize=(64, 128),
        _blockSize=(16, 16),
        _blockStride=(8, 8),
        _cellSize=(8, 8),
        _nbins=9,
    )

hog = create_hog()

def hog_features(image_bgr, hog_descriptor):
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(
        gray,
        (64, 128),
        interpolation=cv2.INTER_AREA,
    )
    descriptor = hog_descriptor.compute(resized)
    return descriptor.reshape(-1).astype(np.float32)

hog_feature = hog_features(image, hog)
print(hog_feature.shape)  # (3780,)
~~~

HOG cần kích thước cửa sổ phù hợp với cấu hình descriptor. Resize trực tiếp có thể làm méo tỷ lệ vật thể; với ảnh có tỷ lệ khác nhau, cân nhắc giữ tỷ lệ rồi padding hoặc crop theo quy tắc nhất quán. Quyết định này có ảnh hưởng đến hình dạng nên cần được kiểm chứng.

### 4.5. Khi HOG phù hợp?

HOG hữu ích khi hình dạng và cấu trúc gradient là tín hiệu quan trọng, chẳng hạn nhận diện người đi bộ, hình dạng vật thể hoặc một số loại ký tự. HOG bỏ thông tin màu và nhạy với căn chỉnh không gian; nó không tự giải quyết thay đổi góc nhìn lớn, che khuất mạnh hoặc biến dạng phi tuyến.

## 5. Đặc trưng cục bộ: keypoint và descriptor

### 5.1. Hai khái niệm khác nhau

**Keypoint** là vị trí hoặc vùng nổi bật trong ảnh, thường có thông tin như tọa độ, kích thước, hướng và mức đáp ứng. **Descriptor** là vector mô tả vùng lân cận quanh keypoint để so sánh với vùng khác.

Một ảnh có thể có 0, vài chục hoặc hàng nghìn keypoint. Vì số lượng thay đổi theo nội dung và thuật toán, tập descriptor của mỗi ảnh thường có kích thước:

\[
D(I)\in\mathbb{R}^{m_I\times d},
\]

trong đó \(m_I\) là số keypoint phát hiện được ở ảnh \(I\), còn \(d\) là số chiều descriptor của thuật toán. \(m_I\) không cố định.

### 5.2. SIFT

SIFT (*Scale-Invariant Feature Transform*) thường gồm các ý chính:

- Tìm cực trị trong không gian tỷ lệ bằng Difference of Gaussians.
- Lọc các điểm không ổn định hoặc tương phản quá thấp.
- Gán hướng chủ đạo cho keypoint để tăng khả năng chịu xoay.
- Mô tả phân bố gradient quanh điểm thành descriptor 128 chiều dạng số thực.

SIFT được thiết kế để tương đối bền vững với thay đổi tỷ lệ và xoay, đồng thời chịu được một số thay đổi ánh sáng/góc nhìn vừa phải. Nó vẫn có thể thất bại khi ảnh quá mờ, quá ít kết cấu, che khuất hoặc góc nhìn thay đổi mạnh.

### 5.3. ORB

ORB kết hợp phát hiện điểm FAST với mô tả BRIEF đã điều chỉnh hướng (*oriented FAST and rotated BRIEF*). Descriptor ORB là nhị phân; trong OpenCV, mỗi descriptor thường có 32 byte (256 bit). ORB thường nhanh và tiết kiệm bộ nhớ, phù hợp khi cần xử lý nhẹ.

Do descriptor khác kiểu:

- SIFT dạng số thực: thường so khớp bằng khoảng cách Euclid, ví dụ `NORM_L2`.
- ORB dạng bit nhị phân: thường so khớp bằng Hamming distance, ví dụ `NORM_HAMMING`.

Không dùng cùng một metric cho mọi loại descriptor. Metric sai sẽ làm thứ hạng cặp khớp mất ý nghĩa.

### 5.4. Trích xuất SIFT và ORB

~~~python
import cv2

def sift_descriptors(image_bgr, max_features=500):
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    detector = cv2.SIFT_create(nfeatures=max_features)
    keypoints, descriptors = detector.detectAndCompute(gray, None)
    return keypoints, descriptors

def orb_descriptors(image_bgr, max_features=500):
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    detector = cv2.ORB_create(nfeatures=max_features)
    keypoints, descriptors = detector.detectAndCompute(gray, None)
    return keypoints, descriptors

keypoints, sift_desc = sift_descriptors(image)
print("SIFT keypoints:", len(keypoints))
print("SIFT descriptor shape:",
      None if sift_desc is None else sift_desc.shape)

orb_keypoints, orb_desc = orb_descriptors(image)
print("ORB keypoints:", len(orb_keypoints))
print("ORB descriptor shape:",
      None if orb_desc is None else orb_desc.shape)
~~~

Nếu không tìm được keypoint, `descriptors` có thể là `None`. Code downstream phải xử lý trường hợp đó, không giả định mọi ảnh đều có descriptor.

### 5.5. So khớp descriptor giữa hai ảnh

Với SIFT, có thể dùng BFMatcher và kiểm tra tỷ lệ giữa hai láng giềng gần nhất (*Lowe ratio test*):

~~~python
import cv2

def match_sift(desc_a, desc_b, ratio=0.75):
    if desc_a is None or desc_b is None:
        return []

    matcher = cv2.BFMatcher(cv2.NORM_L2)
    pairs = matcher.knnMatch(desc_a, desc_b, k=2)

    good = []
    for pair in pairs:
        if len(pair) < 2:
            continue
        first, second = pair
        if first.distance < ratio * second.distance:
            good.append(first)
    return good
~~~

Tỷ lệ kiểm tra loại bớt những khớp có hai ứng viên gần nhau tương tự, nhưng ngưỡng 0,75 chỉ là giá trị minh họa. Cần kiểm chứng trên dữ liệu và có thể kết hợp kiểm tra hình học như RANSAC khi cần xác nhận các điểm khớp có quan hệ không gian nhất quán.

Với ORB, dùng Hamming:

~~~python
def match_orb(desc_a, desc_b, ratio=0.80):
    if desc_a is None or desc_b is None:
        return []

    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    pairs = matcher.knnMatch(desc_a, desc_b, k=2)

    good = []
    for pair in pairs:
        if len(pair) < 2:
            continue
        first, second = pair
        if first.distance < ratio * second.distance:
            good.append(first)
    return good
~~~

Số lượng khớp tốt có thể dùng như tín hiệu tương đồng cho bài toán so khớp ảnh, nhưng phụ thuộc số keypoint, chất lượng ảnh và ngưỡng. Nếu cần phân loại nhiều ảnh bằng mô hình nhận vector cố định, ta cần một cách tổng hợp descriptor cục bộ.

## 6. Từ descriptor cục bộ tới vector cố định: Bag of Visual Words

### 6.1. Vì sao cần tổng hợp?

Mỗi ảnh có số descriptor \(m_I\) khác nhau. Không thể xếp trực tiếp các ma trận descriptor có số hàng khác nhau thành một ma trận đặc trưng chuẩn cho Logistic Regression hoặc SVM.

**Bag of Visual Words (BoVW)** tạo một từ điển trực quan (*visual vocabulary*) từ các descriptor của tập train:

1. Trích xuất descriptor cục bộ từ các ảnh train.
2. Gom cụm descriptor thành \(K\) cụm, ví dụ bằng K-Means.
3. Mỗi tâm cụm là một visual word.
4. Gán mỗi descriptor về visual word gần nhất.
5. Đếm số lần xuất hiện của từng visual word trong ảnh.
6. Chuẩn hóa histogram \(K\) chiều.

Kết quả là mỗi ảnh được biểu diễn bằng vector có **cùng \(K\) chiều**, bất kể ảnh có bao nhiêu keypoint.

### 6.2. Công thức histogram BoVW

Gọi \(c_k\) là tâm visual word thứ \(k\), \(d_j\) là descriptor cục bộ thứ \(j\). Gán:

\[
a(d_j)=\arg\min_{k\in\{1,\ldots,K\}}\|d_j-c_k\|_2.
\]

Histogram:

\[
h_k(I)=\sum_{j=1}^{m_I}\mathbf{1}[a(d_j)=k].
\]

Sau đó có thể L1-normalize:

\[
\tilde h_k(I)=\frac{h_k(I)}{\sum_l h_l(I)}.
\]

Ảnh không có descriptor được biểu diễn bằng vector 0. BoVW bỏ thứ tự keypoint và phần lớn quan hệ hình học giữa chúng; nó giữ lại tần suất các mẫu cục bộ.

### 6.3. Học visual vocabulary chỉ từ train

Đây là điểm quan trọng để tránh leakage. Không được gom cụm descriptor từ toàn bộ ảnh rồi mới chia train/test. Khi đó, test đã ảnh hưởng tới từ điển mà mô hình dùng để học.

~~~python
import cv2
import numpy as np
from sklearn.cluster import MiniBatchKMeans

def collect_sift_descriptors(images, max_per_image=300):
    detector = cv2.SIFT_create(nfeatures=max_per_image)
    chunks = []

    for image_bgr in images:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        _, descriptors = detector.detectAndCompute(gray, None)
        if descriptors is not None and len(descriptors) > 0:
            chunks.append(descriptors[:max_per_image])

    if not chunks:
        raise ValueError("Không tìm thấy SIFT descriptor trong train")
    return np.vstack(chunks).astype(np.float32)

def fit_visual_vocabulary(train_images, n_words=64):
    train_descriptors = collect_sift_descriptors(train_images)
    if len(train_descriptors) < n_words:
        raise ValueError(
            "Số descriptor train phải ít nhất bằng số visual words"
        )

    vocabulary = MiniBatchKMeans(
        n_clusters=n_words,
        random_state=42,
        batch_size=1024,
        n_init=3,
    )
    vocabulary.fit(train_descriptors)
    return vocabulary

def bovw_histogram(image_bgr, vocabulary):
    _, descriptors = sift_descriptors(image_bgr)
    n_words = vocabulary.n_clusters
    if descriptors is None or len(descriptors) == 0:
        return np.zeros(n_words, dtype=np.float32)

    words = vocabulary.predict(descriptors.astype(np.float32))
    hist = np.bincount(words, minlength=n_words).astype(np.float32)
    total = hist.sum()
    if total > 0:
        hist /= total
    return hist
~~~

Hàm trên fit từ điển chỉ trên `train_images`; khi trích xuất vector cho validation/test/inference, chỉ gọi `vocabulary.predict` để gán descriptor vào từ đã học. Số visual words \(K\) là siêu tham số, cần chọn bằng validation. Tăng \(K\) làm vector giàu chi tiết hơn nhưng có thể khiến nhiều bin thưa và tăng nguy cơ quá khớp.

### 6.4. Khi nào BoVW hữu ích?

BoVW phù hợp khi ảnh có các mẫu cục bộ lặp lại, ví dụ họa tiết, bề mặt, một số đối tượng hoặc cảnh. Nó tạo vector cố định cho mô hình cổ điển. Tuy nhiên, BoVW cơ bản bỏ quan hệ không gian; có thể bổ sung spatial pyramid bằng cách lập histogram riêng cho từng vùng rồi nối lại.

Các phương pháp nâng cao như VLAD hoặc Fisher Vector cũng tổng hợp descriptor cục bộ, nhưng có cấu trúc và chi phí tính toán khác. Với bài học này, BoVW là cách tiếp cận đủ trực quan để hiểu quá trình từ keypoint đến vector cố định.

## 7. Kết hợp các nhóm đặc trưng

### 7.1. Ghép vector theo khối

Có thể kết hợp histogram màu, cạnh, HOG và BoVW:

\[
f(I)=
[f_{\text{color}}(I);
 f_{\text{edge}}(I);
 f_{\text{HOG}}(I);
 f_{\text{BoVW}}(I)].
\]

Với cấu hình ở các ví dụ:

| Khối | Số chiều |
| --- | ---: |
| Histogram HSV H–S (16 × 8 bin) | 128 |
| Mật độ cạnh + 18 bin hướng | 19 |
| HOG cửa sổ 64 × 128 | 3.780 |
| BoVW với 64 visual words | 64 |
| **Tổng** | **3.991** |

Tổng chiều cố định chỉ đúng khi cấu hình trích xuất và từ điển BoVW được giữ nguyên. Nếu đổi số bin, HOG window hoặc vocabulary size, kích thước vector thay đổi.

### 7.2. Chuẩn hóa từng khối

Các khối có thang đo và số chiều khác nhau. Nếu nối thô, khối HOG nhiều chiều có thể chi phối khoảng cách hoặc mô hình tuyến tính. Có thể chuẩn hóa từng khối trước khi nối:

- Histogram màu: L1 hoặc L2 normalization.
- Histogram hướng cạnh: L1/L2 normalization; giữ mật độ cạnh như một thành phần riêng.
- HOG: descriptor đã có chuẩn hóa block, có thể chuẩn hóa vector thêm nếu phù hợp.
- BoVW: L1/L2 normalization.

Sau khi nối, có thể dùng `StandardScaler` hoặc một bộ phân loại phù hợp. Các thống kê scaler phải được fit trên train và lưu trong pipeline.

~~~python
import numpy as np
import cv2

def l2_normalize(vector, eps=1e-12):
    vector = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = np.linalg.norm(vector)
    return vector / max(norm, eps)

def extract_global_features(image_bgr, hog_descriptor, vocabulary=None):
    color = hsv_histogram(image_bgr)
    edge = edge_features(image_bgr)
    hog_vector = hog_features(image_bgr, hog_descriptor)

    blocks = [
        l2_normalize(color),
        l2_normalize(edge),
        l2_normalize(hog_vector),
    ]

    if vocabulary is not None:
        bow = bovw_histogram(image_bgr, vocabulary)
        blocks.append(l2_normalize(bow))

    return np.concatenate(blocks).astype(np.float32)

hog = create_hog()
feature = extract_global_features(image, hog)
print(feature.shape)  # (3927,) nếu chưa ghép BoVW
~~~

Khi chưa truyền vocabulary, vector có \(128+19+3780=3927\) chiều. Nếu thêm BoVW 64 chiều, vector có 3.991 chiều. Chuẩn hóa từng khối về L2 norm 1 là một lựa chọn khởi đầu; trọng số tương đối giữa các khối nên được chọn bằng validation hoặc kiến thức miền, không tùy tiện điều chỉnh theo test.

### 7.3. Đánh giá đóng góp của từng khối

Thực hiện **ablation study**: huấn luyện và đánh giá các cấu hình:

1. Chỉ histogram màu.
2. Chỉ HOG.
3. Chỉ cạnh.
4. Chỉ BoVW.
5. Màu + HOG.
6. Tất cả các khối.

Giữ nguyên cách chia dữ liệu, mô hình và quy trình chọn siêu tham số khi so sánh. Nếu thêm đặc trưng làm kết quả validation/test giảm, có thể khối đó chứa nhiễu, trùng lặp thông tin hoặc cần cách chuẩn hóa/siêu tham số khác.

## 8. Huấn luyện mô hình từ đặc trưng ảnh

### 8.1. Chia dữ liệu trước khi học từ điển hoặc scaler

Ảnh có thể đến từ cùng một video, cùng sản phẩm, cùng bệnh nhân, cùng camera hoặc cùng phiên chụp. Các ảnh gần trùng lặp không nên xuất hiện ở cả train và test nếu mục tiêu là đánh giá trên đối tượng/phiên mới. Khi đó, dùng chia theo nhóm thay vì chia ngẫu nhiên từng ảnh.

~~~python
import numpy as np
from sklearn.model_selection import GroupShuffleSplit

# images: danh sách ảnh BGR; labels: nhãn; groups: mã sản phẩm/phiên chụp/video.
splitter = GroupShuffleSplit(
    n_splits=1,
    test_size=0.20,
    random_state=42,
)
train_idx, test_idx = next(
    splitter.split(np.zeros(len(labels)), labels, groups=groups)
)

train_images = [images[i] for i in train_idx]
test_images = [images[i] for i in test_idx]
y_train = np.asarray(labels)[train_idx]
y_test = np.asarray(labels)[test_idx]
~~~

Nếu các ảnh độc lập và mục tiêu triển khai là ảnh mới cùng phân phối, stratified split có thể phù hợp hơn. Cách chia phải mô phỏng đúng môi trường triển khai; không có một chiến lược đúng cho mọi tập ảnh.

### 8.2. Fit BoVW trên train và trích xuất vector

~~~python
# Từ điển chỉ học từ ảnh train, không dùng test.
vocabulary = fit_visual_vocabulary(train_images, n_words=64)
hog = create_hog()

X_train = np.vstack([
    extract_global_features(img, hog, vocabulary)
    for img in train_images
])
X_test = np.vstack([
    extract_global_features(img, hog, vocabulary)
    for img in test_images
])

print("X_train:", X_train.shape)
print("X_test:", X_test.shape)
~~~

Trong ví dụ này, cùng một `vocabulary` và cùng cấu hình HOG được dùng để trích xuất cả train và test. Nếu cần chọn số bin, kích thước HOG, số visual words hoặc trọng số khối, hãy chọn bằng train/validation hoặc cross-validation, không dùng test cuối để quyết định.

### 8.3. Huấn luyện SVM trên vector đặc trưng

~~~python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

classifier = Pipeline([
    ("scale", StandardScaler()),
    ("svm", SVC(kernel="linear", C=1.0)),
])

classifier.fit(X_train, y_train)
prediction = classifier.predict(X_test)

print(confusion_matrix(y_test, prediction))
print(classification_report(y_test, prediction, zero_division=0))
print("Accuracy:", accuracy_score(y_test, prediction))
~~~

`StandardScaler` được fit bên trong pipeline nên chỉ học thống kê từ `X_train`. Trong quy trình tìm siêu tham số/cross-validation, nên đưa **toàn bộ quy trình trích xuất và phân loại** vào cách đánh giá tương ứng; đặc biệt, vocabulary BoVW phải được fit lại bên trong từng fold train nếu fold validation được dùng để ước lượng hiệu năng không thiên lệch.

Đoạn code trên giả định các ảnh đã được chia đúng và các vector đặc trưng đã trích xuất bằng vocabulary fit từ train. Với dữ liệu nhỏ, cần xem số mẫu mỗi lớp và dùng metric phù hợp thay vì chỉ nhìn accuracy.

## 9. Chọn đặc trưng theo bài toán

| Bài toán/đặc điểm ảnh | Nhóm đặc trưng có thể thử | Cần lưu ý |
| --- | --- | --- |
| Phân loại vật liệu hoặc màu bề mặt | Histogram màu, histogram theo vùng | Cân bằng trắng, ánh sáng và nền |
| Nhận diện hình dạng hoặc biên | Cạnh, HOG | Tỷ lệ ảnh, căn chỉnh, nhiễu |
| Nhận diện người/vật thể có hình dạng tương đối ổn định | HOG + bộ phân loại tuyến tính | Che khuất, scale và góc nhìn |
| So khớp hai ảnh cùng vật thể | SIFT hoặc ORB + matching | Keypoint ít, ảnh mờ, biến dạng phối cảnh |
| Phân loại cảnh/họa tiết bằng mô hình cổ điển | BoVW từ SIFT hoặc ORB | Vocabulary, mất bố cục và dữ liệu train đủ đa dạng |

Đây là điểm xuất phát để thiết kế thí nghiệm, không phải quy tắc cứng. Một bài toán có thể cần kết hợp nhiều khối hoặc một mô hình học biểu diễn tự động; cần so sánh trên cùng bộ đánh giá.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Nhầm BGR với RGB | Histogram màu sai kênh | Ghi rõ không gian màu và chuyển đổi đúng một lần |
| Không chuẩn hóa histogram | Ảnh lớn có tổng đếm lớn hơn | Dùng L1/L2 normalization phù hợp |
| Histogram toàn ảnh cho bài toán cần bố cục | Hai ảnh khác bố trí có thể có histogram giống nhau | Thử histogram theo vùng/spatial pyramid |
| Dùng Hue ở vùng gần xám như tín hiệu đáng tin | Hue không ổn định khi saturation thấp | Kiểm tra saturation, cân nhắc thêm Value hoặc Lab |
| Ngưỡng Canny không phù hợp | Nhiễu cạnh hoặc bỏ biên | Tinh chỉnh trên validation và cố định khi inference |
| Resize HOG làm méo vật thể | Descriptor thay đổi hình dạng | Giữ tỷ lệ, padding/crop nhất quán |
| So SIFT bằng Hamming hoặc ORB bằng L2 | Metric không phù hợp kiểu descriptor | SIFT thường L2; ORB thường Hamming |
| Coi số keypoint là cố định | Vector ảnh khác kích thước | Dùng BoVW hoặc cách tổng hợp cố định |
| Fit visual vocabulary trên cả train và test | Leakage từ test vào biểu diễn | Fit vocabulary chỉ trên train/fold train |
| Ảnh gần trùng lặp ở cả train và test | Điểm đánh giá quá lạc quan | Chia theo sản phẩm, đối tượng, video hoặc phiên chụp |
| Ghép khối mà không cân nhắc thang đo | Một khối lấn át các khối khác | Chuẩn hóa theo khối và kiểm tra ablation |

## 11. Bài tập tự luyện

Hãy tự giải trước khi xem gợi ý tự đối chiếu.

### Bài 1 — Histogram màu

Một ảnh được mô tả bằng histogram Hue–Saturation với 16 bin Hue và 8 bin Saturation.

a. Vector histogram có bao nhiêu chiều?

b. Vì sao cần chuẩn hóa histogram khi so sánh ảnh khác kích thước?

c. Nêu một hạn chế của histogram toàn ảnh và cách bổ sung thông tin vị trí.

### Bài 2 — Cạnh và gradient

Một ảnh grayscale có kích thước \(200\times100\). Bản đồ Canny đánh dấu 2.000 pixel là cạnh.

a. Tính mật độ cạnh.

b. Nếu tăng ngưỡng Canny và số pixel cạnh giảm còn 1.000, mật độ mới là bao nhiêu?

c. Vì sao không thể kết luận ảnh thứ hai ít cấu trúc hơn chỉ từ mật độ cạnh?

### Bài 3 — Kích thước HOG

HOG dùng cửa sổ \(64\times128\), cell \(8\times8\), block \(16\times16\), stride \(8\times8\), 9 bin hướng.

a. Có bao nhiêu cell theo ngang và dọc?

b. Có bao nhiêu block theo ngang và dọc?

c. Tính tổng số chiều descriptor.

### Bài 4 — Chọn metric cho descriptor cục bộ

Một ảnh được trích xuất SIFT descriptor 128 chiều dạng float và ORB descriptor 32 byte.

a. Dùng metric nào để so SIFT?

b. Dùng metric nào để so ORB?

c. Vì sao số descriptor giữa hai ảnh không nhất thiết bằng nhau?

### Bài 5 — Bag of Visual Words

Một vocabulary có 64 visual words. Một ảnh có 120 descriptor SIFT, được gán lần lượt vào các visual word.

a. Histogram BoVW có bao nhiêu chiều?

b. Tổng số đếm trước chuẩn hóa bằng bao nhiêu?

c. Vì sao vocabulary phải được fit chỉ từ train?

### Bài 6 — Thiết kế thí nghiệm

Một tập ảnh sản phẩm có nhiều góc chụp của cùng một mã sản phẩm. Mục tiêu là dự đoán nhãn cho sản phẩm chưa từng thấy.

a. Vì sao chia ngẫu nhiên từng ảnh có thể làm kết quả quá lạc quan?

b. Nên chia train/test theo đơn vị nào?

c. Đề xuất một ablation study để so sánh màu, HOG và BoVW.

### Gợi ý tự đối chiếu

**Bài 1.** a. \(16\times8=128\) chiều. b. Chuẩn hóa loại ảnh hưởng trực tiếp của tổng số pixel, giúp so phân bố thay vì so tổng đếm. c. Histogram toàn ảnh mất vị trí; có thể chia lưới và nối histogram từng vùng.

**Bài 2.** a. Tổng pixel \(200\times100=20.000\); mật độ \(2.000/20.000=0{,}10=10\%\). b. \(1.000/20.000=5\%\). c. Ngưỡng cao có thể loại cả cạnh yếu; mật độ còn phụ thuộc nhiễu, ánh sáng, độ phân giải và tham số Canny.

**Bài 3.** a. 8 cell ngang, 16 cell dọc. b. 7 block ngang và 15 block dọc. c. Mỗi block \(2\times2\times9=36\) giá trị; tổng \(7\times15\times36=3.780\) chiều.

**Bài 4.** a. SIFT thường dùng khoảng cách Euclid/L2. b. ORB dùng Hamming distance vì descriptor nhị phân. c. Ảnh có kết cấu khác nhau và bộ phát hiện tìm được số keypoint khác nhau; vì vậy số hàng descriptor thay đổi.

**Bài 5.** a. 64 chiều. b. Tổng đếm bằng 120 nếu mọi descriptor được gán đúng một visual word. c. Nếu dùng descriptor test để tạo vocabulary, test đã ảnh hưởng biểu diễn; kết quả đánh giá không còn độc lập với bước học đặc trưng.

**Bài 6.** a. Các góc chụp của cùng sản phẩm có thể gần trùng lặp; mô hình đã thấy sản phẩm trong train nên test không phản ánh sản phẩm mới. b. Chia theo mã sản phẩm, bảo đảm mã không xuất hiện ở cả hai tập. c. Giữ cùng split và bộ phân loại; so màu-only, HOG-only, BoVW-only, màu+HOG và kết hợp tất cả, chọn cấu hình bằng validation rồi báo cáo một lần trên test.

## Tổng kết

Histogram màu tóm tắt phân bố màu; cạnh và gradient mô tả biên/hướng thay đổi cường độ; HOG tổng hợp hướng gradient theo cell và block; SIFT/ORB mô tả các vùng cục bộ quanh keypoint. Descriptor cục bộ có số lượng thay đổi nên cần matching hoặc tổng hợp như Bag of Visual Words để tạo vector cố định. Khi kết hợp nhiều nhóm, cần chuẩn hóa theo khối, kiểm tra đóng góp bằng ablation và giữ cùng quy trình ở train/inference. Đặc biệt, phải chia dữ liệu theo đối tượng hoặc phiên chụp khi có ảnh liên quan và chỉ fit vocabulary, scaler hay tham số học được từ train. Đặc trưng tốt là đặc trưng giữ được tín hiệu liên quan tới bài toán trên dữ liệu triển khai, không chỉ là vector có nhiều chiều.
