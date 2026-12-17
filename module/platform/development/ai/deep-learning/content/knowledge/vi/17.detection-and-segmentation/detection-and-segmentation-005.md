# Feature pyramid và phát hiện đối tượng ở nhiều tỷ lệ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao một detector cần xử lý vật thể có kích thước rất khác nhau trong cùng ảnh.
2. Phân biệt image pyramid với feature pyramid; giải thích vai trò của feature stride, receptive field và mức độ ngữ nghĩa ở từng tầng.
3. Mô tả **Feature Pyramid Network (FPN)** qua nhánh bottom-up, top-down, lateral connection và phép làm mượt feature map.
4. Tính shape của các mức P2–P6, hiểu cách gán object/anchor hoặc phạm vi hồi quy cho từng mức.
5. So sánh cách kết hợp đa tỷ lệ trong Faster R-CNN/RPN, RetinaNet, detector anchor-free và RoI-based detector.
6. Phân tích đánh đổi giữa vật thể nhỏ/lớn, độ phân giải, số mức pyramid, chi phí bộ nhớ và tốc độ.
7. Dùng PyTorch dựng một FPN tối giản, kiểm tra shape và xác định các lỗi thường gặp khi kết hợp feature map.

Bài thuộc chương **Phát hiện và phân đoạn** của module **AI_DEEP_LEARNING**. Module tập trung thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị; so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu qua kết quả thực nghiệm. Trong phát hiện đối tượng, cùng một ảnh có thể chứa vật thể rất nhỏ ở xa, vật thể lớn ở gần và nhiều vật thể có kích thước trung gian. Feature pyramid giúp detector khai thác đặc trưng ở nhiều độ phân giải để định vị và phân loại các vật thể đó.

> **Ý chính:** Tầng nông thường giữ chi tiết không gian tốt nhưng ngữ nghĩa còn yếu; tầng sâu có ngữ nghĩa mạnh hơn nhưng feature map thô hơn. FPN kết hợp thông tin ngữ nghĩa từ trên xuống với chi tiết định vị từ các tầng ngang, tạo nhiều mức feature map để phát hiện vật thể ở các tỷ lệ khác nhau.

## 1. Vì sao phát hiện đối tượng cần nhiều tỷ lệ?

Một ảnh có thể chứa:

- Vật thể nhỏ: biển báo ở xa, người ở cuối hành lang, chi tiết lỗi trên dây chuyền.
- Vật thể vừa: người hoặc phương tiện ở khoảng cách trung bình.
- Vật thể lớn: xe gần camera, động vật chiếm phần lớn khung hình.
- Nhiều vật thể cùng loại nhưng kích thước khác nhau hoặc chồng lấn.

Một feature map duy nhất thường gặp hai khó khăn:

1. Nếu feature map có độ phân giải thấp, vật thể nhỏ có thể chỉ chiếm một vài ô hoặc biến mất sau các bước downsampling.
2. Nếu chỉ dùng feature map độ phân giải cao ở tầng nông, mô hình có nhiều chi tiết cục bộ nhưng ngữ cảnh/ngữ nghĩa có thể chưa đủ mạnh để phân biệt đối tượng với nền.

Do đó, detector thường cần kết hợp các mức đặc trưng có **stride và receptive field khác nhau**. Pyramid cho phép head dự đoán trên nhiều mức, hoặc gom đặc trưng đa mức cho từng vùng đề xuất.

### 1.1. Ví dụ trực quan về vật thể và stride

Giả sử ảnh đầu vào có chiều rộng 640 pixel:

- Feature map stride 4 có 160 vị trí theo chiều rộng.
- Feature map stride 8 có 80 vị trí.
- Feature map stride 16 có 40 vị trí.
- Feature map stride 32 có 20 vị trí.
- Feature map stride 64 có 10 vị trí.

Một vật thể rộng 12 pixel chiếm khoảng 3 ô ở stride 4, 1,5 ô ở stride 8 và chưa tới một ô ở stride 16. Nếu chỉ dự đoán trên stride 32, chi tiết của vật thể này rất khó bảo toàn.

Stride không phải kích thước vật thể tối thiểu tuyệt đối mà mô hình có thể phát hiện. Receptive field, feature representation, head, dữ liệu huấn luyện và chất lượng ảnh đều ảnh hưởng. Tuy vậy, ví dụ cho thấy vì sao các mức stride nhỏ hữu ích với vật thể nhỏ.

## 2. Feature hierarchy: độ phân giải, ngữ nghĩa và receptive field

Trong CNN phân cấp, mỗi stage thường giảm kích thước không gian và tăng số kênh:

| Stage | Stride thường gặp | Độ phân giải tương đối | Đặc tính thường thấy |
|---|---:|---|---|
| C2 | 4 | Cao | Chi tiết cạnh, texture, vị trí tốt; ngữ nghĩa còn thấp hơn. |
| C3 | 8 | Khá cao | Kết hợp chi tiết với đặc trưng cấp trung gian. |
| C4 | 16 | Trung bình | Ngữ nghĩa mạnh hơn, receptive field lớn hơn. |
| C5 | 32 | Thấp | Ngữ nghĩa và ngữ cảnh mạnh, định vị không gian thô hơn. |

Tên C2–C5 thường dùng cho các stage của backbone. Chúng không phải tên bắt buộc của mọi kiến trúc; cần xem stride thực tế của backbone.

### 2.1. Stride và receptive field không giống nhau

- **Feature stride** cho biết khoảng cách giữa hai vị trí kề nhau trên feature map tương ứng bao nhiêu pixel ở ảnh đầu vào.
- **Receptive field** cho biết vùng đầu vào có thể ảnh hưởng tới một activation.

