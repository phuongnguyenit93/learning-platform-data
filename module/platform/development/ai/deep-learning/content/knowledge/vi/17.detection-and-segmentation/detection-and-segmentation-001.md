# Biểu diễn bounding box, mask và nhãn cho bài toán thị giác

Trong phân loại ảnh, một ảnh thường có một nhãn tổng thể như “xe”, “mèo” hoặc “ảnh lỗi”. Nhưng trong **object detection** và **image segmentation**, hệ thống cần biết **đối tượng nào xuất hiện, nằm ở đâu và vùng pixel nào thuộc về đối tượng hoặc lớp nào**. Vì thế, dữ liệu huấn luyện phải biểu diễn đồng thời hình học, nhãn và đôi khi cả danh tính của từng instance.

Một ảnh có thể chứa nhiều đối tượng. Mỗi đối tượng có thể được mô tả bằng **bounding box** (hộp chữ nhật bao quanh), **mask** (mặt nạ pixel) và **class label** (nhãn lớp). Nếu cùng một lớp xuất hiện nhiều lần, cần phân biệt **instance** nào là đối tượng nào. Biểu diễn không nhất quán giữa ảnh, box, mask và nhãn có thể khiến mô hình học sai dù kiến trúc và optimizer được thiết kế tốt.

Bài học thuộc chương **Phát hiện và phân đoạn** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu thông qua thực nghiệm. Bài này tập trung vào cách tổ chức annotation cho ảnh, quy ước tọa độ, định dạng mask/nhãn và chuyển dữ liệu thành target phù hợp với pipeline huấn luyện.

Sau bài học, người học có thể:

1. Phân biệt bounding box, semantic mask, instance mask và panoptic annotation.
2. Chuyển đổi giữa `xyxy`, `xywh`, `cxcywh` và tọa độ chuẩn hóa.
3. Giải thích khác biệt giữa hệ tọa độ pixel, quy ước biên và kích thước ảnh.
4. Đọc cấu trúc annotation thường gặp như COCO, Pascal VOC và YOLO.
5. Thiết kế class IDs, instance IDs, background, ignore regions và crowd annotations.
6. Biến đổi ảnh, box, mask đồng bộ khi resize, crop, flip và padding.
7. Tạo target PyTorch cho detection/instance segmentation và kiểm tra tính hợp lệ trước khi train.

## 1. Ba thành phần cốt lõi: vị trí, vùng và ngữ nghĩa

Một bài toán thị giác có thể yêu cầu một hoặc nhiều loại đầu ra:

- **Class label:** đối tượng thuộc lớp nào, ví dụ `car`, `person`, `defect`.
- **Bounding box:** đối tượng nằm trong hình chữ nhật nào.
- **Mask:** pixel nào thuộc về lớp hoặc instance đó.

Ví dụ, một ảnh đường phố có hai xe và một người:

| Đối tượng | Class label | Bounding box | Mask |
|---|---|---|---|
| Xe thứ nhất | `car` | Box bao xe thứ nhất | Pixel thuộc xe thứ nhất |
| Xe thứ hai | `car` | Box bao xe thứ hai | Pixel thuộc xe thứ hai |
| Người | `person` | Box bao người | Pixel thuộc người |

Hai xe có cùng class label `car` nhưng là **hai instance riêng biệt**. Nếu chỉ lưu class label của ảnh là “car”, thông tin số lượng và vị trí từng xe sẽ mất đi.

~~~mermaid
flowchart TD
    A["Ảnh đầu vào"] --> B["Annotation"]
    B --> C["Class label\nđối tượng thuộc lớp nào"]
    B --> D["Bounding box\nđối tượng nằm ở đâu"]
    B --> E["Mask\npixel nào thuộc đối tượng"]
    C --> F["Detection / Segmentation targets"]
    D --> F
    E --> F
    F --> G["Huấn luyện và đánh giá mô hình"]
~~~

Không phải bài toán nào cũng cần đủ ba thành phần. Một detector chỉ cần box và class; semantic segmentation cần mask theo lớp; instance segmentation thường cần class, box và mask cho từng đối tượng.

## 2. Bounding box biểu diễn điều gì?

**Bounding box** là hình chữ nhật bao quanh một đối tượng trong ảnh. Box thường được biểu diễn bằng bốn giá trị, nhưng ý nghĩa của bốn giá trị phụ thuộc **quy ước định dạng**.

Ba định dạng thường gặp:

1. **XYXY:** tọa độ góc trên trái và góc dưới phải.
2. **XYWH:** tọa độ góc trên trái, chiều rộng và chiều cao.
3. **CXCYWH:** tọa độ tâm, chiều rộng và chiều cao.

~~~text
       x1                 x2
        |----------------|
        +----------------+  y1
        |                |
        |    object      |  height = y2 - y1
        |                |
        +----------------+  y2
          width = x2 - x1
~~~

Với XYXY:

\[
b=(x_1,y_1,x_2,y_2),
\qquad
w=x_2-x_1,\quad h=y_2-y_1.
\]

Với XYWH:

\[
b=(x,y,w,h),
\qquad x=x_1,\quad y=y_1.
\]

Với CXCYWH:

\[
c_x=x_1+\frac{w}{2},\qquad
c_y=y_1+\frac{h}{2}.
\]

Và chiều ngược lại:

\[
x_1=c_x-\frac{w}{2},\quad
y_1=c_y-\frac{h}{2},\quad
x_2=c_x+\frac{w}{2},\quad
y_2=c_y+\frac{h}{2}.
\]

**Không thể nhìn bốn số và tự đoán định dạng.** Ví dụ `[10,20,100,80]` có thể là XYXY (box rộng 90, cao 60) hoặc XYWH (box rộng 100, cao 80). Metadata/schema của dataset phải xác định rõ.

## 3. Hệ tọa độ pixel và quy ước biên

Ảnh có chiều rộng \(W\), chiều cao \(H\). Trong mảng ảnh thông thường:

- Trục \(x\) tăng từ trái sang phải.
- Trục \(y\) tăng từ trên xuống dưới.
- Pixel đầu tiên có chỉ số hàng/cột `[0,0]` trong hệ tọa độ zero-based.

Tọa độ box có thể được mô tả theo pixel hoặc tọa độ chuẩn hóa. Một quy ước hình học phổ biến dùng box liên tục **XYXY với biên phải và biên dưới mở** (half-open): box `[x1,y1,x2,y2]` có width `x2-x1`, height `y2-y1`. Ví dụ crop theo Python `image[y1:y2, x1:x2]` dùng biên cuối không bao gồm.

Tuy nhiên, không phải mọi định dạng annotation đều dùng cùng quy ước:

- Pascal VOC XML truyền thống thường dùng tọa độ pixel **1-based, inclusive** cho các góc.
- COCO bounding box lưu `[x,y,width,height]` theo tọa độ pixel với gốc trên trái; nhiều pipeline chuyển sang box XYXY liên tục.
- Các thư viện detection có thể định nghĩa box theo quy ước liên tục riêng. `torchvision` dùng XYXY với `x2 > x1`, `y2 > y1`; cần tuân theo API và phiên bản đang dùng.

