# Lập data card và ghi nhận giới hạn của bộ dữ liệu

Trong deep learning, kiến trúc mạng và thuật toán tối ưu chỉ là một phần của kết quả. Chất lượng dữ liệu, nguồn thu thập, cách gán nhãn, cách chia tập và các giới hạn chưa được đo có thể quyết định mô hình **học được điều gì** và **có áp dụng được trong thực tế hay không**. Một mô hình có accuracy cao trên một tập dữ liệu bị rò rỉ hoặc không đại diện có thể hoạt động kém khi triển khai.

**Data card** là tài liệu có cấu trúc mô tả một bộ dữ liệu: nguồn gốc, mục đích, quy mô, schema, phân phối, quy trình thu thập và xử lý, quyền sử dụng, chất lượng, cách chia tập, giới hạn và các rủi ro đã biết. Data card cần được cập nhật theo phiên bản dữ liệu; nó không chỉ là một mô tả viết một lần trước khi huấn luyện.

Bài học thuộc chương **Dữ liệu và pipeline** trong module **AI_DEEP_LEARNING**. Những nguyên tắc này phục vụ việc **thiết kế, huấn luyện và đánh giá mạng nơ-ron cho ảnh, âm thanh, văn bản, chuỗi thời gian và đồ thị**; đồng thời giúp so sánh kiến trúc, cách học biểu diễn và phương pháp tối ưu trên những điều kiện thực nghiệm được ghi nhận rõ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mục đích của data card và phân biệt nó với báo cáo đánh giá model.
2. Lập data card có đủ danh tính phiên bản, nguồn dữ liệu, phạm vi sử dụng, schema, nhãn, phân phối, quy trình chia tập, kiểm soát chất lượng và giới hạn.
3. Đo những thống kê quan trọng bằng **số lượng và mẫu số rõ ràng**, thay vì dùng nhận xét chung như "cân bằng" hoặc "chất lượng tốt".
4. Phát hiện nguy cơ rò rỉ qua trùng mẫu, nhóm nguồn, thời gian, người dùng, người nói, đối tượng, hoặc cạnh đồ thị.
5. Ghi rõ **sự thật đã đo**, **giả định chưa kiểm chứng** và **thông tin chưa có**; không biến khoảng trống thành kết luận.
6. Chuyển mỗi giới hạn quan trọng thành kiểm tra dữ liệu, thiết kế split, metric, phép thử ngoài phân phối hoặc điều kiện dừng triển khai.
7. Quản lý sự thay đổi của dữ liệu qua phiên bản, bao gồm schema, phân phối nhãn và điều kiện thu thập.

## 2. Data card trả lời những câu hỏi nào?

Một data card tốt giúp người đọc hiểu:

- **Bộ dữ liệu này là gì?** Tên, định danh, phiên bản, đơn vị mẫu, kích thước, khoảng thời gian và người chịu trách nhiệm.
- **Dữ liệu đến từ đâu?** Hệ thống, thiết bị, nguồn công khai/nội bộ, phương pháp lấy mẫu và bằng chứng về quyền sử dụng.
- **Mỗi hàng hoặc mẫu có ý nghĩa gì?** Định dạng, cột, kiểu dữ liệu, đơn vị đo, nhãn và các giá trị thiếu.
- **Đại diện cho ai hoặc hoàn cảnh nào?** Thiết bị, nhóm người dùng, khu vực, ngôn ngữ, thời điểm, loại nguồn và tần suất lớp.
- **Được xử lý như thế nào?** Các phép lọc, làm sạch, chuẩn hóa, augmentation, gán nhãn và kiểm tra chất lượng.
- **Train/validation/test được tạo ra bằng cách nào?** Tỷ lệ, nhóm loại trừ, trật tự thời gian, seed, danh sách định danh và kiểm tra rò rỉ.
- **Sử dụng được tới đâu?** Trường hợp dự kiến, trường hợp không nên dùng, rủi ro, giới hạn, kiểm tra cần bổ sung và trạng thái phê duyệt.

Data card liên quan nhưng khác với các tài liệu sau:

| Tài liệu | Đối tượng mô tả | Câu hỏi trung tâm |
|---|---|---|
| **Data card** | Bộ dữ liệu và quy trình tạo/sử dụng dữ liệu | Dữ liệu phù hợp và có những giới hạn nào? |
| **Model card** | Mô hình, cách huấn luyện và đánh giá | Mô hình làm được gì, trên nhóm nào, với hiệu năng nào? |
| **Experiment report** | Một hoặc nhiều lần chạy thử nghiệm | Các cấu hình khác nhau cho kết quả gì trong cùng điều kiện? |
| **Data pipeline specification** | Quy trình xử lý dữ liệu | Các bước xử lý, kiểm tra và biến đổi được thực thi ra sao? |
| **Dataset manifest** | Danh sách tệp, định danh, hash, split | Chính xác những mẫu nào thuộc phiên bản dữ liệu này? |

Một dự án có thể liên kết nhiều model card và experiment report đến **cùng phiên bản data card**. Khi dữ liệu thay đổi, phải xác định các kết quả cũ còn có thể so sánh trực tiếp hay không.

## 3. Cấu trúc data card tối thiểu

Data card nên có các mục rõ ràng, có thể kiểm tra lại và gắn với nguồn bằng chứng. Bảng sau là khung thực hành:

| Mục | Nội dung bắt buộc hoặc nên có | Bằng chứng/đầu ra |
|---|---|---|
| Danh tính | Tên, ID, phiên bản, ngày cập nhật, chủ sở hữu, trạng thái | Registry, commit, mã phiên bản |
| Mục đích | Nhiệm vụ học máy, đơn vị dự đoán, đối tượng sử dụng | Đặc tả use case |
| Phạm vi & loại trừ | Trường hợp dự kiến và trường hợp cấm/không phù hợp | Điều kiện sử dụng |
| Nguồn & thu thập | Nơi lấy mẫu, thời gian, thiết bị, tiêu chí chọn/loại | Manifest, log thu thập |
| Quyền & quản trị | Quyền dùng dữ liệu, giấy phép/điều khoản, quyền riêng tư, thời hạn giữ | Hồ sơ cấp quyền và rà soát |
| Định dạng & schema | Kiểu đầu vào, shape, dtype, đơn vị, nhãn, metadata | Schema có kiểm thử |
| Gán nhãn | Hướng dẫn, người/công cụ gán nhãn, xử lý bất đồng, nhãn không chắc chắn | Annotation guideline, audit |
| Quy mô & thống kê | Số mẫu, số nhóm nguồn, số lớp, thiếu dữ liệu, thống kê từng nhóm | Báo cáo EDA có mẫu số |
| Tiền xử lý | Lọc, khử trùng, chuẩn hóa, tokenize, tạo cửa sổ, augmentation | Phiên bản pipeline |
| Chia tập | Quy tắc train/val/test, seed, nhóm hoặc mốc thời gian, kiểm tra leakage | Split manifest |
| Chất lượng | Tệp lỗi, nhãn sai, trùng mẫu, ngoại lai, phân phối nhóm | Kết quả kiểm tra tự động/thủ công |
| Giới hạn & rủi ro | Sai lệch, miền chưa quan sát, số liệu chưa có, hệ quả | Danh sách risk/limitation |
| Khuyến nghị đánh giá | Metric và tập con cần báo cáo, thử nghiệm ngoài phân phối | Kế hoạch benchmark |
| Phiên bản & thay đổi | Lịch sử cập nhật, khác biệt giữa phiên bản, trách nhiệm tái đánh giá | Changelog, checksum |