Hai tầng có thể có stride bằng nhau nhưng receptive field khác nhau. Dilation, kernel, pooling và cấu trúc mạng đều ảnh hưởng receptive field.

Một feature map stride 16 không chỉ "nhìn thấy" một ô 16 × 16; mỗi activation có thể tổng hợp thông tin từ vùng đầu vào rộng hơn nhiều. Stride mô tả độ lấy mẫu không gian, không mô tả toàn bộ ngữ cảnh.

### 2.2. Đánh đổi giữa tầng nông và tầng sâu

- Tầng nông: định vị biên, góc và texture tốt hơn; dễ nhạy với nhiễu hoặc hoa văn nền.
- Tầng sâu: ngữ nghĩa mạnh và ngữ cảnh rộng hơn; vị trí có thể kém chi tiết do downsampling.
- Kết hợp đa tầng: tận dụng cả ngữ nghĩa lẫn chi tiết, nhưng cần căn chỉnh kích thước, số kênh và phân phối đặc trưng.

Đây là động lực cho FPN và các kiến trúc feature fusion khác.

## 3. Image pyramid và feature pyramid

### 3.1. Image pyramid

Image pyramid tạo nhiều phiên bản ảnh ở kích thước khác nhau:

\[
I_0,\ I_1=\operatorname{Resize}(I_0,\alpha_1),\
I_2=\operatorname{Resize}(I_0,\alpha_2),\ldots
\]

Detector chạy backbone trên từng ảnh hoặc từng scale. Ảnh nhỏ giúp xử lý vật thể lớn trong hệ tọa độ ít tốn chi phí hơn; ảnh lớn giúp vật thể nhỏ chiếm nhiều pixel hơn.

**Ưu điểm:** thay đổi trực tiếp độ phân giải dữ liệu mà backbone quan sát; hữu ích khi cần tăng độ phân giải cho vật thể rất nhỏ hoặc kiểm tra robustness theo scale.

**Nhược điểm:** phải chạy backbone nhiều lần, tốn compute/bộ nhớ và tăng latency. Khi train và inference dùng nhiều scale, cần quản lý phép biến đổi box/mask giữa các hệ tọa độ.

### 3.2. Feature pyramid

Feature pyramid tạo các feature map ở nhiều stride từ **một lần hoặc một pipeline backbone**, rồi kết hợp chúng để tạo biểu diễn đa tỷ lệ. FPN là ví dụ tiêu biểu.

**Ưu điểm:** tái sử dụng các feature của backbone; có thể cung cấp đặc trưng giàu ngữ nghĩa ở cả mức độ phân giải cao và thấp với chi phí thấp hơn việc chạy backbone riêng cho mỗi image scale.

**Nhược điểm:** thêm phép fusion, activation và bộ nhớ; chất lượng phụ thuộc cách kết hợp tầng, head và cách gán object cho từng level.

| Tiêu chí | Image pyramid | Feature pyramid (FPN) |
|---|---|---|
| Đầu vào backbone | Nhiều ảnh đã resize | Thường một ảnh; lấy feature ở nhiều stage |
| Nơi tạo nhiều scale | Không gian ảnh | Không gian feature |
| Chi phí backbone | Có thể lặp nhiều lần | Tái sử dụng các stage của một backbone |
| Chi tiết vật thể nhỏ | Có thể tăng bằng ảnh đầu vào lớn | Có mức feature stride nhỏ hơn |
| Kết hợp ngữ nghĩa tầng sâu | Không tự có nếu không có feature fusion | Có qua top-down và lateral connections |
| Trường hợp phù hợp | Khi cần multi-scale inference hoặc độ phân giải ảnh thay đổi lớn | Detector cần nhiều mức feature với chi phí backbone hợp lý |

Hai cách không loại trừ nhau. Một hệ thống có thể dùng FPN trong backbone và vẫn chạy multi-scale inference trên nhiều kích thước ảnh.

## 4. Feature Pyramid Network (FPN)

FPN kết hợp một đường **bottom-up** của backbone với một đường **top-down** và các **lateral connections**.

### 4.1. Đường bottom-up

Backbone CNN tạo các feature:

\[
C_2,\ C_3,\ C_4,\ C_5
\]

với stride thường lần lượt là 4, 8, 16 và 32. Kích thước không gian giảm dần khi đi sâu.

### 4.2. Đường top-down

Bắt đầu từ feature sâu nhất, đưa feature mức trên về kích thước của tầng nông hơn bằng upsampling. Ví dụ:

\[
M_5=L_5(C_5),
\]

\[
M_l=L_l(C_l)+\operatorname{Upsample}(M_{l+1}),
\quad l\in\{4,3,2\}.
\]

Trong đó \(L_l\) là convolution 1 × 1 dùng để chiếu feature backbone về cùng số kênh. Phép cộng được thực hiện khi hai tensor đã có cùng shape.

### 4.3. Lateral connection

Lateral connection đưa feature từ backbone vào đường top-down. Nó giúp giữ thông tin không gian từ tầng nông và kết hợp với ngữ nghĩa được truyền từ tầng sâu.

Convolution 1 × 1 thường được dùng để chuyển số kênh của \(C_l\) về số kênh chung \(D\), ví dụ 256:

\[
L_l(C_l)=\operatorname{Conv}_{1\times1}(C_l).
\]

### 4.4. Convolution làm mượt

Sau phép cộng, một convolution 3 × 3 thường được dùng để tạo feature pyramid đầu ra:

\[
\boxed{P_l=\operatorname{Conv}_{3\times3}(M_l).}
\]