Khi chuyển dữ liệu giữa định dạng, phải xác định quy ước biên và có thể cần điều chỉnh chỉ số 1-based/0-based. Không cộng hoặc trừ 1 một cách máy móc nếu nguồn đã được chuyển đổi trước đó.

## 4. Chuyển đổi tọa độ bằng ví dụ

Giả sử ảnh có kích thước \(W=640\), \(H=480\), và box XYXY:

\[
(x_1,y_1,x_2,y_2)=(100,50,300,250).
\]

Khi đó:

- Width \(=300-100=200\) pixel.
- Height \(=250-50=200\) pixel.
- Tâm \(c_x=(100+300)/2=200\), \(c_y=(50+250)/2=150\).

Các biểu diễn:

| Định dạng | Giá trị |
|---|---|
| XYXY | `[100, 50, 300, 250]` |
| XYWH | `[100, 50, 200, 200]` |
| CXCYWH | `[200, 150, 200, 200]` |
| CXCYWH chuẩn hóa | `[0.3125, 0.3125, 0.3125, 0.4167]` |

Với tọa độ chuẩn hóa theo kích thước ảnh:

\[
\hat c_x=\frac{c_x}{W},\quad
\hat c_y=\frac{c_y}{H},\quad
\hat w=\frac{w}{W},\quad
\hat h=\frac{h}{H}.
\]

Tọa độ chuẩn hóa thường có giá trị trong [0,1] nếu box nằm trọn trong ảnh. Nếu box vượt biên hoặc dữ liệu chưa được clip, giá trị có thể nằm ngoài khoảng; cần xử lý theo quy tắc dataset thay vì âm thầm ép về [0,1].

## 5. Chuẩn hóa tọa độ không có nghĩa là chuẩn hóa ảnh

Hai khái niệm thường bị nhầm:

- **Image normalization:** biến đổi giá trị pixel, ví dụ từ [0,255] sang [0,1], hoặc chuẩn hóa theo mean/std.
- **Box coordinate normalization:** chia tọa độ/tâm/chiều rộng/chiều cao cho kích thước ảnh để có biểu diễn tương đối.

Ví dụ ảnh RGB được chuẩn hóa theo mean/std không làm thay đổi vị trí hình học của box. Ngược lại, resize ảnh làm thay đổi kích thước pixel và phải biến đổi box theo cùng phép hình học.

Với ảnh kích thước \(W,H\), CXCYWH chuẩn hóa có thể giúp biểu diễn đối tượng độc lập với độ phân giải ảnh, nhưng chỉ khi decoder/loader biết chính xác **kích thước ảnh tương ứng** để khôi phục tọa độ pixel.

## 6. Clip và kiểm tra bounding box hợp lệ

Box cần thỏa các điều kiện cơ bản:

\[
0\le x_1<x_2\le W,\qquad
0\le y_1<y_2\le H.
\]

Với XYWH:

\[
w>0,\quad h>0,\quad
0\le x,\quad 0\le y,\quad
x+w\le W,\quad y+h\le H.
\]

Trong dữ liệu thực, box có thể vượt biên do annotation, crop hoặc phép biến đổi. Một pipeline có thể:

1. Chuyển box về định dạng nội bộ thống nhất.
2. Clip từng tọa độ vào biên ảnh.
3. Loại box có width/height bằng 0 hoặc nhỏ hơn ngưỡng hợp lệ.
4. Đồng bộ việc loại box với class label, instance ID và mask tương ứng.

Không được chỉ clip box mà giữ mask cũ nếu hai thứ không còn khớp. Khi crop làm đối tượng chỉ còn một phần, phải xác định có giữ box/mask phần còn lại hay loại theo tiêu chí diện tích visible, và ghi rõ quy tắc.

### Ví dụ hàm clip XYXY

~~~python
import torch

def clip_boxes_xyxy(boxes, width, height):
    # boxes: Tensor [N, 4], format XYXY.
    boxes = boxes.clone()
    boxes[:, 0::2] = boxes[:, 0::2].clamp(0, width)
    boxes[:, 1::2] = boxes[:, 1::2].clamp(0, height)
    return boxes

def valid_box_mask_xyxy(boxes, min_size=1.0):
    widths = boxes[:, 2] - boxes[:, 0]
    heights = boxes[:, 3] - boxes[:, 1]
    return (widths >= min_size) & (heights >= min_size)
~~~

Hàm trên chỉ xử lý box hình học. Khi loại các box không hợp lệ, cần dùng cùng boolean mask để lọc `labels`, `masks`, `area`, `iscrowd` và các metadata theo instance.

## 7. Class label, class ID và instance ID

Một annotation thường chứa nhiều loại định danh:

- **Class name:** tên có ý nghĩa, ví dụ `car`.
- **Class ID:** số nguyên ánh xạ tới class name, ví dụ `car -> 1`.
- **Instance ID:** định danh riêng một đối tượng cụ thể trong ảnh, ví dụ xe thứ nhất là 17, xe thứ hai là 18.
- **Image ID:** định danh ảnh.
- **Annotation ID:** định danh bản ghi annotation.

Ví dụ bảng class mapping:

| Class ID | Class name |
|---:|---|
| 1 | `car` |
| 2 | `person` |
| 3 | `bicycle` |

Class ID cần có mapping cố định giữa train/validation/test và khi triển khai. Không nên dựa vào thứ tự duyệt dictionary hoặc thứ tự alphabet ngẫu nhiên nếu mapping không được lưu.

Trong nhiều framework, ID 0 được dành cho **background** hoặc class nội bộ đặc biệt. Một số định dạng YOLO dùng class index bắt đầu từ 0 cho lớp đầu tiên. Vì vậy, không thể mang nguyên class ID giữa các định dạng mà không kiểm tra quy ước.

Instance ID không thay thế class ID: nhiều instance có thể cùng lớp. Với video/tracking, `track_id` còn có ý nghĩa duy trì danh tính đối tượng giữa các frame; nó khác `instance_id` chỉ có phạm vi một ảnh.

## 8. Semantic segmentation mask

**Semantic segmentation** gán một class cho từng pixel. Các đối tượng khác nhau nhưng cùng lớp không nhất thiết được tách riêng.

Một semantic mask thường là ma trận số nguyên:

\[
M\in\{0,1,\ldots,K-1\}^{H\times W},
\]

trong đó \(M_{i,j}\) là class ID của pixel tại hàng \(i\), cột \(j\). Ví dụ:

- 0: background.
- 1: road.
- 2: building.
- 3: person.

Nếu hai người đứng cạnh nhau, tất cả pixel của cả hai có thể đều mang ID 3. Semantic mask không biểu diễn hai người là hai instance khác nhau.

### 8.1. Integer mask và one-hot mask

Hai cách biểu diễn phổ biến:

- **Integer/index mask:** `[H,W]`, mỗi pixel lưu một class ID. Đây là dạng thường dùng với `CrossEntropyLoss` cho semantic segmentation.
- **One-hot mask:** `[K,H,W]` hoặc `[H,W,K]`, mỗi pixel có một vector chỉ thị lớp. Cần chọn đúng thứ tự chiều và loss tương ứng.

Ví dụ:

~~~python
import torch

# Ảnh có H=4, W=5, class IDs nằm trong {0, 1, 2}.
semantic_mask = torch.tensor([
    [0, 0, 1, 1, 1],
    [0, 2, 2, 1, 1],
    [0, 2, 2, 1, 0],
    [0, 0, 0, 0, 0],
], dtype=torch.long)  # [H, W]

one_hot = torch.nn.functional.one_hot(
    semantic_mask, num_classes=3
).permute(2, 0, 1).float()  # [K, H, W]
~~~

Với logits semantic segmentation `[B,K,H,W]`, `CrossEntropyLoss` thường nhận target `[B,H,W]` kiểu `long`, không cần chuyển target thành one-hot. Nếu dùng Dice/BCE hoặc loss đa nhãn, định dạng target có thể khác và phải tuân theo implementation cụ thể.

### 8.2. Background và ignore label

**Background** là một lớp có ý nghĩa trong taxonomy: pixel không thuộc các lớp foreground đang mô hình hóa. **Ignore label** biểu thị pixel không dùng để tính loss/metric, ví dụ vùng không thể gán nhãn chắc chắn, vùng bị che khuất không rõ hoặc vùng ngoài phạm vi annotation.

Trong PyTorch, `CrossEntropyLoss(ignore_index=255)` là một quy ước thường gặp để bỏ qua pixel có giá trị 255:

~~~python
criterion = torch.nn.CrossEntropyLoss(ignore_index=255)
~~~

Giá trị 255 không phải quy tắc bắt buộc của mọi dataset. Có thể dùng ID khác, miễn nhất quán giữa annotation, loss, metric và visualization. Không gộp ignore vào background nếu mục tiêu là không tính vùng đó.

## 9. Instance segmentation mask

**Instance segmentation** vừa xác định lớp, vừa tách từng đối tượng cùng lớp. Một ảnh có hai chiếc xe thì cần hai mask khác nhau dù cả hai cùng class `car`.

Có hai biểu diễn thường gặp:

1. **Stacked binary masks:** tensor `[N,H,W]`, mỗi mặt nạ ứng với một instance. Giá trị 1 chỉ pixel thuộc instance đó.
2. **Instance ID map:** ma trận `[H,W]`, mỗi pixel mang ID instance; một bảng metadata ánh xạ instance ID sang class ID.

Ví dụ ID map:

~~~text
0 0 0 1 1 1
0 0 0 1 1 1
0 2 2 2 0 0
0 2 2 2 0 0
~~~

Trong ví dụ, 0 là background, 1 và 2 là hai instance. Cần metadata cho biết cả hai instance thuộc lớp nào. Nếu hai instance chồng lấn trong hình chiếu ảnh, một ID map đơn chỉ lưu được một giá trị tại mỗi pixel; stacked masks có thể giữ các mask chồng lấn, tùy định nghĩa annotation.

### 9.1. Một instance thường có những trường nào?

| Trường | Ý nghĩa |
|---|---|
| `instance_id` | Định danh đối tượng trong ảnh |
| `category_id` / `label` | Lớp của đối tượng |
| `bbox` | Hộp bao đối tượng |
| `mask` / `segmentation` | Vùng pixel thuộc đối tượng |
| `area` | Diện tích vùng được annotation |
| `iscrowd` / `crowd` | Cờ cho vùng đông đúc hoặc đối tượng khó tách riêng, theo schema |
| `attributes` | Occluded, truncated, difficult, pose hoặc metadata khác |

Box có thể được tính từ mask bằng cách tìm min/max tọa độ pixel foreground. Nhưng box annotation và mask annotation cần dùng cùng quy ước biên; tính box từ mask thường phải xác định rõ pixel cuối được chuyển thành cạnh mở hay cạnh inclusive.

## 10. Panoptic segmentation

**Panoptic segmentation** kết hợp semantic và instance segmentation:

- **Things:** đối tượng đếm được, thường cần tách từng instance (người, xe, chó).
- **Stuff:** vùng nền/vật liệu không có instance riêng theo định nghĩa bài toán (bầu trời, đường, cỏ).

Mỗi pixel hợp lệ được gán một segment. Với thing, segment thường tương ứng một instance; với stuff, các vùng cùng lớp có thể được gộp hoặc tách theo quy ước dataset.

Một panoptic annotation thường có:

- **Panoptic ID map:** ảnh số nguyên chứa segment ID cho từng pixel.
- **Segment metadata:** segment ID, category ID, area, bbox và cờ liên quan.

Đây là điểm khác với semantic mask chỉ lưu category ID cho mỗi pixel: panoptic map cần ID phân biệt segment, sau đó metadata ánh xạ segment sang category.

| Kiểu bài toán | Pixel có class? | Tách instance cùng lớp? | Ví dụ |
|---|---|---|---|
| Semantic segmentation | Có | Không bắt buộc | Mọi pixel xe đều là `car` |
| Instance segmentation | Có thông qua từng instance | Có | Xe 1 và xe 2 có mask riêng |
| Panoptic segmentation | Có | Có với things; stuff theo segment | Người 1, người 2, đường, trời |

## 11. Polygon và Run-Length Encoding (RLE)

Mask có thể được lưu dưới dạng ảnh bitmap, polygon contour hoặc RLE.

### 11.1. Polygon

Polygon biểu diễn biên vùng bằng chuỗi tọa độ:

\[
[(x_1,y_1),(x_2,y_2),\ldots,(x_n,y_n)].
\]

Các điểm nối theo thứ tự để tạo đường bao. Một instance có thể có nhiều polygon nếu vùng bị tách thành các thành phần rời nhau.

Ưu điểm:

- Dễ kiểm tra/hiển thị hình học.
- Tương đối gọn cho đối tượng có đường biên đơn giản.
- Có thể chuyển polygon thành raster mask theo kích thước ảnh.

Giới hạn:

- Biên phức tạp cần nhiều điểm.
- Nội suy/rasterization khác nhau có thể tạo sai khác pixel.
- Vùng có lỗ bên trong hoặc topology phức tạp cần schema hỗ trợ rõ; một danh sách polygon đơn giản có thể không biểu diễn được mọi trường hợp.

### 11.2. Run-Length Encoding

RLE mã hóa mask thành các đoạn liên tiếp có cùng giá trị thay vì lưu từng pixel. Với mask nhị phân, có thể lưu độ dài các run nền và foreground xen kẽ. COCO RLE dùng quy ước quét mask theo thứ tự cột (Fortran order) trong biểu diễn gốc; compressed RLE có thể mã hóa chuỗi run gọn hơn.

RLE phù hợp với mask lớn hoặc vùng có cấu trúc thuận lợi cho nén. Khi tự cài decoder, phải theo đúng quy ước thứ tự quét và schema; reshape theo row-major mặc định có thể làm mask xoay/đảo bố trí.