Không cần một định dạng file cố định; Markdown, JSON hoặc hệ thống catalog đều có thể chứa các trường này. Điều quan trọng là các thông tin có thể kiểm tra và phiên bản hóa.

## 4. Xác định đơn vị dữ liệu và mục đích trước khi đếm

### 4.1. Đơn vị mẫu không phải lúc nào cũng là đơn vị độc lập

Trước khi ghi "10.000 mẫu", phải biết "mẫu" nghĩa là gì:

- **Ảnh:** một ảnh, một crop từ ảnh, một frame video hay một bệnh nhân/sản phẩm?
- **Âm thanh:** một đoạn 5 giây, một bản ghi dài, một người nói hay một phiên ghi âm?
- **Văn bản:** một câu, một đoạn, một tài liệu, một cuộc hội thoại hay một người viết?
- **Chuỗi thời gian:** một cửa sổ 60 bước hay một thiết bị qua nhiều ngày?
- **Đồ thị:** một nút, cạnh, đồ thị con hay toàn bộ đồ thị?

Các mẫu có thể có tương quan mạnh. Chẳng hạn, 100 crop lấy từ cùng một ảnh gốc **không đại diện cho 100 đối tượng độc lập**. Nếu ghi data card chỉ dựa trên số crop, độ đa dạng thực tế có thể bị đánh giá quá cao.

Định nghĩa **đơn vị dự đoán** (model dự đoán gì) và **đơn vị nhóm độc lập** (những mẫu nào phải đi cùng một split). Nên lưu các định danh như original_image_id, recording_id, document_id, device_id, session_id, subject_id hoặc graph_id nếu được phép xử lý.

### 4.2. Mục đích và trường hợp loại trừ

Ví dụ, một tập ảnh kiểm tra lỗi bề mặt linh kiện có thể phù hợp để **nghiên cứu phân loại lỗi nhìn thấy trong điều kiện chiếu sáng cố định**. Điều đó không đủ để khẳng định mô hình phát hiện tất cả dạng lỗi, có thể kiểm tra an toàn công nghiệp, hoặc hoạt động ở mọi nhà máy.

Data card nên nêu đồng thời:

1. **Intended use:** nhiệm vụ, đầu vào, môi trường và loại quyết định có thể hỗ trợ.
2. **Out-of-scope use:** các quyết định hoặc hoàn cảnh không có đủ bằng chứng.
3. **Success criterion:** metric/chi phí quan trọng đối với nhiệm vụ.
4. **Known failure cost:** hệ quả của false positive, false negative, lỗi dự báo hoặc lỗi theo nhóm.

Một mô hình dự đoán rủi ro từ dữ liệu nhạy cảm thường cần đánh giá quyền riêng tư, fairness và tác động đến người liên quan ở mức cụ thể hơn. Data card cần nêu rõ khoảng trống và đầu mối rà soát, không tự suy diễn rằng một bộ dữ liệu "an toàn" chỉ vì đã được ẩn danh trên bề mặt.

## 5. Ghi nguồn gốc, quyền và quá trình thu thập

### 5.1. Provenance: nguồn gốc có thể truy vết

Đối với từng nguồn hoặc lô thu thập, ghi:

- Đơn vị cung cấp, hệ thống gốc, điều kiện truy cập và khoảng thời gian.
- Phương pháp lấy mẫu: toàn bộ, ngẫu nhiên, theo tiện lợi, chỉ lấy ca khó hoặc theo quy tắc cảnh báo.
- Điều kiện quan sát: thiết bị, cảm biến, ánh sáng, micro, phiên bản phần mềm, ngôn ngữ, vị trí hoặc phạm vi thời gian.
- Tiêu chí đưa vào và loại bỏ; số lượng **trước và sau** lọc, kèm lý do loại bỏ.
- Quy trình deduplication và cách nối mẫu với đối tượng gốc khi hợp lệ.
- Điều gì đã bị thay đổi từ bản gốc: chuyển định dạng, resize, crop, resample, chuẩn hóa, ẩn danh.

Ví dụ: nếu chỉ thu thập các trường hợp từng bị một hệ thống cũ cảnh báo, bộ dữ liệu đã chịu **selection bias**. Tỷ lệ lỗi và chất lượng mô hình trên tập đó có thể không đại diện cho luồng dữ liệu thật.

### 5.2. Quyền sử dụng và thông tin nhạy cảm

Data card cần phân biệt rõ:

- **Nguồn dữ liệu hợp lệ để truy cập** và **quyền sử dụng cho mục đích học máy**; hai việc không mặc nhiên giống nhau.
- **Quyền huấn luyện nội bộ**, **quyền công bố bộ dữ liệu**, **quyền chia sẻ bản ghi** và **quyền triển khai thương mại**, nếu những phạm vi này có liên quan.
- Thông tin nhận dạng trực tiếp hoặc gián tiếp: khuôn mặt, giọng nói, ID thiết bị, tọa độ, đoạn hội thoại, thông tin trong ảnh chụp màn hình, thuộc tính nút/cạnh đồ thị.
- Thời hạn lưu giữ, phạm vi truy cập, phương pháp xóa/chỉnh sửa và người nhận xử lý yêu cầu.
- Các ràng buộc hợp đồng hoặc quy định áp dụng được **xác minh bằng hồ sơ hiện hành**.

Nếu chưa xác minh được quyền sử dụng hoặc cơ sở xử lý dữ liệu, ghi **"chưa xác minh"** và nêu hành động cần làm. Không điền một giấy phép hoặc khẳng định có sự đồng ý nếu không có bằng chứng. Data card không thay thế quy trình phê duyệt pháp lý và quản trị dữ liệu của tổ chức.

### 5.3. Những gì không biết phải được ghi rõ

Ví dụ trường ghi nhận:

~~~yaml
provenance:
  source_system: "camera-line-A"
  collection_window: "đang chờ trích xuất từ log"
  sampling_method: "chọn mẫu theo ca sản xuất"
rights:
  training_permission: "chưa xác minh"
  external_distribution: "không được phép mặc định"
privacy_review:
  status: "chưa thực hiện"
  owner: "đầu mối phụ trách dữ liệu"
~~~

Đây là **ví dụ cấu trúc trong bài học**, không phải metadata của module. Không nên điền các trường chưa có bằng thông tin phỏng đoán chỉ để data card trông đầy đủ.

## 6. Schema, nhãn và chất lượng dữ liệu

### 6.1. Data dictionary giúp tránh hiểu sai đặc trưng

Một data dictionary cho từng trường thường gồm: tên, kiểu dữ liệu, đơn vị, miền giá trị, định nghĩa, có thể thiếu hay không, nguồn gốc, bước biến đổi và quy tắc kiểm tra.