Convolution này giúp xử lý các hiệu ứng aliasing hoặc artefact do upsampling và phép cộng đặc trưng. Các mức P2–P5 thường có cùng số kênh \(D\), nhưng kích thước không gian khác nhau.

### 4.5. Sơ đồ FPN

~~~mermaid
flowchart BT
    C2["C2: stride 4"] --> L2["Conv 1×1"]
    C3["C3: stride 8"] --> L3["Conv 1×1"]
    C4["C4: stride 16"] --> L4["Conv 1×1"]
    C5["C5: stride 32"] --> L5["Conv 1×1"]
    L5 --> M5["M5"]
    M5 --> U4["Upsample ×2"]
    L4 --> A4["Add"]
    U4 --> A4
    A4 --> M4["M4"]
    M4 --> U3["Upsample ×2"]
    L3 --> A3["Add"]
    U3 --> A3
    A3 --> M3["M3"]
    M3 --> U2["Upsample ×2"]
    L2 --> A2["Add"]
    U2 --> A2
    A2 --> M2["M2"]
    M2 --> P2["Conv 3×3 → P2"]
    M3 --> P3["Conv 3×3 → P3"]
    M4 --> P4["Conv 3×3 → P4"]
    M5 --> P5["Conv 3×3 → P5"]
~~~

Sơ đồ chỉ mô tả cấu trúc cơ bản. Một số implementation thêm P6/P7, dùng stride-2 convolution, thay phép cộng bằng weighted fusion hoặc thay đổi số stage.

## 5. Ví dụ tính shape P2–P6

Giả sử ảnh đầu vào là \([B,3,640,640]\), backbone tạo:

- \(C_2:[B,256,160,160]\), stride 4.
- \(C_3:[B,512,80,80]\), stride 8.
- \(C_4:[B,1024,40,40]\), stride 16.
- \(C_5:[B,2048,20,20]\), stride 32.

FPN dùng số kênh chung \(D=256\). Các lateral và output convolutions không đổi kích thước không gian. Top-down upsample lần lượt 20 → 40 → 80 → 160.

| Level | Stride | Shape đầu ra |
|---|---:|---|
| P2 | 4 | \([B,256,160,160]\) |
| P3 | 8 | \([B,256,80,80]\) |
| P4 | 16 | \([B,256,40,40]\) |
| P5 | 32 | \([B,256,20,20]\) |
| P6 | 64 | \([B,256,10,10]\) |

P6 có thể được tạo bằng max pooling hoặc convolution stride 2 trên P5, tùy kiến trúc. Một số detector bắt đầu ở P3 thay vì P2 để giảm chi phí và thêm P7 cho vật thể rất lớn.

### 5.1. Tại sao cần nội suy về đúng shape?

Nếu kích thước input không chia hết cho các stride, feature map có thể là 81 × 81 ở một stage trong khi nhân đôi stage sâu hơn cho ra 80 × 80. Vì thế, implementation an toàn thường dùng phép nội suy với size bằng đúng shape không gian của feature đích, thay vì chỉ dùng scale factor bằng 2. Cần bảo đảm cùng chiều không gian trước phép cộng.

### 5.2. Căn chỉnh tọa độ

Upsampling thay đổi lưới lấy mẫu của feature. Dùng nearest hoặc bilinear có thể tạo khác biệt nhỏ ở feature và vị trí. Nếu dùng bilinear, tham số align_corners cũng ảnh hưởng cách nội suy. Với detector, phải nhất quán giữa feature extraction, head, box coordinate convention và cách map prediction về ảnh gốc.

## 6. P2–P6 đại diện cho tỷ lệ vật thể nào?

Một cách thiết kế phổ biến là dùng level có stride nhỏ cho vật thể nhỏ và level stride lớn cho vật thể lớn:

| Mức | Stride minh họa | Vai trò thường gặp |
|---|---:|---|
| P2 | 4 | Vật thể rất nhỏ/chi tiết mảnh; chi phí feature lớn. |
| P3 | 8 | Vật thể nhỏ. |
| P4 | 16 | Vật thể vừa. |
| P5 | 32 | Vật thể lớn. |
| P6 | 64 | Vật thể rất lớn hoặc receptive field rộng. |

Đây là quy tắc trực giác, không phải phép gán bắt buộc. Phạm vi kích thước thực tế phụ thuộc anchor sizes, regression ranges, head, input scale và cách huấn luyện.

### 6.1. Heuristic gán RoI vào level

Với detector dùng RoI, một heuristic kinh điển chọn level theo kích thước RoI:

\[
k=\left\lfloor
k_0+\log_2\left(\frac{\sqrt{wh}}{224}\right)
\right\rfloor,
\]

trong đó \(w,h\) là chiều rộng/cao RoI theo pixel, \(k_0\) là level tham chiếu. Sau đó clip \(k\) vào khoảng level FPN có sẵn.

Ví dụ với \(k_0=4\):

- RoI có \(\sqrt{wh}=224\) được ánh xạ gần level 4.
- RoI có kích thước đặc trưng 112 pixel dịch xuống một level.
- RoI có kích thước đặc trưng 448 pixel dịch lên một level.

Đây là heuristic cho một họ RoI-based detector, không phải công thức chung cho mọi kiến trúc. Detector anchor-based và anchor-free thường có quy tắc assignment riêng.

## 7. Kết hợp feature pyramid với anchor-based detector

### 7.1. Anchor là gì?

Anchor là các hộp tham chiếu đặt tại vị trí trên feature map, với nhiều kích thước và tỷ lệ khung hình. Mô hình dự đoán:

- Score phân loại: anchor có chứa object thuộc lớp nào hay background.
- Box regression: độ dịch chuyển và thay đổi kích thước so với anchor.

Trên mỗi level, anchor thường được thiết kế theo stride và scale phù hợp. Ví dụ một cấu hình minh họa có thể đặt anchor sizes tăng dần từ P2 đến P6, kết hợp các aspect ratios như 1:1, 1:2 và 2:1. Kích thước cụ thể phải được xác định theo phân phối box trong dataset.

### 7.2. Gán ground-truth box cho anchor

Một quy trình thường gặp:

1. Sinh anchors trên từng vị trí và level.
2. Tính IoU giữa anchor và ground-truth boxes.
3. Gán positive/negative theo ngưỡng IoU hoặc quy tắc đảm bảo mỗi ground truth có anchor dương.
4. Tính classification loss và regression loss trên các anchor được gán.
5. Lọc prediction bằng score threshold và Non-Maximum Suppression (NMS).

Các level giúp anchor có scale khác nhau phù hợp với kích thước object. Nhưng nếu anchor sizes/aspect ratios không khớp dataset, object nhỏ hoặc dài/mảnh có thể ít anchor dương, gây khó học.

### 7.3. FPN trong Faster R-CNN và RetinaNet

- **Faster R-CNN với FPN:** Region Proposal Network (RPN) có thể dự đoán proposal trên nhiều mức P2–P6. RoI được gán vào một level phù hợp để trích xuất feature bằng RoIAlign.
- **RetinaNet:** head phân loại và hồi quy box chạy trên nhiều mức pyramid, thường chia sẻ trọng số giữa các level. Focal Loss thường được dùng để giảm ảnh hưởng của số lượng anchor background áp đảo.

FPN tạo feature đa tỷ lệ; anchor assignment, head và loss quyết định mô hình học các đối tượng trên các mức đó như thế nào.

## 8. Feature pyramid với detector anchor-free

Anchor-free detector không cần sinh trước nhiều anchor box tại mỗi vị trí. Tuy nhiên, nhiều kiến trúc vẫn sử dụng feature pyramid để dự đoán vật thể theo scale.

### 8.1. Dự đoán theo điểm hoặc vị trí

Tại mỗi vị trí trên feature map, head có thể dự đoán:

- Class logits.
- Khoảng cách từ điểm đến bốn cạnh hộp \(l,t,r,b\).
- Centerness hoặc một score chất lượng localization.

Một vị trí được gán positive nếu nằm trong vùng phù hợp của ground-truth object theo quy tắc của detector. Mỗi level có thể được phân công một dải kích thước object hoặc dùng center sampling.

### 8.2. Regression range theo level

Một chiến lược là đặt dải kích thước object cho từng mức:

| Level | Regression range minh họa |
|---|---|
| P3 | Object nhỏ |
| P4 | Object nhỏ-vừa |
| P5 | Object vừa-lớn |
| P6 | Object lớn |
| P7 | Object rất lớn |

Giá trị biên phải được cấu hình theo đơn vị và quy ước của detector. Không dùng bảng này như một bộ ngưỡng mặc định; mục tiêu là tránh để mọi level học cùng một phân phối kích thước khiến assignment mơ hồ.

### 8.3. Ưu điểm và giới hạn

Anchor-free giảm số hyperparameter liên quan anchor và có thể đơn giản hóa quá trình gán hộp. Tuy nhiên, nó vẫn cần:

- Quy tắc gán positive/negative rõ ràng.
- Cân bằng loss giữa classification và regression.
- Xử lý nhiều vị trí nền và vật thể chồng lấn.
- Phân công object theo level hoặc cơ chế chọn điểm phù hợp.

Anchor-free không đồng nghĩa với "không cần feature pyramid".

## 9. Multi-scale RoI và các kiến trúc feature fusion khác

### 9.1. RoIAlign trên nhiều level

Với detector two-stage, proposal có kích thước khác nhau được đưa về feature map tương ứng rồi trích xuất tensor có kích thước cố định. RoIAlign lấy mẫu nội suy trên vùng RoI, giúp giảm sai lệch lượng tử hóa so với RoIPool.

Nếu gán RoI nhỏ lên P2/P3 và RoI lớn lên P4/P5, head nhận feature có độ phân giải phù hợp hơn với object. Quy tắc gán level cần thống nhất với stride và hệ tọa độ ảnh.

### 9.2. PANet và bottom-up path augmentation

FPN truyền ngữ nghĩa từ tầng sâu xuống tầng nông. PANet bổ sung đường bottom-up để tăng khả năng truyền thông tin định vị từ các mức nông lên mức sâu. Mục tiêu là rút ngắn đường truyền giữa các đặc trưng có độ phân giải khác nhau.

### 9.3. BiFPN

BiFPN sử dụng kết nối hai chiều và có thể học trọng số kết hợp các đầu vào ở nhiều mức. Một dạng fusion có trọng số chuẩn hóa:

\[
P_{\mathrm{out}}=
\frac{\sum_i w_i P_i}{\varepsilon+\sum_i w_i},
\qquad w_i\ge0.
\]

Các trọng số cho phép mô hình học mức đóng góp tương đối của từng nguồn feature. BiFPN có thể lặp nhiều lần để trao đổi thông tin giữa các level; đổi lại, số phép tính và bộ nhớ tăng.

### 9.4. Multi-scale feature trong Transformer detector

Một số detector dựa trên Transformer, như Deformable DETR, lấy feature từ nhiều mức và attention lấy mẫu tại các vị trí tham chiếu trên các level. Điều này giúp attention xử lý không gian đa tỷ lệ hiệu quả hơn so với chỉ dùng một feature map rất dài.