### 11.3. Raster mask

Raster mask lưu trực tiếp ma trận pixel, thường là PNG hoặc mảng số nguyên. Dễ sử dụng trong pipeline segmentation và không cần rasterize polygon mỗi lần đọc, nhưng tốn dung lượng hơn trong một số trường hợp.

Không có một định dạng luôn tốt nhất. Chọn theo dung lượng, khả năng kiểm tra annotation, yêu cầu độ chính xác biên và API của framework.

## 12. Các định dạng annotation phổ biến

Các định dạng lưu trữ có thể khác nhau ở cấu trúc file, cách đánh số lớp và quy ước tọa độ. Luôn đọc schema và chuyển sang **một định dạng nội bộ thống nhất** trước khi train.

| Định dạng | Box | Class | Segmentation | Điểm cần lưu ý |
|---|---|---|---|---|
| **COCO JSON** | `[x,y,w,h]` pixel | `category_id` | Polygon hoặc RLE | Có `images`, `annotations`, `categories`; `image_id` liên kết annotation |
| **Pascal VOC XML** | `xmin,ymin,xmax,ymax` | Tên lớp | Thường có annotation box; segmentation dùng cấu trúc/dataset riêng | Tọa độ VOC truyền thống thường 1-based inclusive |
| **YOLO detection** | `class cx cy w h` chuẩn hóa | Class index | Không có mask trong format detection cơ bản | Tọa độ thường chia cho width/height ảnh |
| **YOLO segmentation** | Thường đi kèm class và polygon point | Class index | Chuỗi tọa độ polygon chuẩn hóa | Cụ thể phụ thuộc phiên bản/tooling |
| **Mask PNG + metadata** | Có thể suy ra từ mask hoặc lưu riêng | Bảng class/instance mapping | Raster mask | Cần quy định ID, background, ignore và kích thước |
| **Custom JSON/Parquet** | Theo schema dự án | Theo schema | Polygon/RLE/mask path | Cần version schema và validator |

### 12.1. COCO JSON

Một cấu trúc rút gọn thường có ba danh sách:

- `images`: `id`, `file_name`, `width`, `height`.
- `annotations`: `id`, `image_id`, `category_id`, `bbox`, `area`, `iscrowd`, có thể có `segmentation`.
- `categories`: `id`, `name`, có thể có `supercategory`.

Ví dụ minh họa:

~~~json
{
  "images": [
    {"id": 10, "file_name": "scene_010.jpg", "width": 640, "height": 480}
  ],
  "annotations": [
    {
      "id": 101,
      "image_id": 10,
      "category_id": 1,
      "bbox": [100, 50, 200, 200],
      "area": 40000,
      "iscrowd": 0,
      "segmentation": [[100, 50, 300, 50, 300, 250, 100, 250]]
    }
  ],
  "categories": [
    {"id": 1, "name": "car"}
  ]
}
~~~

Trong ví dụ, `bbox` dùng XYWH và polygon là hình chữ nhật có diện tích hình học \(200\times200=40.000\). Trường `area` trong COCO thường phản ánh diện tích annotation segmentation khi có mask; khi tạo dữ liệu thật, cần tính `area` theo mask/polygon và quy tắc rasterization của pipeline.

Với polygon hình chữ nhật từ (100,50) tới (300,250), area hình học là 40.000 pixel vuông theo quy ước biên liên tục. Nếu polygon được rasterize theo pixel centers, diện tích pixel thực có thể phụ thuộc quy tắc rasterization; thống nhất cách tính giữa converter và evaluator.

### 12.2. Pascal VOC XML

Một object annotation thường có:

- `name`: tên lớp.
- `bndbox`: `xmin`, `ymin`, `xmax`, `ymax`.
- Có thể có `difficult`, `truncated`, `occluded` tùy bộ dữ liệu/tool.

Khi chuyển VOC sang XYXY zero-based cho framework, cần xử lý quy ước 1-based inclusive đúng một lần. Nếu box VOC là `[xmin=101,ymin=51,xmax=300,ymax=250]` theo tọa độ 1-based inclusive, một phép chuyển thường gặp sang biên zero-based half-open là `[100,50,300,250]`. Phải xác nhận nguồn có thật sự dùng quy ước truyền thống này.

### 12.3. YOLO detection

Một dòng label thường có dạng:

~~~text
class_id x_center y_center width height
~~~

Trong đó bốn giá trị tọa độ được chuẩn hóa theo \(W,H\), thường là `cx/W`, `cy/H`, `box_width/W`, `box_height/H`. Class index thường bắt đầu từ 0 và thứ tự lớp được xác định trong cấu hình dataset.

Không nhầm YOLO detection label với YOLO segmentation label: segmentation có thể lưu nhiều cặp tọa độ polygon sau class ID, tùy phiên bản format.

## 13. Biến đổi hình học phải đồng bộ ảnh, box và mask

Khi resize, crop, flip hoặc rotate ảnh, annotation phải đi qua **cùng phép biến đổi hình học**. Nếu ảnh được lật ngang nhưng box/mask không lật, mô hình sẽ nhận cặp input–target sai.

### 13.1. Resize

Ảnh cũ có kích thước \(W,H\), ảnh mới \(W',H'\). Hệ số:

\[
s_x=\frac{W'}{W},\qquad s_y=\frac{H'}{H}.
\]

Với box XYXY:

\[
x'_1=s_xx_1,\quad x'_2=s_xx_2,\quad
y'_1=s_yy_1,\quad y'_2=s_yy_2.
\]

Mask phải resize theo cùng hình học. Với **mask class/instance dạng ID**, thường dùng nearest-neighbor interpolation để không tạo class ID giả giữa hai lớp. Ảnh RGB thường dùng bilinear/bicubic tùy pipeline.

### 13.2. Horizontal flip

Với ảnh rộng \(W\), box XYXY theo quy ước biên mở:

\[
x'_1=W-x_2,\qquad x'_2=W-x_1.
\]

Hai tọa độ y không đổi. Mask được lật theo chiều ngang. Nếu annotation có keypoints/landmarks (trái/phải), cần hoán đổi các cặp nhãn trái/phải sau khi flip.

### 13.3. Crop

Crop vùng có góc trên trái `(left, top)` và kích thước `crop_width × crop_height`. Box được tịnh tiến:

\[
x'_1=x_1-left,\quad x'_2=x_2-left,
\]

\[
y'_1=y_1-top,\quad y'_2=y_2-top.
\]

Sau đó clip box vào biên crop và kiểm tra box còn hợp lệ. Mask được crop cùng vùng. Nếu crop chỉ giữ một phần đối tượng, quyết định giữ phần nhìn thấy hay bỏ instance phải nhất quán giữa box, mask và nhãn.

### 13.4. Rotation và affine transform

Với phép quay/affine, không thể chỉ biến đổi hai góc chéo của box rồi coi đó là box mới. Cần biến đổi **cả bốn góc**, lấy min/max x/y của bốn điểm đã biến đổi để tạo axis-aligned bounding box bao ngoài. Mask cần được warp theo cùng ma trận; dùng nearest-neighbor cho nhãn rời rạc.