Ví dụ schema cho một tập ảnh kiểm tra bề mặt giả định:

| Trường | Kiểu / ví dụ | Ý nghĩa | Kiểm tra |
|---|---|---|---|
| sample_id | String duy nhất | Định danh mẫu ảnh | Không rỗng, không trùng |
| run_id | String | Lô/ca thu thập | Mẫu cùng run không lọt qua nhiều split |
| camera_id | String | Thiết bị ghi | Thuộc danh sách đã định nghĩa |
| captured_at | Timestamp có múi giờ | Thời điểm chụp | Hợp lệ, không nằm ngoài khoảng thu thập |
| image_path | String | Đường dẫn tệp ảnh | Tệp tồn tại và giải mã được |
| label | "loi" / "khong_loi" | Có lỗi nhìn thấy theo hướng dẫn gán nhãn | Chỉ nhận các giá trị đã khai báo |
| split | train / val / test | Vai trò trong thí nghiệm | Mẫu chỉ thuộc một split |
| label_status | confirmed / uncertain | Trạng thái đánh giá nhãn | Không âm thầm coi uncertain là confirmed |

Đừng mặc định giá trị 0 là "không lỗi" và 1 là "lỗi" khi chưa có ánh xạ nhãn cụ thể. Ở văn bản, cần lưu cách tokenize và mã ngôn ngữ; ở âm thanh, lưu sample rate và đơn vị thời gian; ở chuỗi thời gian, ghi tần số lấy mẫu và timezone; ở đồ thị, định nghĩa loại cạnh và ý nghĩa hướng cạnh.

### 6.2. Gán nhãn là một quá trình có thể có sai số

Mô tả các yếu tố:

1. Nhãn được gán bằng quy tắc nào, từ công cụ nào, bởi ai hoặc bởi nguồn chuẩn nào?
2. Có hướng dẫn xử lý trường hợp mơ hồ hoặc nhãn nhiều giá trị không?
3. Tỷ lệ nhãn thiếu, không chắc chắn và bị loại là bao nhiêu? Mẫu số là gì?
4. Có kiểm tra chéo bởi nhiều người hoặc so sánh với chuẩn độc lập không?
5. Độ đồng thuận đo bằng cách nào? Tập được kiểm tra có đại diện không?
6. Nếu nhãn thay đổi, có lưu phiên bản và lý do cập nhật không?

Với nhiều người gán nhãn, **agreement** chỉ cho biết mức độ nhất quán theo một thước đo nhất định; agreement cao không tự chứng minh nhãn đúng. Cần phân biệt "không có lỗi" với "không quan sát được lỗi" trong những bộ ảnh có vùng khuất hoặc độ phân giải thấp.

### 6.3. Kiểm tra chất lượng theo loại dữ liệu

| Dữ liệu | Kiểm tra cơ bản | Giới hạn dễ bị bỏ sót |
|---|---|---|
| Ảnh | Giải mã, kích thước, kênh, ảnh hỏng, trùng ảnh/crop, blur | Điều kiện ánh sáng, camera, vật thể khuất, watermark |
| Âm thanh | Sample rate, thời lượng, clip bị cắt, im lặng, clipping, SNR | Nhiễu nền, giọng nói, mic, nhiều đoạn cùng phiên |
| Văn bản | Encoding, ngôn ngữ, độ dài, trùng/gần trùng, nhãn | Nội dung nhạy cảm, lỗi OCR, văn bản máy sinh, lệch miền |
| Chuỗi thời gian | Timestamp, gap, trùng thời điểm, unit, giá trị bất khả | Trôi cảm biến, thay đổi tần số, đặc trưng dùng tương lai |
| Đồ thị | Nút/cạnh không hợp lệ, self-loop theo định nghĩa, thuộc tính thiếu | Cạnh vượt split, cấu trúc chưa quan sát, thay đổi mạng theo thời gian |

Các báo cáo kiểm tra nên ghi **số lượng phát hiện / tổng số mẫu được kiểm tra**, kèm định nghĩa lỗi. Ví dụ "12/2.000 file ảnh không giải mã được" cụ thể và hữu ích hơn "đa số ảnh tốt"; nếu số liệu chưa đo, phải ghi "chưa đo".

## 7. Phân phối dữ liệu: thống kê phải có mẫu số

### 7.1. Thống kê toàn bộ và theo nhóm

Với bài toán phân loại, tối thiểu nên báo cáo:

- Số mẫu \(N\) và số nhóm độc lập \(G\).
- Số lượng từng lớp \(n_k\) và tỷ lệ \(p_k=n_k/N\).
- Số lượng theo split và theo nhóm quan trọng (thiết bị, thời điểm, nguồn, ngôn ngữ, người nói...).
- Phần trăm giá trị thiếu, nhãn không chắc chắn và tệp bị loại.
- Phân phối kích thước/độ dài, ví dụ độ phân giải ảnh, thời lượng âm thanh, số token, chiều dài chuỗi, số nút và bậc nút.

Nếu một lớp có \(450/5.000=9\%\), phải ghi rõ 5.000 là **tổng ảnh đã lọc**, không phải tổng ảnh ban đầu hay số lô sản xuất. Trong cùng data card, nên giữ một quy ước mẫu số để các tỷ lệ có thể đối chiếu.

### 7.2. Tỷ lệ lớp hiếm ảnh hưởng metric và học có điều kiện

Cho \(Y=1\) là lớp lỗi và mô hình tạo cảnh báo \(+\). Precision được xác định bởi:

\[
P(Y=1\mid +)
=\frac{P(+\mid Y=1)P(Y=1)}
{P(+\mid Y=1)P(Y=1)+P(+\mid Y=0)P(Y=0)}.
\]

Ngay cả khi độ nhạy \(P(+\mid Y=1)\) giữ nguyên, **tỷ lệ lớp lỗi \(P(Y=1)\)** thay đổi có thể khiến precision thay đổi rõ rệt. Vì thế:

- Ghi tỷ lệ lớp ở train, validation, test và môi trường triển khai (nếu biết).
- Với lớp hiếm, không chỉ báo accuracy; xem precision, recall, F1, PR-AUC và confusion matrix.
- Không tự coi tỷ lệ trên dữ liệu lấy mẫu có chủ đích là tỷ lệ sự kiện ngoài thực tế.
- Nếu huấn luyện với oversampling/undersampling, ghi lại cả phân phối **trước** và **sau** điều chỉnh; cân nhắc xác suất dự đoán và calibration khi triển khai.

### 7.3. Trung bình tổng thể có thể che lỗi theo nhóm

Giả sử 80% mẫu đến từ thiết bị A với error rate 2%, và 20% đến từ thiết bị B với error rate 15%. Error rate trung bình theo tỷ lệ mẫu là:

\[
0{,}8\cdot0{,}02+0{,}2\cdot0{,}15=0{,}046=4{,}6\%.
\]

Một báo cáo chỉ nêu "lỗi 4,6%" sẽ che đi sự khác biệt giữa A và B. Data card cần ghi **thiết bị B có bao nhiêu mẫu**; báo cáo đánh giá mô hình cần có error rate theo nhóm nếu nhóm này liên quan. Các nhóm có rất ít mẫu cần ghi khoảng bất định hoặc cảnh báo quy mô nhỏ, không nên kết luận mạnh từ tỷ lệ đơn lẻ.