Các kiến trúc này có cơ chế fusion khác FPN cộng top-down, nhưng cùng mục tiêu khai thác thông tin ở nhiều độ phân giải.

## 10. Phát hiện vật thể nhỏ: vấn đề và giải pháp

Vật thể nhỏ thường khó phát hiện vì:

- Chiếm ít pixel, ít chi tiết và dễ bị mất sau downsampling.
- Dễ bị che khuất hoặc lẫn với texture nền.
- Box có sai số vài pixel nhưng IoU thay đổi lớn.
- Positive samples ít, mất cân bằng với số lượng vị trí background.
- Ảnh đầu vào bị resize xuống làm object càng nhỏ.

### 10.1. Dùng mức stride nhỏ

Thêm P2 hoặc dùng P3 có stride nhỏ hơn giúp vật thể nhỏ chiếm nhiều vị trí feature hơn. Tuy nhiên, feature map lớn làm tăng activation memory, số vị trí head phải dự đoán và có thể tăng false positives.

### 10.2. Tăng độ phân giải ảnh đầu vào

Resize ảnh lớn hơn có thể làm vật thể nhỏ chiếm nhiều pixel hơn, nhưng tăng chi phí gần theo diện tích:

\[
\text{Pixels}\propto H\times W.
\]

Tăng cả chiều cao và chiều rộng gấp 2 làm số pixel tăng khoảng 4 lần. Điều này ảnh hưởng backbone, FPN, head và batch size có thể chạy.

### 10.3. Tiling/cropping ảnh lớn

Với ảnh vệ tinh, ảnh y tế hoặc kiểm tra công nghiệp độ phân giải cao, có thể chia ảnh thành các crop/tiles:

1. Cắt ảnh thành vùng chồng lấn.
2. Chạy detector trên từng crop.
3. Đổi box về tọa độ ảnh gốc.
4. Hợp nhất prediction giữa các crop bằng NMS hoặc phương pháp phù hợp.

Tiling tăng khả năng quan sát vật thể nhỏ nhưng có thể cắt vật thể ở biên tile, tạo duplicate detections và tăng latency. Cần chọn overlap đủ để giảm cắt cụt và kiểm tra box được map đúng tọa độ.

### 10.4. Augmentation theo scale

Multi-scale training thay đổi kích thước ảnh hoặc scale object trong lúc huấn luyện. Điều này giúp mô hình gặp nhiều kích thước khác nhau, nhưng phải:

- Áp cùng phép biến đổi lên ảnh và box/mask.
- Giữ box hợp lệ sau crop/resize.
- Ghi rõ scale range và sampling distribution.
- Kiểm tra object nhỏ có bị biến mất sau resize/crop hay không.

## 11. Đánh giá detector theo kích thước vật thể

Không nên chỉ báo một mAP tổng thể. Với detector, nên báo metric theo kích thước:

- **AP_small:** chất lượng trên vật thể nhỏ.
- **AP_medium:** chất lượng trên vật thể trung bình.
- **AP_large:** chất lượng trên vật thể lớn.

Trong giao thức COCO phổ biến, phân nhóm theo diện tích object được định nghĩa xấp xỉ:

- Small: diện tích nhỏ hơn \(32^2\) pixel².
- Medium: từ \(32^2\) đến \(96^2\) pixel².
- Large: lớn hơn \(96^2\) pixel².

Phải dùng đúng định nghĩa của benchmark và cách evaluator tính area. Không tự đổi ngưỡng rồi so AP với kết quả COCO chuẩn.

### 11.1. AP và IoU thresholds

COCO AP phổ biến lấy trung bình AP qua IoU thresholds từ 0,50 đến 0,95 với bước 0,05. AP50 chỉ đo tại IoU 0,50; AP75 đo tại IoU 0,75. Một detector có AP50 cao nhưng AP75 thấp có thể phân loại/phát hiện đúng vùng tương đối nhưng box chưa đủ chính xác.

### 11.2. Báo cáo theo scale và theo nhóm

Một bảng đánh giá nên có:

| Nhóm | Số object | AP | Recall | Ghi chú |
|---|---:|---:|---:|---|
| Small | số đo thực | số đo thực | số đo thực | Kích thước, blur, occlusion. |
| Medium | số đo thực | số đo thực | số đo thực | Các điều kiện dữ liệu đại diện. |
| Large | số đo thực | số đo thực | số đo thực | Box lớn, truncation hoặc crop. |

Các ô phải điền bằng kết quả thực nghiệm. Nếu nhóm nhỏ có quá ít object, ghi rõ độ bất định và tránh kết luận mạnh.

Ngoài AP theo size, cần xem recall theo số proposal, false positives trên ảnh, latency, throughput và peak memory. Một mô hình cải thiện AP_small nhưng chậm hơn nhiều có thể không phù hợp thiết bị triển khai.

## 12. Ước lượng chi phí của feature pyramid

Giả sử P2–P5 đều có \(D=256\) kênh, feature map trên ảnh 640 × 640:

\[
160^2+80^2+40^2+20^2
=25.600+6.400+1.600+400
=34.000
\]

vị trí không gian trên mỗi ảnh.

Tổng số phần tử của bốn feature map:

\[
34.000\times256=8.704.000.
\]

Nếu lưu một bản float32 cho mỗi phần tử, dung lượng xấp xỉ:

\[
8.704.000\times4=34.816.000\ \text{bytes}
\approx33,2\ \text{MiB}.
\]

Đây chỉ là đầu ra của bốn level cho một ảnh; chưa tính intermediate tensors, gradient, backbone activations, head, batch và workspace. P2 thường chiếm phần lớn vị trí do độ phân giải cao.