Box axis-aligned sau quay có thể chứa nhiều nền hơn đối tượng. Nếu độ chính xác hình học quan trọng, có thể cần polygon/rotated box thay vì axis-aligned box.

## 14. Letterbox, padding và phục hồi tọa độ

Nhiều detector resize ảnh để giữ tỷ lệ khung hình rồi padding thành kích thước cố định (letterbox). Đây không giống resize kéo giãn ảnh trực tiếp.

Với ảnh \(W,H\), target \(W_t,H_t\), scale:

\[
r=\min\left(\frac{W_t}{W},\frac{H_t}{H}\right).
\]

Kích thước sau resize:

\[
W_r=\operatorname{round}(rW),\qquad
H_r=\operatorname{round}(rH).
\]

Phần padding còn lại được chia hai bên (có thể lệch 1 pixel do làm tròn). Nếu padding trái/trên lần lượt là \(p_x,p_y\), box chuyển sang ảnh letterbox:

\[
x'_1=rx_1+p_x,\quad x'_2=rx_2+p_x,
\]

\[
y'_1=ry_1+p_y,\quad y'_2=ry_2+p_y.
\]

Khi chuyển dự đoán về ảnh gốc, trừ padding rồi chia cho \(r\), sau đó clip vào kích thước ảnh gốc. Phải lưu **scale và padding thực tế sau làm tròn**, không chỉ tính lại gần đúng từ kích thước target.

Với mask segmentation, vùng padding thường được gán background hoặc ignore tùy cách huấn luyện. Nếu padding được tính là background nhưng mô hình không được kỳ vọng phân loại vùng đó, loss có thể bị ảnh hưởng; chọn quy tắc rõ ràng.

## 15. Photometric augmentation và augmentation trộn mẫu

Không phải mọi augmentation đều làm đổi hình học:

- **Photometric:** brightness, contrast, saturation, hue, color jitter, noise. Box/mask thường giữ nguyên vì vị trí không đổi, nhưng cần bảo đảm nhãn còn đúng.
- **Geometric:** resize, crop, flip, rotate, affine, perspective. Phải biến đổi box/mask/keypoints.
- **MixUp:** trộn hai ảnh và nhãn theo hệ số; phù hợp một số bài toán phân loại, nhưng target detection/segmentation phức tạp hơn vì có thể chồng box/mask từ hai ảnh.
- **Mosaic:** ghép vùng từ nhiều ảnh; cần tịnh tiến/scale box và mask theo vị trí từng tile, clip ở biên mosaic và xử lý đối tượng bị cắt.

Augmentation mạnh có thể làm đối tượng biến mất hoặc nhãn không còn đúng. Ví dụ crop loại bỏ hoàn toàn vật thể nhưng vẫn giữ box cũ sẽ tạo target sai. Cần kiểm tra số instance còn lại sau augmentation và có quy tắc loại/giữ rõ ràng.

## 16. Cấu trúc target detection trong PyTorch

Các model detection của `torchvision` thường nhận:

- `images`: list các tensor ảnh `[C,H,W]`, thường float trong miền preprocessing của model.
- `targets`: list dictionary, mỗi dictionary ứng với một ảnh.

Các key phổ biến:

| Key | Shape / dtype thường dùng | Ý nghĩa |
|---|---|---|
| `boxes` | Float `[N,4]` | Box XYXY theo tọa độ ảnh |
| `labels` | Int64 `[N]` | Class ID, foreground thường bắt đầu từ 1 vì 0 dành cho background |
| `masks` | UInt8 `[N,H,W]` | Binary mask cho từng instance, thường dùng với Mask R-CNN |
| `image_id` | Scalar/tensor | ID ảnh |
| `area` | Float `[N]` | Diện tích instance |
| `iscrowd` | Int64 `[N]` | Cờ crowd theo convention dataset/evaluator |

Các model detection cơ bản có thể chỉ cần `boxes` và `labels`; instance segmentation như Mask R-CNN cần thêm `masks`. Cấu trúc key/shape cụ thể phải theo model và phiên bản thư viện đang dùng.

Ví dụ target cho một ảnh có hai instance:

~~~python
import torch

target = {
    "boxes": torch.tensor([
        [10.0, 20.0, 100.0, 120.0],
        [150.0, 40.0, 220.0, 180.0],
    ], dtype=torch.float32),
    "labels": torch.tensor([1, 2], dtype=torch.int64),
    "masks": torch.zeros((2, 200, 300), dtype=torch.uint8),
    "image_id": torch.tensor([7]),
    "area": torch.tensor([9000.0, 9800.0], dtype=torch.float32),
    "iscrowd": torch.tensor([0, 0], dtype=torch.int64),
}

# Ví dụ tạo hai mask hình chữ nhật phù hợp với box.
target["masks"][0, 20:120, 10:100] = 1
target["masks"][1, 40:180, 150:220] = 1
~~~

Trong ví dụ, box thứ nhất có kích thước \(90\times100=9.000\) pixel; box thứ hai \(70\times140=9.800\) pixel. Mask được tạo theo slice half-open của Python để phù hợp với các tọa độ minh họa. `area` nên phản ánh diện tích mask thực tế trong dataset; không mặc định luôn bằng box area nếu mask không lấp đầy box.

### 16.1. Ảnh không có đối tượng

Ảnh nền/negative sample trong detection vẫn có thể là một mẫu hợp lệ. Khi không có đối tượng:

~~~python
import torch

empty_target = {
    "boxes": torch.zeros((0, 4), dtype=torch.float32),
    "labels": torch.zeros((0,), dtype=torch.int64),
}
~~~

Nếu model/evaluator yêu cầu `masks`, `area`, `iscrowd` hoặc `image_id`, cần cung cấp các tensor rỗng có shape/dtype phù hợp. Không bỏ ảnh khỏi train chỉ vì không có foreground nếu negative images là một phần của phân bố mục tiêu.

### 16.2. Semantic segmentation target

Với semantic segmentation, target thường là một ma trận class ID:

~~~python
import torch

semantic_target = torch.zeros((200, 300), dtype=torch.long)  # [H, W]
semantic_target[20:120, 10:100] = 1
semantic_target[40:180, 150:220] = 2

logits = torch.randn(4, 3, 200, 300)  # [B, K, H, W]
targets = torch.zeros((4, 200, 300), dtype=torch.long)
targets[0] = semantic_target
loss = torch.nn.CrossEntropyLoss(ignore_index=255)(logits, targets)
~~~

Trong ví dụ, `targets` có class IDs 0..2; giá trị 255 nếu có sẽ bị bỏ qua bởi loss. Không đưa one-hot target `[B,K,H,W]` vào `CrossEntropyLoss` theo cách thông thường; target index cần là `[B,H,W]` kiểu `long`.

## 17. DataLoader cho ảnh có kích thước khác nhau