## 8. Chia train, validation và test: ngăn rò rỉ ngay từ data card

### 8.1. Ba vai trò khác nhau

- **Train:** dùng để tối ưu tham số mô hình; augmentation và cân bằng mẫu khi phù hợp.
- **Validation:** dùng để chọn kiến trúc, learning rate, epoch, ngưỡng và checkpoint.
- **Test:** chỉ đánh giá theo quy trình đã chốt, không dùng làm nguồn điều chỉnh lặp đi lặp lại.

Tỷ lệ 70/15/15 hoặc 80/10/10 chỉ là lựa chọn thường gặp, **không có tỷ lệ đúng cho mọi bộ dữ liệu**. Cách chia phải ưu tiên chống leakage và đại diện cho bối cảnh sử dụng. Một test ít mẫu ở lớp quan trọng có thể thiếu độ chính xác thống kê dù chiếm 20% tổng dữ liệu.

### 8.2. Mẫu liên quan phải đi cùng nhóm hoặc theo thời gian

Các nguy cơ và cách tổ chức split:

| Dữ liệu | Rò rỉ có thể xảy ra | Quy tắc split thích hợp |
|---|---|---|
| Ảnh từ video hoặc dây chuyền | Các frame liền kề/crop của cùng vật thể xuất hiện ở train và test | Chia theo video, đối tượng, phiên chụp hoặc lô |
| Âm thanh | Đoạn cắt từ cùng bản ghi/người nói rơi vào nhiều split | Chia theo recording_id, speaker_id hoặc phiên |
| Văn bản | Các đoạn của cùng tài liệu hoặc bản sao gần trùng giữa train/test | Chia theo document_id, tác giả/nguồn nếu cần |
| Chuỗi thời gian | Cửa sổ chồng lấn, thống kê dùng tương lai | Chia theo mốc thời gian; tạo gap nếu cần |
| Đồ thị | Nhãn/đặc trưng của cạnh hoặc nút test lọt vào thông điệp train | Xác định rõ transductive hay inductive và quy tắc truy cập cạnh |

Trong **transductive node classification**, có những thiết lập chủ đích cho phép nhìn thấy cấu trúc đồ thị và đặc trưng nút test nhưng không dùng nhãn test khi huấn luyện. Trong **inductive evaluation**, các nút/đồ thị mới có thể không xuất hiện khi train. Không thể dùng một câu "test tách biệt" chung chung cho cả hai; data card phải mô tả chính xác phần thông tin nào được phép nhìn thấy ở mỗi giai đoạn.

### 8.3. Tiền xử lý có thể gây leakage dù ID không trùng

Các ví dụ:

- Tính mean/std từ toàn bộ tập trước khi chia, rồi đưa thông tin test vào pipeline train.
- Xây vocabulary hoặc chọn đặc trưng dựa trên thông tin từ test khi quy trình đòi hỏi tính độc lập.
- SMOTE, oversampling hoặc augmentation **trước khi chia**, tạo mẫu tổng hợp hoặc biến thể gần như trùng xuyên tập.
- Dùng nhãn hoặc dữ liệu tương lai để tạo đặc trưng dự báo quá khứ.
- Tối ưu tham số, chọn ngưỡng hoặc xem lỗi trên test nhiều lần rồi đổi thiết kế.

Quy trình thường an toàn hơn:

~~~mermaid
flowchart TD
    RAW["Nguồn dữ liệu + metadata"] --> QC["Kiểm tra, chuẩn hóa định danh, nhóm gốc"]
    QC --> SPLIT["Tạo split theo nhóm/thời gian"]
    SPLIT --> TRAIN["Train"]
    SPLIT --> VAL["Validation"]
    SPLIT --> TEST["Test"]
    TRAIN --> FIT["Fit tham số tiền xử lý trên train"]
    FIT --> TRANS["Áp cùng phép biến đổi xác định"]
    TRANS --> VAL
    TRANS --> TEST
    TRAIN --> AUG["Augmentation ngẫu nhiên khi train"]
~~~

Sơ đồ thể hiện luồng nguyên tắc: các tham số tiền xử lý học từ train, rồi được áp dụng sang validation/test. Trong triển khai thực tế, phải sắp thứ tự bước sao cho không rò rỉ thông tin qua các phép lựa chọn mẫu, tạo cửa sổ, thống kê và đặc trưng.

### 8.4. Những điều cần ghi cho một split có thể tái lập

Mỗi split nên có:

- Tên, số lượng, khoảng thời gian, số nhóm gốc, phân phối nhãn.
- Quy tắc tạo: group key hoặc cutoff thời gian, seed và phiên bản thuật toán.
- Manifest định danh sample_id thuộc từng split, lý tưởng kèm hash.
- Kiểm tra giao nhau giữa các split ở cấp mẫu, cấp nhóm và cấp near-duplicate nếu cần.
- Ngoại lệ được chấp nhận có giải thích rõ, ví dụ protocol transductive của đồ thị.

**Chú ý:** Một seed ngẫu nhiên cố định không thể sửa thiết kế split sai. Nếu có rò rỉ theo đối tượng hoặc thời gian, chia ngẫu nhiên có tính tái lập vẫn cho ước lượng hiệu năng lạc quan.

## 9. Mẫu data card có thể tái sử dụng

Mẫu dưới đây là **khung viết**, không phải thông tin đã được đo hoặc cấp quyền cho một bộ dữ liệu cụ thể. Chỉ thay các vị trí trong dấu ngoặc vuông sau khi có bằng chứng.

~~~markdown
# DATA CARD — [Tên bộ dữ liệu]

## A. Danh tính
- Dataset ID: [mã]
- Version: [phiên bản bất biến]
- Status: [draft / reviewed / approved / deprecated]
- Owner / contact: [đơn vị chịu trách nhiệm]
- Created / last updated: [ngày + múi giờ]
- Data manifest / checksum: [đường dẫn hoặc ID]
- Pipeline version: [commit hoặc mã release]

## B. Mục đích và phạm vi
- Task: [phân loại / hồi quy / phát hiện / sinh / ...]
- Prediction unit: [ảnh / đoạn âm thanh / token / chuỗi / nút / ...]
- Intended setting: [điều kiện được đánh giá]
- Out-of-scope settings: [không đủ bằng chứng sử dụng]
- Error costs: [hệ quả chính khi sai]

## C. Nguồn gốc và quyền
- Sources and collection periods: [nguồn, thời gian, phương pháp]
- Sampling/inclusion/exclusion: [quy tắc, số mẫu theo bước]
- Rights/permissions: [trạng thái xác minh, tài liệu]
- Personal/sensitive data: [có / không / chưa rõ; phạm vi rà soát]
- Access, retention, deletion: [quy định và người quản lý]