### 12.1. Tham số của lateral và output convolutions

Với FPN bốn level, số kênh backbone lần lượt là 256, 512, 1024, 2048 và số kênh chung \(D=256\). Nếu mỗi lateral Conv1x1 và mỗi output Conv3x3 đều có bias:

\[
P_{\mathrm{lateral}}=
D(256+512+1024+2048)+4D
=984.064.
\]

\[
P_{\mathrm{output}}=
4(D\cdot D\cdot3\cdot3+D)
=2.360.320.
\]

Tổng hai nhóm convolution là 3.344.384 tham số. Con số thay đổi theo số level, số kênh, bias và implementation. Các phép upsampling/cộng không có tham số trainable.

### 12.2. Vì sao P2 đắt?

P2 có \(160\times160=25.600\) vị trí, bằng 75,3% tổng số vị trí của P2–P5 trong ví dụ:

\[
\frac{25.600}{34.000}\approx75,3\%.
\]

Nếu head chạy convolution trên mọi vị trí của mỗi level, P2 có thể chiếm phần lớn chi phí head và activation memory. Vì thế, thêm P2 có lợi cho vật thể nhỏ nhưng phải đo chi phí.

## 13. PyTorch: dựng một FPN tối giản

Ví dụ sau nhận bốn feature map C2–C5 theo thứ tự từ độ phân giải cao đến thấp. Các feature có số kênh khác nhau được chiếu về out_channels, kết hợp top-down bằng phép cộng và qua convolution 3 × 3.

~~~python
import torch
from torch import nn
from torch.nn import functional as F


class SimpleFPN(nn.Module):
    def __init__(self, in_channels_list, out_channels=256):
        super().__init__()
        self.lateral_convs = nn.ModuleList([
            nn.Conv2d(c, out_channels, kernel_size=1)
            for c in in_channels_list
        ])
        self.output_convs = nn.ModuleList([
            nn.Conv2d(
                out_channels, out_channels, kernel_size=3, padding=1
            )
            for _ in in_channels_list
        ])
        self.p6 = nn.Conv2d(
            out_channels, out_channels, kernel_size=3,
            stride=2, padding=1
        )

    def forward(self, features):
        # features = [C2, C3, C4, C5], high resolution -> low resolution
        if len(features) != len(self.lateral_convs):
            raise ValueError("Số feature map không khớp cấu hình FPN")

        laterals = [
            conv(feature)
            for conv, feature in zip(self.lateral_convs, features)
        ]

        # Top-down: nội suy về đúng H,W của lateral kế tiếp.
        for i in range(len(laterals) - 1, 0, -1):
            upsampled = F.interpolate(
                laterals[i],
                size=laterals[i - 1].shape[-2:],
                mode="nearest",
            )
            laterals[i - 1] = laterals[i - 1] + upsampled

        pyramid = [
            conv(feature)
            for conv, feature in zip(self.output_convs, laterals)
        ]
        p6 = self.p6(pyramid[-1])
        return {
            "p2": pyramid[0],
            "p3": pyramid[1],
            "p4": pyramid[2],
            "p5": pyramid[3],
            "p6": p6,
        }


# Giả lập feature từ backbone cho ảnh 640 x 640.
batch_size = 2
c2 = torch.randn(batch_size, 256, 160, 160)
c3 = torch.randn(batch_size, 512, 80, 80)
c4 = torch.randn(batch_size, 1024, 40, 40)
c5 = torch.randn(batch_size, 2048, 20, 20)

fpn = SimpleFPN(
    in_channels_list=[256, 512, 1024, 2048],
    out_channels=256,
)
outputs = fpn([c2, c3, c4, c5])

for name, tensor in outputs.items():
    print(name, tuple(tensor.shape))
~~~

Shape kỳ vọng:

~~~text
p2 (2, 256, 160, 160)
p3 (2, 256, 80, 80)
p4 (2, 256, 40, 40)
p5 (2, 256, 20, 20)
p6 (2, 256, 10, 10)
~~~

Đây là FPN tối giản để minh họa shape và fusion. Nó chưa có detection head, anchor generator, label assignment, loss, box decoder hoặc NMS. Trong code thực tế, tên stage và số lượng feature map cần được lấy từ backbone đang dùng; không mặc định mọi backbone đều trả đúng C2–C5 như ví dụ.

### 13.1. Kiểm tra shape trước phép cộng

~~~python
for i in range(len(laterals) - 1, 0, -1):
    assert laterals[i - 1].shape[1] == laterals[i].shape[1]
    up = F.interpolate(
        laterals[i], size=laterals[i - 1].shape[-2:], mode="nearest"
    )
    assert up.shape == laterals[i - 1].shape
    laterals[i - 1] = laterals[i - 1] + up
~~~

Trong một implementation hoàn chỉnh, có thể thêm kiểm tra batch size, dtype, device và thứ tự level. Nếu backbone trả feature ở thứ tự C5, C4, C3, C2 mà code giả định C2, C3, C4, C5, phép fusion sẽ sai dù một số shape vẫn có thể broadcast.

## 14. Các lỗi thường gặp khi xây dựng multi-scale detector