Ảnh detection có thể có kích thước \(H,W\) khác nhau. Không thể mặc định `torch.stack(images)` thành tensor `[B,C,H,W]` nếu shape mỗi ảnh khác nhau. Một cách phổ biến với torchvision detection là collate thành tuple/list:

~~~python
def detection_collate_fn(batch):
    images, targets = zip(*batch)
    return list(images), list(targets)
~~~

Sử dụng:

~~~python
from torch.utils.data import DataLoader

loader = DataLoader(
    dataset,
    batch_size=4,
    shuffle=True,
    collate_fn=detection_collate_fn,
)
~~~

Model detection có thể tự resize/normalize ảnh bên trong transform module của nó; cần đọc cấu hình model để tránh **chuẩn hóa/resize hai lần**. Nếu tự resize trước, box/mask phải được biến đổi trước khi trả target.

## 18. Kiểm tra annotation trước khi huấn luyện

Annotation nên được validate tự động trước khi tạo DataLoader:

- File ảnh tồn tại, kích thước đúng metadata.
- Class ID thuộc mapping cho phép.
- Box có shape `[N,4]`, tọa độ hữu hạn, width/height dương và nằm trong ảnh sau clip.
- Số box, labels, masks và instance metadata khớp nhau.
- Mask có kích thước phù hợp ảnh, giá trị ID hợp lệ, không nhầm background/ignore.
- Polygon có đủ điểm, tọa độ hữu hạn và không bị hỏng định dạng.
- Ảnh không đối tượng có target rỗng đúng shape.
- Không trùng `image_id` hoặc annotation ID khi schema yêu cầu duy nhất.

Ví dụ validator cơ bản cho box XYXY:

~~~python
import torch

def validate_detection_target(target, height, width):
    boxes = target["boxes"]
    labels = target["labels"]

    assert boxes.ndim == 2 and boxes.shape[1] == 4
    assert labels.ndim == 1 and len(labels) == len(boxes)
    assert torch.isfinite(boxes).all()
    assert (labels >= 1).all()  # Giả định label 0 dành cho background.

    if len(boxes) == 0:
        return True

    x1, y1, x2, y2 = boxes.unbind(dim=1)
    assert (x1 >= 0).all() and (y1 >= 0).all()
    assert (x2 <= width).all() and (y2 <= height).all()
    assert (x2 > x1).all() and (y2 > y1).all()

    if "masks" in target:
        masks = target["masks"]
        assert masks.ndim == 3
        assert masks.shape[0] == len(boxes)
        assert masks.shape[1:] == (height, width)

    return True
~~~

Validator trên giả định class ID foreground bắt đầu từ 1. Nếu schema nội bộ hoặc model dùng quy ước khác, sửa điều kiện theo mapping đã định nghĩa. Với annotation thật, có thể thêm kiểm tra box/mask alignment, area, crowd, polygon topology và thống kê lớp.

## 19. Chất lượng annotation và kiểm tra trực quan

Một annotation có schema hợp lệ vẫn có thể **sai về ngữ nghĩa**. Ví dụ box đúng định dạng nhưng lệch khỏi đối tượng; mask thiếu một phần chân người; class ID gán nhầm; hai instance cùng lớp bị gộp thành một mask.

### 19.1. Những thuộc tính cần thống nhất trong hướng dẫn gán nhãn

| Thuộc tính | Câu hỏi cần quy định |
|---|---|
| **Object inclusion** | Đối tượng nhỏ nhất nào cần gán? Có gán vật thể rất nhỏ không? |
| **Occlusion** | Đối tượng bị che một phần có gán box/mask phần nhìn thấy hay toàn bộ hình dạng suy đoán? |
| **Truncation** | Đối tượng bị cắt bởi biên ảnh được gán như thế nào? |
| **Crowd** | Nhiều đối tượng quá sát để tách riêng được xử lý bằng crowd region hay mask hợp nhất? |
| **Difficult/ambiguous** | Trường hợp khó phân biệt được gán lớp, ignore hay chuyển chuyên gia? |
| **Boundary policy** | Biên mask đi qua pixel nào; có bao gồm bóng/phần phản chiếu không? |
| **Class hierarchy** | Khi đối tượng có thể thuộc lớp cha và lớp con, chọn mức taxonomy nào? |
| **Multiple annotators** | Bất đồng được xử lý bằng adjudication hay quy tắc đồng thuận nào? |

Nếu không có guideline thống nhất, hai người gán nhãn có thể tạo box/mask khác nhau dù cùng nhìn một ảnh. Mô hình khi đó học cả sự không nhất quán của người gán nhãn.

### 19.2. Kiểm tra phân bố và lỗi bất thường

Nên thống kê:

- Số ảnh, số instance và số ảnh không có foreground.
- Số lượng từng class, tỷ lệ class hiếm.
- Phân bố diện tích box/mask, aspect ratio và kích thước đối tượng.
- Tỷ lệ box chạm biên ảnh, instance bị truncated/occluded/crowd.
- Số mask rỗng, polygon thiếu điểm, box zero-area hoặc tọa độ ngoài ảnh.
- Tỷ lệ annotation theo nguồn camera, địa điểm, thời gian hoặc annotator.

Các ngoại lệ thống kê không tự động là lỗi. Một lớp có nhiều đối tượng rất nhỏ có thể là đặc trưng thật của bài toán. Hãy dùng thống kê để tìm mẫu đáng xem lại, không tự động xóa những mẫu hiếm.

### 19.3. Trực quan hóa ảnh, box và mask

Một cách kiểm tra đơn giản là vẽ box và mask bán trong suốt lên ảnh. Ví dụ dưới đây giả định ảnh RGB dạng NumPy `[H,W,3]`, box XYXY và một mask nhị phân:

~~~python
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

def show_box_and_mask(image, box, mask=None, title=None):
    fig, ax = plt.subplots(1, 1, figsize=(8, 6))
    ax.imshow(image)

    x1, y1, x2, y2 = box
    ax.add_patch(Rectangle(
        (x1, y1), x2 - x1, y2 - y1,
        fill=False, linewidth=2,
    ))

    if mask is not None:
        ax.imshow(mask, alpha=0.35, interpolation="nearest")

    if title:
        ax.set_title(title)
    ax.set_axis_off()
    plt.show()
~~~

Khi mask là class-ID map, nên dùng colormap rời rạc và legend ánh xạ ID sang class name; không nội suy bilinear vì sẽ tạo giá trị màu/ID trung gian gây hiểu nhầm. Khi hiển thị nhiều instance, dùng màu khác nhau nhưng luôn có chú giải class/instance.

Kiểm tra trực quan cần lấy mẫu theo **class, kích thước, nguồn, severity và trường hợp khó**, không chỉ chọn ngẫu nhiên vài ảnh đầu tiên. Nên xem cả các mẫu không có box, mẫu có nhiều instance và mẫu có box chạm biên.

## 20. Bounding box và mask liên hệ với metric đánh giá

Biểu diễn annotation quyết định cách evaluator ghép dự đoán với ground truth.

### 20.1. Box IoU

Intersection over Union của hai box:

\[
\operatorname{IoU}(A,B)=
\frac{\operatorname{Area}(A\cap B)}
{\operatorname{Area}(A\cup B)}.
\]

IoU nằm trong [0,1]. IoU = 1 khi hai vùng trùng khít; IoU = 0 khi không giao nhau (theo diện tích).

Với box XYXY:

- Giao nhau có góc trái trên là `max(x1)` và góc phải dưới là `min(x2)` theo từng trục.
- Width/height giao nhau không được âm; lấy `max(0, ...)`.
- Union = area(A) + area(B) − intersection.

Ví dụ box annotation bị lệch vài pixel có thể làm IoU giảm mạnh với đối tượng nhỏ. Vì thế, độ chính xác biên và quy ước tọa độ ảnh hưởng trực tiếp tới đánh giá detection.

### 20.2. Mask IoU

Với hai mask nhị phân \(M_p\) (dự đoán) và \(M_g\) (ground truth):

\[
\operatorname{IoU}_{\mathrm{mask}}=
\frac{|M_p\cap M_g|}{|M_p\cup M_g|}.
\]

Dice:

\[
\operatorname{Dice}=
\frac{2|M_p\cap M_g|}{|M_p|+|M_g|}.
\]

Mask IoU/Dice đánh giá vùng pixel, không chỉ box bao ngoài. Hai mask có thể có box giống nhau nhưng đường biên khác nhau đáng kể.

### 20.3. AP cho detection và instance segmentation

Trong object detection, evaluator thường xếp hạng prediction theo confidence, ghép prediction với ground truth theo **class và IoU threshold**, rồi tính precision–recall curve và Average Precision (AP). Một prediction trùng một ground truth đã được ghép có thể trở thành duplicate false positive tùy quy tắc matching.

Trong instance segmentation, thay IoU box bằng **mask IoU** để ghép vùng dự đoán với ground-truth instance. Vì vậy, một annotation box đúng nhưng mask sai vẫn có thể tạo kết quả detection tốt mà segmentation AP thấp.

Các benchmark có thể tổng hợp AP trên nhiều IoU thresholds hoặc theo từng class/size range. Khi so sánh, phải dùng cùng evaluator, matching rule, class mapping, ignore/crowd policy và test manifest.

### 20.4. Semantic segmentation metrics

Với semantic segmentation, thường báo:

- **Per-class IoU:** IoU riêng cho từng lớp.
- **Mean IoU (mIoU):** trung bình IoU các lớp theo quy tắc bỏ qua lớp không có ground truth hoặc không có dự đoán.
- **Pixel accuracy:** tỷ lệ pixel đúng, nhưng có thể bị background áp đảo.
- **Dice/F1 theo pixel:** hữu ích với vùng foreground nhỏ.

Không thể dùng mAP detection thay cho mIoU semantic segmentation; chúng đánh giá những đơn vị và nhiệm vụ khác nhau.

## 21. Những lỗi thường gặp khi biểu diễn box, mask và nhãn

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Nhầm XYWH với XYXY | Box sai kích thước/vị trí | Lưu metadata format và chuyển về một chuẩn nội bộ |
| Nhầm pixel với normalized coordinates | Box bị co/phóng sai | Lưu kích thước ảnh và đơn vị tọa độ |
| Nhầm VOC 1-based inclusive với zero-based | Box lệch 1 pixel | Chuyển đổi theo schema nguồn, chỉ làm một lần |
| Đảo width/height hoặc x/y | Box/mask bị lệch | Quy định `[H,W]` của array và `(W,H)` của image API |
| Resize ảnh nhưng không resize box/mask | Input–target không đồng bộ | Dùng transform đồng bộ |
| Resize mask bằng bilinear | Xuất hiện class ID không hợp lệ | Dùng nearest-neighbor cho mask rời rạc |
| Flip ảnh nhưng không flip box/mask | Target ngược vị trí | Dùng cùng tham số transform cho mọi thành phần |
| Crop làm mất đối tượng nhưng giữ box cũ | Annotation sai | Clip/recompute và lọc instance theo chính sách |
| Dùng class ID 0 không thống nhất | Background/foreground bị đảo | Lưu mapping class và quy tắc từng framework |
| Gộp instance cùng lớp thành semantic mask | Mất danh tính đối tượng | Dùng stacked masks hoặc instance ID map |
| Xem ignore là background | Loss/metric tính cả vùng không biết | Dùng ignore index và mask hợp lệ |
| Polygon/RLE decode sai thứ tự | Mask sai vị trí hoặc hình dạng | Dùng decoder theo đúng schema |
| `area` không khớp mask | Metric theo kích thước bị sai | Tính area từ annotation theo quy tắc đã chọn |
| Box rỗng hoặc zero-area | Lỗi matcher/loss hoặc mẫu không hợp lệ | Validate sau transform |
| Chia ảnh/frame cùng nguồn vào train và test | Rò rỉ dữ liệu | Chia theo video, sản phẩm, camera hoặc thực thể |
| Chỉ kiểm tra vài ảnh đẹp | Không phát hiện lỗi có hệ thống | Audit theo class, size, source và edge cases |

## 22. Quy trình xây dựng annotation pipeline

Một quy trình có thể áp dụng:

1. **Chốt taxonomy:** tên lớp, class ID, background, ignore, class cha/con.
2. **Chốt đơn vị annotation:** image, object instance, pixel, segment hoặc track.
3. **Viết guideline:** box biên, occlusion, truncation, crowd, difficult và ranh giới mask.
4. **Chọn schema lưu trữ:** COCO/VOC/YOLO/custom; ghi rõ coordinate convention.
5. **Tạo converter:** chuyển sang format nội bộ thống nhất, giữ image ID, annotation ID và provenance.
6. **Validate tự động:** shape, range, class mapping, box-mask alignment, file existence.
7. **Audit trực quan:** lấy mẫu có phân tầng và xem cả trường hợp lỗi/hiếm.
8. **Chia dữ liệu:** theo thực thể, video, camera hoặc thời gian trước khi tạo biến thể augmentation.
9. **Biến đổi đồng bộ:** image, boxes, masks, keypoints và metadata đi cùng transform.
10. **Tạo target model:** đúng shape/dtype/label convention của framework.
11. **Kiểm tra một batch:** forward, loss hữu hạn, visualized predictions và target.
12. **Đóng phiên bản:** lưu schema, class mapping, manifest, converter và version dataset.

## 23. Bài tập thực hành

### Bài A — Chuyển đổi bounding box

Một ảnh có kích thước \(W=800\), \(H=600\). Box theo XYXY là:

\[
(x_1,y_1,x_2,y_2)=(120,90,420,390).
\]

Hãy tính:

1. XYWH.
2. CXCYWH.
3. CXCYWH chuẩn hóa theo kích thước ảnh.
4. Nếu resize ảnh về 400×300, box XYXY mới là gì?

### Bài B — Flip và crop

Ảnh rộng 640 pixel có box XYXY `[100, 40, 300, 200]`.