## D. Schema và nhãn
- Sample format: [shape, dtype, đơn vị, encoding]
- Metadata dictionary: [tài liệu schema]
- Label taxonomy: [định nghĩa từng lớp/giá trị]
- Annotation procedure: [ai, công cụ, hướng dẫn, kiểm định]
- Missing/uncertain labels: [số lượng, tỷ lệ, cách xử lý]

## E. Quy mô và phân phối
- Raw / included / excluded: [số lượng + lý do]
- Independent groups: [số lượng + định nghĩa nhóm]
- Classes and counts: [mỗi nhãn n/N]
- Slice distribution: [thiết bị, nguồn, thời gian, ngôn ngữ...]
- Duplicates/corrupt/missing: [đã đo hoặc chưa đo]

## F. Tiền xử lý và chia tập
- Preprocessing: [thứ tự, fit trên tập nào]
- Augmentation: [chỉ tập train hay khác]
- Split protocol: [group/time/random + lý do]
- Train / val / test manifests: [ID, checksum, số lượng]
- Leakage checks: [mức mẫu, nhóm, near-duplicate, thời gian]

## G. Giới hạn, rủi ro và đánh giá
- Known limitations: [sự thật quan sát, hậu quả]
- Unknown/unmeasured: [điều chưa có bằng chứng]
- Unsupported usage: [trường hợp không áp dụng]
- Recommended metrics/slices: [nhãn hiếm, nguồn mới...]
- Mitigations and owner: [việc cần làm, người phụ trách]
- Re-evaluation trigger: [khi nào phải đo lại]

## H. Phiên bản và phê duyệt
- Change log: [thêm/bỏ/sửa mẫu, nhãn, split, quyền]
- Reviewer / review date: [người, thời điểm, phạm vi rà soát]
- Open blockers: [điều kiện chưa đạt]
~~~

Nếu một mục chưa có dữ liệu, đánh dấu **"chưa đo"**, **"chưa xác minh"** hoặc **"không áp dụng"**, kèm lý do. Phân biệt "không áp dụng" với "chưa làm": ví dụ không có nhãn văn bản vì bài toán self-supervised là "không áp dụng" cho trường nhãn thủ công, còn không biết độ lệch giữa các camera là "chưa đo".

## 10. Ví dụ hoàn chỉnh có số liệu giả định: bộ ảnh kiểm tra bề mặt

Toàn bộ dữ kiện trong phần này là **tình huống minh họa được tạo để học cách viết data card**; không đại diện cho dữ liệu thực hay kết quả một thực nghiệm đã chạy.

### 10.1. Bối cảnh và danh tính

**Dataset ID:** SURFACE-DEFECT-DEMO  
**Version:** 0.1 (giả định)  
**Owner:** nhóm thí nghiệm giả định  
**Mục đích:** huấn luyện một mô hình CNN/ViT phân loại ảnh bề mặt linh kiện thành **có lỗi nhìn thấy** và **không có lỗi nhìn thấy** trong điều kiện camera/ánh sáng tương tự thu thập.

**Đơn vị dự đoán:** một ảnh của một linh kiện ở một lần kiểm tra.  
**Đơn vị nhóm độc lập cho chia tập:** một run (lô/phiên chụp).  
**Miền quan sát:** hai loại camera trong cùng môi trường giả định; chưa có bằng chứng cho nhà máy, điều kiện ánh sáng và kiểu lỗi khác.  
**Ngoài phạm vi:** dùng làm hệ thống kiểm định an toàn cuối cùng; phát hiện lỗi bên trong không hiện trên ảnh; kết luận trên mọi loại linh kiện.

### 10.2. Quy mô và quy tắc thu thập

Giả định dữ liệu sau lọc gồm **5.000 ảnh**, lấy từ **100 run**, mỗi run gồm 50 ảnh. Trong các ảnh này có **450 ảnh được gán nhãn "loi"** và **4.550 ảnh "khong_loi"**.

- Tỷ lệ "loi" toàn bộ: \(450/5.000=9\%\).
- Các ảnh cùng run có thể giống nhau do cùng điều kiện chiếu sáng và cài đặt máy.
- Mã camera và thời điểm có trong metadata, nhưng **chưa có kết quả thống kê độ phủ camera**.
- Số ảnh thô trước lọc, số ảnh bị loại, lý do loại, chất lượng nhãn đối chiếu độc lập, quyền phân phối: **chưa có dữ kiện trong ví dụ**. Không tự đặt số hoặc khẳng định đã xác minh.

### 10.3. Chia tập theo run

Giả định tập được chia theo **70 run train, 15 run validation, 15 run test**, không có run nào nằm ở hai tập. Vì mỗi run có 50 ảnh nên:

| Split | Run | Tổng ảnh | "loi" | "khong_loi" | Tỷ lệ "loi" |
|---|---:|---:|---:|---:|---:|
| Train | 70 | 3.500 | 315 | 3.185 | 9,00% |
| Validation | 15 | 750 | 67 | 683 | 8,93% |
| Test | 15 | 750 | 68 | 682 | 9,07% |
| **Tổng** | **100** | **5.000** | **450** | **4.550** | **9,00%** |

Kiểm tra số học:

\[
3.500+750+750=5.000,
\quad315+67+68=450,
\quad3.185+683+682=4.550.
\]

Bảng này **chỉ mô tả mục tiêu chia trong tình huống giả định**. Trong dữ liệu thật, phải sinh manifest từ danh sách mẫu thực, kiểm tra không giao nhau theo run_id, và chứng minh quy tắc chia đã được thực hiện; không coi bảng số là bằng chứng tự động.

### 10.4. Giới hạn đã biết và những gì còn thiếu

| Quan sát/trạng thái | Ảnh hưởng tới deep learning | Hành động hoặc điều kiện cần bổ sung |
|---|---|---|
| Chỉ hai loại camera trong môi trường giả định | CNN/ViT có thể học dấu hiệu liên quan thiết bị thay vì lỗi | Đánh giá tách theo camera; thu dữ liệu camera mới trước khi mở rộng phạm vi |
| Lỗi chiếm 9% tổng ảnh | Accuracy cao vẫn có thể bỏ sót lớp lỗi | Báo precision/recall/F1/PR-AUC, confusion matrix của lớp "loi" |
| Nhiều ảnh cùng run | Chia ngẫu nhiên theo ảnh dễ rò rỉ bối cảnh | Group split theo run_id; kiểm tra near-duplicate |
| Test có 68 ảnh "loi" | Ước lượng recall lớp lỗi có thể biến động đáng kể | Báo số lượng tuyệt đối, khoảng bất định; bổ sung test độc lập khi cần |
| Chưa có kết quả kiểm tra sai nhãn | Không biết độ nhiễu label | Audit gán nhãn theo mẫu lấy ngẫu nhiên và nhóm khó |
| Chưa có thống kê theo camera/độ sáng | Chưa biết mức độ đại diện của từng điều kiện | Tạo bảng slice trước khi kết luận khả năng khái quát |
| Chưa xác minh quyền phân phối | Không thể kết luận được phép công bố | Xác minh quyền và hồ sơ nguồn trước khi chia sẻ |

**Không nên kết luận:** "Bộ dữ liệu đại diện cho mọi linh kiện" hoặc "mô hình hoạt động ổn định trên camera mới". Những kết luận này cần thí nghiệm và dữ liệu phù hợp ngoài phạm vi giả định của bài.