| Lỗi | Hậu quả | Cách kiểm tra |
|---|---|---|
| Cộng hai feature map khác H/W | Runtime error hoặc broadcast ngoài ý muốn ở chiều có kích thước 1. | In shape từng lateral và tensor upsample. |
| Dùng sai thứ tự C2–C5 | Ngữ nghĩa và độ phân giải bị kết hợp sai. | Ghi stride thực của từng stage, không chỉ dựa tên biến. |
| Gán anchor size không phù hợp | Object có ít positive anchors hoặc assignment mất cân bằng. | Thống kê width/height/area và positive matches theo level. |
| Chỉ dùng level sâu | Vật thể nhỏ mất chi tiết. | Báo AP_small/Recall_small và kiểm tra stride. |
| Thêm quá nhiều level | Tăng memory, compute và false positives nền. | Ablation từng level, đo latency/VRAM. |
| Box không đổi về tọa độ ảnh gốc | Localization và IoU sai khi resize/letterbox/crop. | Kiểm tra forward/inverse transform bằng box mẫu. |
| Chọn threshold/NMS không nhất quán | So sánh detector không công bằng. | Ghi confidence threshold, NMS IoU và max detections. |
| Chỉ báo mAP tổng | Che mất hiệu năng vật thể nhỏ/lớn. | Báo AP_small/medium/large cùng support. |
| Dùng interpolation không nhất quán | Feature alignment thay đổi giữa train/inference. | Ghi mode, size và align_corners nếu có. |
| Dùng multi-scale test nhưng không tính chi phí | Latency/throughput bị đánh giá thiếu. | Đo toàn bộ số lần chạy backbone và hậu xử lý. |

## 15. Thiết kế thí nghiệm chọn feature levels

Để xác định FPN cần P2–P6 hay một tập level gọn hơn, thiết kế ablation:

| Thí nghiệm | Feature levels | Câu hỏi |
|---|---|---|
| A | P3–P5 | Baseline cho vật thể nhỏ-vừa-lớn. |
| B | P2–P5 | P2 có cải thiện AP_small đủ bù chi phí không? |
| C | P3–P6 | P6 có giúp vật thể lớn hoặc receptive field rộng không? |
| D | P2–P6 | Toàn bộ mức có cải thiện chất lượng tổng thể không? |

Giữ cùng backbone, dữ liệu, augmentation, optimizer, training budget, threshold/NMS và evaluator. Khi bỏ một level, phải điều chỉnh head/assignment tương ứng và ghi rõ thay đổi.

### 15.1. Metric và tài nguyên cần ghi

- AP@[.50:.95], AP50, AP75.
- AP_small, AP_medium, AP_large và số object trong mỗi nhóm.
- Recall theo size, số false positives/ảnh và số detections trung bình.
- Latency batch 1, throughput ở batch triển khai, peak GPU memory.
- Số tham số, MACs/FLOPs ước tính và kích thước input.
- Kết quả theo seed hoặc khoảng tin cậy nếu chênh lệch nhỏ.

Không kết luận P2 tốt hơn chỉ vì AP_small tăng trên một seed nếu latency tăng quá giới hạn hoặc AP tổng giảm mạnh.

### 15.2. Kiểm soát điều kiện so sánh

Nếu tăng độ phân giải ảnh cùng lúc với thêm P2, không thể biết cải thiện đến từ đâu. Nên tách thí nghiệm:

1. Cố định input size, thay feature levels.
2. Cố định feature levels, thay input size.
3. Nếu cần, thử kết hợp sau khi đã hiểu tác động riêng.

Tương tự, multi-scale training, anchor size, regression range và loss weighting là các yếu tố riêng; thay nhiều yếu tố cùng lúc làm khó giải thích kết quả.

## 16. Bài tập tự kiểm tra

### Bài 1 — Tính feature stride và shape

Ảnh đầu vào có kích thước 512 × 512. Backbone tạo feature ở stride 4, 8, 16 và 32.

1. Tính H × W của C2, C3, C4, C5.
2. Nếu FPN dùng 128 kênh ở mỗi level, viết shape đầy đủ với batch size 4.
3. P6 tạo bằng stride-2 convolution từ P5 có kích thước bao nhiêu?

### Bài 2 — Stride và vật thể nhỏ

Một vật thể rộng 20 pixel trong ảnh 640 pixel.

1. Nó chiếm xấp xỉ bao nhiêu ô theo chiều rộng ở stride 4, 8, 16 và 32?
2. Vì sao stride 32 có thể bất lợi?
3. Nêu hai cách cải thiện khả năng phát hiện vật thể nhỏ và một đánh đổi của mỗi cách.

### Bài 3 — Hiểu phép fusion của FPN

Cho C3 có shape \([2,512,80,80]\), C4 có shape \([2,1024,40,40]\), số kênh FPN là 256.

1. Shape sau lateral Conv1x1 của C3 và C4?
2. Shape của C4 sau upsample về C3?
3. Phép cộng tạo ra shape nào?
4. Vì sao phải chiếu cả hai feature về cùng số kênh trước khi cộng?

### Bài 4 — Parameter count của FPN

Một FPN có 4 lateral convolutions với input channels [256, 512, 1024, 2048], output channels 256, kernel 1 × 1; 4 output convolutions 256 → 256, kernel 3 × 3. Tất cả có bias.

1. Tính số tham số lateral.
2. Tính số tham số output convolutions.
3. Tính tổng.
4. Upsampling và phép cộng có tham số học được không?

### Bài 5 — Gán object cho level

Một detector dùng P2–P5. Một RoI có kích thước đặc trưng \(\sqrt{wh}=112\) pixel, heuristic \(k=\lfloor k_0+\log_2(\sqrt{wh}/224)\rfloor\) với \(k_0=4\).

1. Tính level trước khi clip.
2. Giải thích vì sao RoI nhỏ được đưa về level có stride nhỏ hơn.
3. Heuristic này có phải quy tắc chung cho anchor-free detector không?

### Bài 6 — Đánh giá theo kích thước