1. Tính box sau horizontal flip.
2. Crop ảnh với `left=50`, `top=20`, kích thước crop 400×300. Tính box sau crop trước khi clip.
3. Vì sao cần kiểm tra box sau crop?

### Bài C — Phân biệt mask

Một ảnh có hai chiếc xe và một người.

1. Semantic mask cần bao nhiêu class ID (không tính ignore)?
2. Instance segmentation cần bao nhiêu instance mask?
3. Nếu hai xe cùng class, instance ID và class ID khác nhau thế nào?
4. Panoptic segmentation bổ sung ý nghĩa gì so với semantic mask?

### Bài D — Chọn format annotation

Một nhóm có 10.000 ảnh, mỗi ảnh có nhiều box và polygon mask. Họ muốn dùng COCO JSON và huấn luyện Mask R-CNN.

Hãy nêu các trường cốt lõi cần có trong `images`, `annotations`, `categories`; chỉ ra quy ước bbox; giải thích `segmentation`, `area`, `iscrowd` và class ID khi chuyển sang target PyTorch.

### Bài E — PyTorch target

Một ảnh kích thước 200×300 có hai instance. Hãy nêu shape/dtype của `boxes`, `labels`, `masks`, `area`, `iscrowd` cho target kiểu torchvision Mask R-CNN. Nếu ảnh không có đối tượng, shape của `boxes` và `labels` là gì?

### Bài F — Semantic segmentation target

Một bài toán có 4 lớp, ảnh 256×256. Model trả logits `[B,4,256,256]`.

1. Shape và dtype của target phù hợp với `CrossEntropyLoss` là gì?
2. Nếu pixel 255 là ignore, cần cấu hình loss ra sao?
3. Vì sao không nên resize integer mask bằng bilinear interpolation?

### Bài G — Kiểm tra chất lượng annotation

Sau augmentation crop, một instance bị cắt khỏi ảnh nhưng pipeline vẫn giữ box cũ và mask gốc. Hãy giải thích lỗi và nêu quy trình xử lý đồng bộ. Đưa ra ít nhất ba phép kiểm tra tự động nên chạy trước train.

## 24. Tự đối chiếu

**Bài A:** width = \(420-120=300\), height = \(390-90=300\). XYWH = `[120,90,300,300]`; tâm = `[270,240]`; CXCYWH = `[270,240,300,300]`. Chuẩn hóa: `[270/800, 240/600, 300/800, 300/600]` = `[0.3375, 0.4, 0.375, 0.5]`. Resize về 400×300 có \(s_x=s_y=0.5\), box mới `[60,45,210,195]`.

**Bài B:** sau flip ngang \(W=640\), \(x'_1=640-300=340\), \(x'_2=640-100=540\); y không đổi, box `[340,40,540,200]`. Sau crop, trừ offset: `[100,20,250,180]`. Box nằm trong crop 400×300 nên không cần clip thêm trong ví dụ. Cần kiểm tra vì crop khác có thể cắt một phần hoặc toàn bộ đối tượng, làm box rỗng/ngoài biên và phải đồng bộ mask/label.

**Bài C:** có ba class ID nếu gồm background, car, person (không tính ignore). Có ba instance mask: xe 1, xe 2, người. Hai xe có cùng class ID nhưng instance ID khác nhau. Panoptic segmentation phân biệt các instance của thing và các segment stuff, đồng thời gán segment ID cho pixel.

**Bài D:** `images` cần `id`, `file_name`, `width`, `height`; `annotations` cần `id`, `image_id`, `category_id`, `bbox`, `segmentation`, `area`, `iscrowd`; `categories` cần `id`, `name`. COCO bbox là XYWH pixel; polygon hoặc RLE nằm trong `segmentation`; `area` là diện tích annotation segmentation theo schema; `iscrowd` biểu thị crowd region. Khi tạo target torchvision, map `category_id` sang class ID foreground theo quy ước model (thường bắt đầu từ 1), chuyển box sang XYXY float32, mask thành `[N,H,W]` uint8.

**Bài E:** `boxes`: float32 `[2,4]`; `labels`: int64 `[2]`; `masks`: uint8 `[2,200,300]`; `area`: float32 `[2]`; `iscrowd`: int64 `[2]`. Ảnh rỗng có `boxes` shape `[0,4]`, `labels` shape `[0]`; các trường tùy chọn khác nếu model/evaluator yêu cầu cũng phải là tensor rỗng đúng shape.

**Bài F:** target có shape `[B,256,256]`, dtype `torch.long`, mỗi pixel là class ID 0–3 hoặc ignore. Dùng `CrossEntropyLoss(ignore_index=255)`. Bilinear nội suy giá trị trung gian giữa ID lớp, tạo ID không tồn tại; nearest-neighbor giữ nguyên giá trị rời rạc.

**Bài G:** box/mask không còn khớp ảnh sau crop, khiến mô hình học target sai và metric bị sai. Cần áp crop cùng tham số lên ảnh/mask, tịnh tiến box theo offset, clip vào biên, loại instance không còn vùng hợp lệ và lọc đồng bộ labels/IDs/area. Kiểm tra tối thiểu: tọa độ hữu hạn/nằm trong ảnh, box có width/height dương, số labels/masks khớp số box, mask đúng kích thước ảnh và class ID thuộc mapping.

## 25. Ghi nhớ

- **Bounding box** biểu diễn vùng chữ nhật; phải ghi rõ XYXY, XYWH hay CXCYWH, pixel hay normalized và quy ước biên.
- **Semantic mask** gán class cho từng pixel; **instance mask** tách từng đối tượng; **panoptic annotation** kết hợp thing instances và stuff segments.
- **Class ID** mô tả loại đối tượng; **instance ID** định danh một đối tượng cụ thể; background và ignore có ý nghĩa khác nhau.
- **Polygon, RLE và raster mask** là các cách lưu hình dạng khác nhau; decoder phải theo đúng schema và quy ước thứ tự.
- **COCO, Pascal VOC và YOLO** có cấu trúc và quy ước khác nhau; chuyển đổi cần giữ class mapping, kích thước ảnh và metadata.
- Resize/crop/flip/rotate/padding phải biến đổi **ảnh, box, mask và keypoints đồng bộ**; mask rời rạc dùng nearest-neighbor.
- PyTorch detection thường nhận list ảnh và list target; box `[N,4]` float32 XYXY, labels `[N]` int64 và masks `[N,H,W]` khi dùng instance segmentation.
- Annotation cần validator tự động, audit trực quan và quy tắc gán nhãn thống nhất trước huấn luyện.
- Metric box/mask phụ thuộc trực tiếp chất lượng annotation, quy tắc matching và đơn vị đánh giá.

Một pipeline detection/segmentation đáng tin cậy bắt đầu từ **annotation có định nghĩa rõ ràng và nhất quán**. Khi box, mask, class và instance ID được biểu diễn đúng, mô hình mới có thể học vị trí và hình dạng đối tượng một cách có ý nghĩa, còn kết quả đánh giá mới phản ánh đúng chất lượng thực tế.