### 10.5. Liên hệ với quyết định thử nghiệm

Một kế hoạch hợp lý đối với dữ liệu minh họa:

1. Dùng **cùng train/validation/test manifest** để so sánh CNN và Vision Transformer.
2. Chọn kiến trúc/hyperparameter theo validation; chỉ dùng test cho kết quả cuối theo protocol.
3. Báo metric chính cho lớp "loi", kèm count và metric theo camera/run khi đủ mẫu.
4. Kiểm tra mô hình có dựa quá nhiều vào nền ảnh, viền thiết bị hoặc dấu hiệu của camera không.
5. Khi thu thập thêm dữ liệu từ camera mới, tạo **phiên bản dữ liệu mới** và một bài đánh giá chuyển miền; không âm thầm cộng thêm ảnh vào tập test cũ rồi so sánh như cũ.

Ví dụ cho thấy data card định hướng **phương pháp đánh giá mạng nơ-ron**, không chỉ thống kê kho tệp.

## 11. Kiểm tra tự động data card bằng metadata

Mẫu code Python sau minh họa kiểm tra manifest cho ví dụ ảnh. Giả sử file metadata.csv **đã được chuẩn bị riêng** với các cột sample_id, run_id, label, split. Đây là code tham khảo để người học áp dụng trong dự án; không yêu cầu chạy chương trình hoặc tạo thêm file trong quá trình soạn bài.

~~~csv
sample_id,run_id,label,split
img_0001,run_001,loi,train
img_0002,run_001,khong_loi,train
img_0401,run_009,loi,val
img_0601,run_013,khong_loi,test
~~~

Bốn dòng trên chỉ minh họa **định dạng CSV**; không phải toàn bộ 5.000 dòng của tình huống. Chạy kiểm tra trên CSV hoàn chỉnh sẽ tạo thống kê thực tế.

~~~python
import csv
from collections import Counter, defaultdict
from pathlib import Path

manifest_path = Path("metadata.csv")
required = {"sample_id", "run_id", "label", "split"}
allowed_splits = {"train", "val", "test"}
allowed_labels = {"loi", "khong_loi"}

with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
    reader = csv.DictReader(stream)
    headers = set(reader.fieldnames or [])
    missing_columns = required - headers
    if missing_columns:
        raise ValueError(f"Missing columns: {sorted(missing_columns)}")
    rows = list(reader)

if not rows:
    raise ValueError("Dataset manifest is empty")

# Kiểm tra ID, nhãn và split
sample_ids = [row["sample_id"] for row in rows]
if any(not x for x in sample_ids):
    raise ValueError("Empty sample_id detected")
if len(set(sample_ids)) != len(sample_ids):
    raise ValueError("Duplicate sample_id detected")

for row in rows:
    if not row["run_id"]:
        raise ValueError(f"Missing run_id for {row['sample_id']}")
    if row["split"] not in allowed_splits:
        raise ValueError(f"Invalid split: {row['split']}")
    if row["label"] not in allowed_labels:
        raise ValueError(f"Invalid label: {row['label']}")

# Một run chỉ được nằm trong một split
splits_by_run = defaultdict(set)
for row in rows:
    splits_by_run[row["run_id"]].add(row["split"])

leaked_runs = {
    run_id: sorted(splits)
    for run_id, splits in splits_by_run.items()
    if len(splits) > 1
}
if leaked_runs:
    raise ValueError(f"Run leakage detected: {leaked_runs}")

# Tổng hợp các mẫu theo split và nhãn
counts = Counter((row["split"], row["label"]) for row in rows)
for split in ("train", "val", "test"):
    pos = counts[(split, "loi")]
    neg = counts[(split, "khong_loi")]
    total = pos + neg
    rate = pos / total if total else float("nan")
    print(f"{split}: n={total}, loi={pos}, khong_loi={neg}, "
          f"ty_le_loi={rate:.2%}")

print(f"Tong mau: {len(rows)}")
print(f"Tong run: {len(splits_by_run)}")
~~~

Mã trên phát hiện **ID lặp** và **run xuất hiện ở nhiều split**; nó **không tự chứng minh** hai ảnh không trùng nội dung, không kiểm tra ảnh giải mã được, không phát hiện near-duplicate, không đo nhãn sai và không xác minh quyền sử dụng. Có thể bổ sung:

- **Exact duplicate:** checksum nội dung tệp, lưu ý hash giống nhau chứng minh byte giống nhau nhưng hash khác không loại trừ ảnh giống nhau về nội dung.
- **Near-duplicate:** perceptual hash hoặc embedding + kiểm tra thủ công các cặp gần; dùng ngưỡng phù hợp và ghi tỷ lệ dương tính giả.
- **Media validation:** giải mã ảnh/audio, kiểm tra shape, sample rate, độ dài, độ phân giải, timestamp.
- **Annotation audit:** lấy mẫu phân tầng, đối chiếu độc lập, ghi tỷ lệ và khoảng bất định.
- **Schema tests:** kiểm tra miền giá trị, đơn vị, nhãn không chắc chắn và các quy tắc liên kết giữa trường.

### 11.1. Quy tắc để số liệu kiểm tra có thể tái lập

Mỗi kết quả kiểm tra nên lưu ít nhất:

~~~text
dataset_id / version / manifest_hash
check_name / check_version
run_timestamp / execution_environment
scope_and_denominator
passed_count / failed_count / skipped_count
sample_ids_of_failures (nếu được phép ghi)
reviewer / resolution / rerun_status
~~~

Kết quả "0 lỗi" chỉ đáng tin khi biết **đã kiểm tra bao nhiêu mẫu, trên phiên bản nào, bằng quy tắc nào**. Một pipeline tự động có thể kiểm tra phần cơ học; các vấn đề đại diện, sai nhãn ngữ nghĩa và tác động xã hội thường cần đánh giá chuyên môn bổ sung.

## 12. Ghi giới hạn có thể hành động, không chỉ ghi cảnh báo chung

Các câu như "có thể có bias" hoặc "dữ liệu có thể chưa hoàn hảo" là quá chung để hỗ trợ quyết định. Một limitation hữu ích nên có cấu trúc:

**Phạm vi / bằng chứng → hệ quả có thể xảy ra → mức độ chắc chắn → kiểm tra hoặc biện pháp → chủ sở hữu → điều kiện rà soát lại.**

Ví dụ:

| Mô tả giới hạn | Bằng chứng hiện có | Hệ quả | Kiểm tra/biện pháp |
|---|---|---|---|
| Dữ liệu âm thanh chỉ ghi bằng micro A | Manifest có model thiết bị | Nhận dạng giảm chất lượng với micro B | Holdout theo micro, thu micro B |
| Tập văn bản ít tài liệu từ ngôn ngữ X | Count theo language_id | Kết quả tổng thể che lỗi trên X | Báo metric theo ngôn ngữ và bổ sung dữ liệu X |
| Chuỗi thời gian không có ngày lễ | Schema không có calendar feature | Dự báo sai trong cao điểm | Đánh giá theo ngày lễ; bổ sung feature hợp lệ |
| Đồ thị thiếu cạnh ngoài hệ thống | Mô tả nguồn cạnh | Thông điệp không phản ánh kết nối thật | Phân tích độ nhạy khi thiếu cạnh |
| Chưa đo độ đồng thuận gán nhãn | Không có báo cáo audit | Chưa biết mức độ nhiễu nhãn | Tổ chức audit, chưa tuyên bố nhãn đáng tin |