Một detector đạt AP tổng 0,42, AP_small 0,12, AP_medium 0,39 và AP_large 0,61.

1. Mô hình có vẻ yếu nhất ở nhóm nào?
2. Nêu ba giả thuyết kỹ thuật có thể kiểm tra.
3. Đề xuất hai metric/tài nguyên cần theo dõi khi thử thêm P2.

### Bài 7 — Chọn image pyramid hay feature pyramid

Một hệ thống kiểm tra ảnh công nghiệp 4000 × 3000 có lỗi rất nhỏ, GPU có giới hạn bộ nhớ và latency.

1. Nêu lợi ích của FPN.
2. Khi nào tiling hoặc image pyramid có thể cần thiết?
3. Đề xuất protocol so sánh công bằng giữa FPN, tăng input resolution và tiling.

### Bài 8 — Thiết kế ablation

Thiết kế thí nghiệm so sánh P3–P5, P2–P5 và P3–P6:

1. Liệt kê các biến cần giữ cố định.
2. Ghi ít nhất năm metric cần đo.
3. Nêu cách xử lý nếu AP_small tăng nhưng latency hoặc VRAM vượt giới hạn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** C2: 128 × 128; C3: 64 × 64; C4: 32 × 32; C5: 16 × 16. Với B=4 và 128 kênh, shape lần lượt [4,128,128,128], [4,128,64,64], [4,128,32,32], [4,128,16,16]. P6 stride 64: 8 × 8.

**Bài 2.** Vật thể 20 pixel chiếm khoảng 5, 2,5, 1,25 và 0,625 ô ở stride 4, 8, 16, 32. Ở stride 32, chi tiết có thể bị nén dưới một vị trí feature. Cải thiện: thêm P2/giảm stride (tăng memory/head cost), tăng input resolution hoặc tiling (tăng compute/latency và xử lý tọa độ/crop).

**Bài 3.** Sau lateral: C3 thành [2,256,80,80], C4 thành [2,256,40,40]. Upsample C4 thành [2,256,80,80]. Cộng với lateral C3 cho [2,256,80,80]. Cần cùng số kênh và không gian để cộng phần tử tương ứng.

**Bài 4.** Lateral \(=256(256+512+1024+2048)+4(256)=984.064\). Output \(=4(256\cdot256\cdot9+256)=2.360.320\). Tổng \(=3.344.384\). Upsampling và phép cộng không có tham số học được.

**Bài 5.** \(k=\lfloor4+\log_2(112/224)\rfloor=\lfloor3\rfloor=3\), tức P3 trước khi clip. RoI nhỏ cần feature map có stride nhỏ để giữ chi tiết. Đây là heuristic RoI-based, không phải quy tắc chung cho anchor-free.

**Bài 6.** AP_small thấp nhất. Kiểm tra input resolution/resize, stride thấp nhất, anchor/assignment hoặc regression range, chất lượng nhãn box nhỏ, blur/occlusion và số positive. Khi thử P2, đo AP_small/Recall_small, AP tổng, latency và peak VRAM.

**Bài 7.** FPN tái sử dụng feature nhiều stage và cung cấp nhiều stride mà không phải chạy backbone cho từng scale. Tiling phù hợp ảnh quá lớn hoặc lỗi nhỏ cần giữ pixel; image pyramid hữu ích khi cần quan sát nhiều độ phân giải. So sánh cùng tập test, split, preprocessing, threshold/NMS và phần cứng; báo AP theo size, latency toàn pipeline, throughput, VRAM và số crop/scale.

**Bài 8.** Giữ backbone, dữ liệu/split, input size, augmentation, optimizer, schedule, training budget, assignment/head và evaluator. Đo AP tổng, AP50, AP75, AP_small/medium/large, Recall, latency, throughput, VRAM và MACs. Nếu P2 vượt giới hạn, thử giảm input/batch, head nhẹ hơn hoặc chọn P3–P5; báo rõ đánh đổi và không chỉ giữ kết quả AP cao.

</details>

## 17. Checklist khi thiết kế feature pyramid

- [ ] Đã ghi shape và stride thực tế của từng stage backbone.
- [ ] Đã phân biệt feature stride với receptive field.
- [ ] Đã xác định feature levels cần dùng và lý do theo phân phối kích thước object.
- [ ] Lateral features có cùng số kênh trước khi fusion.
- [ ] Upsampling về đúng H × W của feature đích; kiểm tra alignment và thứ tự level.
- [ ] Detection head và assignment (anchor hoặc anchor-free) phù hợp từng level.
- [ ] Box/mask được biến đổi nhất quán giữa ảnh gốc, resized image, crop/tile và feature coordinates.
- [ ] Đánh giá AP_small/medium/large, support, Recall và false positives.
- [ ] Đo latency, throughput, peak memory và chi phí của toàn pipeline.
- [ ] Ablation chỉ thay các yếu tố đã xác định để giải thích được kết quả.
- [ ] Các ngưỡng, anchor sizes, regression ranges và threshold được ghi rõ trong cấu hình.

**Kết luận:** Feature pyramid tạo các biểu diễn ở nhiều độ phân giải để detector xử lý vật thể nhỏ, vừa và lớn trong cùng ảnh. FPN kết hợp feature sâu giàu ngữ nghĩa với feature nông giàu chi tiết bằng top-down upsampling và lateral connections. Hiệu quả cuối cùng còn phụ thuộc head, anchor/assignment, loss, input scale và dữ liệu. Vì vậy, lựa chọn P2–P6 cần dựa trên **phân bố kích thước vật thể, AP theo từng nhóm, latency và bộ nhớ** thay vì mặc định càng nhiều level càng tốt.