Một số tình huống cần đánh dấu **BLOCKER**, chẳng hạn chưa có quyền sử dụng dữ liệu cho mục tiêu dự kiến, tồn tại rò rỉ giữa train và test chưa được giải quyết, hoặc nhãn được suy ra trực tiếp từ một đặc trưng chỉ có sau thời điểm dự đoán. Các điều kiện dừng phải phù hợp mức độ hậu quả của ứng dụng, không nên quy định tùy tiện một ngưỡng chất lượng chung cho mọi nhiệm vụ.

### 12.1. Phân biệt ba loại phát biểu

| Phát biểu | Cách ghi trong data card |
|---|---|
| **Đã quan sát/đo** | "Trong phiên bản v1.2: 240/4.000 ảnh (6%) được gắn nhãn X; kiểm tra bằng manifest hash ..." |
| **Giả thuyết/rủi ro** | "Chất lượng có thể giảm dưới điều kiện thiếu sáng; cần đánh giá theo lux/thiết bị" |
| **Chưa biết** | "Chưa có thống kê nhãn theo camera; owner A sẽ bổ sung trước khi mở rộng triển khai" |

Tránh chuyển "chưa biết" thành "không có". Không phát hiện lỗi trong một bài kiểm tra chưa chắc chứng minh không có lỗi ngoài phạm vi kiểm tra.

## 13. Phiên bản dữ liệu, thay đổi phân phối và vòng đời data card

Data card phải gắn chặt với **phiên bản bất biến của dữ liệu được dùng để huấn luyện**. Một cấu hình mô hình chỉ tái lập được khi biết chính xác data manifest, cách chia và biến đổi nào đã được sử dụng.

### 13.1. Khi nào cần phiên bản mới?

Những thay đổi thường cần bản ghi mới:

- Thêm, xóa hoặc thay thế mẫu.
- Sửa nhãn, taxonomy hoặc hướng dẫn gán nhãn.
- Thay đổi cách deduplicate, tiền xử lý, tokenizer, sampling hoặc tạo cửa sổ.
- Đổi train/validation/test split hoặc quy tắc nhóm.
- Bổ sung nguồn mới, thiết bị mới, ngôn ngữ mới hoặc thời gian mới.
- Thay đổi điều kiện được phép sử dụng, giữ dữ liệu hoặc chia sẻ.

Không phải mọi thay đổi văn bản đều cần thay danh tính dữ liệu. Có thể phân biệt **dataset version** (nội dung/manifest), **pipeline version** (biến đổi) và **document revision** (chỉnh sửa diễn giải). Changelog nên ghi rõ cái nào đổi để so sánh thí nghiệm chính xác.

### 13.2. Drift và điều kiện tái đánh giá

Dữ liệu sau triển khai có thể khác dữ liệu huấn luyện:

- **Covariate shift:** phân phối đặc trưng \(P(X)\) thay đổi, như camera hoặc môi trường mới.
- **Label shift:** phân phối nhãn \(P(Y)\) thay đổi, như tỷ lệ sản phẩm lỗi tăng theo mùa.
- **Concept drift:** quan hệ \(P(Y\mid X)\) thay đổi, ví dụ tiêu chuẩn đánh giá lỗi hoặc hành vi người dùng thay đổi.

Trong thực tế, nhiều loại thay đổi có thể diễn ra đồng thời và không dễ phân biệt. Nếu chưa có nhãn mới, chỉ giám sát đặc trưng đầu vào thường không đủ để khẳng định performance vẫn giữ nguyên.

Quy tắc giám sát nên mô tả: đặc trưng/nhóm quan trọng cần theo dõi, tần suất, ngưỡng hoặc tiêu chí rà soát, người chịu trách nhiệm và cách thu thập nhãn đánh giá. Data card cần cập nhật khi phát hiện thay đổi có ý nghĩa; model card và báo cáo thí nghiệm phải liên kết đến phiên bản data card tương ứng.

### 13.3. Gợi ý changelog

~~~markdown
| Dataset version | Thay đổi | Ảnh hưởng cần kiểm tra |
|---|---|---|
| v0.1 | Tạo manifest, định nghĩa nhãn và group split | Baseline đầu tiên |
| v0.2 | Bổ sung camera mới | Đánh giá theo nguồn/camera, khả năng shift |
| v0.3 | Sửa một nhóm nhãn đã audit | Huấn luyện và đánh giá lại; so sánh với version cũ |
~~~

Bảng là **ví dụ lịch sử giả định**, không có thay đổi thực tế nào được thực hiện cho một dataset trong bài này.

## 14. Từ data card đến kế hoạch thí nghiệm deep learning

Data card cần đi vào quyết định về cách huấn luyện và đánh giá, thay vì nằm riêng trong kho tài liệu.

### 14.1. Liên kết giới hạn với lựa chọn kỹ thuật

| Phát hiện từ data card | Phương án thực nghiệm có thể cân nhắc | Cách kiểm chứng |
|---|---|---|
| Dữ liệu mất cân bằng | Class weighting, focal loss, điều chỉnh sampling | PR-AUC, recall theo lớp, calibration |
| Nhiều mẫu gần trùng trong nhóm | Group split hoặc tách theo source | Kiểm tra giao nhóm và near-duplicate |
| Độ dài chuỗi khác nhau | Padding/masking, bucketing | Loss trên token hợp lệ; lỗi theo độ dài |
| Nguồn âm thanh nhiều sample rate | Chuẩn hóa resampling nhất quán | WER/error theo sample rate, nguồn |
| Số nút đồ thị và bậc nút khác nhau | Neighbor sampling, batching phù hợp | Metric theo bậc nút, kích cỡ đồ thị |
| Dữ liệu mới khác môi trường train | Domain adaptation hoặc huấn luyện bổ sung | Holdout từ môi trường mới, đánh giá ngoài phân phối |

Những phương án trên không tự động tốt hơn. Ví dụ, oversampling có thể cải thiện recall nhưng ảnh hưởng calibration; augmentation có thể có ích cho ảnh nhưng làm sai nhãn nếu biến đổi phá hỏng đặc trưng liên quan. Chỉ nên chọn sau khi kiểm chứng trên split và metric phù hợp.

### 14.2. Quy trình đóng gói thí nghiệm

~~~mermaid
flowchart TD
    DC["Data card + quyền sử dụng"] --> CHK{"Đủ điều kiện dùng?"}
    CHK -- "Chưa" --> FIX["Đo bổ sung / giải quyết blocker"]
    CHK -- "Có" --> MAN["Manifest + split bất biến"]
    MAN --> PIPE["Pipeline có version"]
    PIPE --> TRAIN["Huấn luyện, ghi seed và cấu hình"]
    TRAIN --> VAL["Chọn theo validation"]
    VAL --> TEST["Báo test và metric từng nhóm"]
    TEST --> REPORT["Experiment report + Model card"]
    REPORT --> MON["Theo dõi drift / cập nhật data card"]
    FIX --> DC
~~~

Ghi rõ data card ID/version trong mọi lần chạy thí nghiệm cùng với model config, pipeline config và bộ metric. Việc thay đổi một nguồn dữ liệu hoặc một quy tắc xử lý có thể là một **thay đổi điều kiện thực nghiệm**, ngay cả khi kiến trúc mạng không đổi.

## 15. Bài tập thực hành

### Bài 1 — Phân tích thiết kế split

Một tập âm thanh có 2.400 clip, được cắt từ 120 bản ghi gốc, mỗi bản ghi tạo ra 20 clip. Một người chia ngẫu nhiên 80% clip để train, 10% validation, 10% test.

1. Cách chia này có nguy cơ gì?
2. Đơn vị group nào nên được bảo vệ?
3. Data card cần ghi những kiểm tra nào trước khi công bố metric test?

### Bài 2 — Tính toán trên tình huống ảnh minh họa

Trong ví dụ SURFACE-DEFECT-DEMO ở phần 10:

1. Tính tỷ lệ ảnh "loi" của validation và test.
2. Kiểm tra tổng số ảnh và tổng số nhãn của ba split.
3. Nếu mô hình dự đoán tất cả ảnh test là "khong_loi", accuracy bằng bao nhiêu và recall lớp "loi" là bao nhiêu?
4. Vì sao không thể suy ra từ bảng số rằng mô hình sẽ hoạt động tốt trên camera mới?

### Bài 3 — Viết một limitation có hành động

Một tập văn bản huấn luyện chatbot chỉ chứa tài liệu tiếng Việt được tạo trước năm 2024. Dự kiến dùng chatbot với tài liệu năm 2026 và nhiều thuật ngữ mới. Hãy viết limitation gồm: bằng chứng, rủi ro, kiểm tra đề xuất và điều kiện để chấp nhận ứng dụng.

### Bài 4 — Đánh giá thông tin còn thiếu

Một nhóm ghi data card như sau:

~~~text
"Dataset balanced, high quality, fully anonymized, safe for commercial use."
~~~

Hãy nêu ít nhất bốn bằng chứng cần có để kiểm tra câu khẳng định này và chỉ ra các từ nên thay bằng trạng thái "chưa đo" hoặc "chưa xác minh" nếu thiếu hồ sơ.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** Những clip thuộc cùng bản ghi có thể chia sẻ người nói, nền âm, thiết bị và đặc trưng gần trùng. Chia ngẫu nhiên theo clip khiến mô hình có thể gặp cùng bối cảnh gốc trong train/test. Cần chia theo recording_id, kiểm tra không có recording_id ở nhiều split; nếu mục tiêu khái quát sang người nói mới, còn phải kiểm tra speaker_id. Nên báo số clip, số bản ghi, lớp, nguồn, near-duplicate và định nghĩa split.

**Bài 2:** Validation có \(67/750\approx8{,}93\%\) lỗi; test \(68/750\approx9{,}07\%\). Tổng ảnh \(3.500+750+750=5.000\); tổng ảnh lỗi \(315+67+68=450\); tổng bình thường \(3.185+683+682=4.550\). Nếu luôn đoán "khong_loi", accuracy trên test là \(682/750\approx90{,}93\%\), nhưng recall lỗi bằng \(0/68=0\%\). Bảng dữ liệu không chứa camera mới hay kết quả đánh giá trên camera mới, nên không chứng minh khả năng khái quát đó.

**Bài 3:** Ví dụ: "Nguồn tài liệu train chỉ có trước năm 2024 (bằng chứng: manifest và timestamp nguồn). Khi sử dụng tài liệu 2026, thuật ngữ/chính sách mới có thể khiến kết quả giảm độ chính xác. Cần lập tập đánh giá 2026 độc lập, đo metric theo chủ đề mới và rà soát lỗi nghiêm trọng. Chỉ mở rộng phạm vi khi đạt tiêu chí đánh giá do nhóm nghiệp vụ xác định." Không tự khẳng định mô hình sẽ sai ở một tỷ lệ cụ thể khi chưa đo.

**Bài 4:** Cần phân phối từng lớp (để kết luận balanced), kết quả kiểm tra file/nhãn và số mẫu audit (high quality), phương pháp xử lý dữ liệu nhận dạng cộng đánh giá rủi ro tái nhận dạng (anonymized), hồ sơ giấy phép/quyền dùng cho mục đích thương mại (safe for commercial use). Nếu chưa có, thay lần lượt bằng "phân phối lớp chưa đo", "chất lượng chưa được audit", "mức độ khử nhận dạng chưa xác minh", "quyền sử dụng thương mại chưa xác minh". Việc dữ liệu công khai hoặc không thấy tên người chưa đủ chứng minh các nhận định này.

</details>

## 16. Checklist hoàn thiện và tiêu chí đọc data card

Trước khi dùng bộ dữ liệu cho một thử nghiệm, hãy kiểm tra:

- [ ] Tên, dataset ID, phiên bản, manifest và owner xác định rõ.
- [ ] Mục đích, đơn vị dự đoán, phạm vi áp dụng và trường hợp không hỗ trợ đã viết.
- [ ] Nguồn, cách lấy mẫu, điều kiện thu thập, quyền sử dụng và thông tin cần bảo vệ có hồ sơ hoặc trạng thái chưa xác minh.
- [ ] Schema, kiểu dữ liệu, đơn vị, định nghĩa nhãn và quy trình gán nhãn rõ.
- [ ] Số lượng trước/sau lọc, phân phối lớp, nhóm nguồn, missing/duplicate và độ phủ được báo với mẫu số.
- [ ] Train/validation/test có quy tắc, manifest, số lượng, kiểm tra rò rỉ và điều kiện xử lý phù hợp.
- [ ] Giới hạn quan trọng có bằng chứng, hệ quả, kiểm tra hoặc biện pháp cùng người phụ trách.
- [ ] Các vấn đề chưa đo được ghi là **chưa đo/chưa xác minh**, không bị giấu trong kết luận.
- [ ] Kế hoạch đánh giá có metric theo mục tiêu, nhãn hiếm, nhóm nguồn và môi trường mới khi cần.
- [ ] Changelog, điều kiện tái đánh giá và liên kết tới thí nghiệm/model sử dụng dữ liệu đã được chuẩn bị.

Một data card tốt giúp một người **không tham gia thu thập dữ liệu** vẫn xác định được: dữ liệu nào đã được dùng, tại sao split và metric được lựa chọn, những gì còn chưa biết và điều kiện nào có thể làm kết quả thí nghiệm mất hiệu lực. Trong module **AI_DEEP_LEARNING**, đó là nền tảng để so sánh kiến trúc và thuật toán tối ưu trên **cùng một định nghĩa dữ liệu có thể kiểm tra**, đồng thời đặt giới hạn rõ ràng cho các tuyên bố về hiệu năng của mạng nơ-ron.

