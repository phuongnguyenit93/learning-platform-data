# Quản lý phiên bản, nguồn gốc và thay đổi định nghĩa dữ liệu

Trong chương **Dữ liệu và gán nhãn** của học phần **AI_MACHINE_LEARNING**, chất lượng mô hình không chỉ đến từ thuật toán. Một mô hình được huấn luyện tốt vẫn có thể đưa ra kết luận không đáng tin nếu dữ liệu đầu vào bị thay đổi mà không có dấu vết, nhãn bị định nghĩa lại giữa các lần thử, hoặc tập đánh giá không còn tương ứng với mục tiêu ban đầu.

Học phần **AI_MACHINE_LEARNING** hướng đến việc **chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa**. Bài này tập trung vào ba điều kiện để các bước đó có thể kiểm chứng: **phiên bản dữ liệu** (*data versioning*), **nguồn gốc và dòng chảy dữ liệu** (*provenance/lineage*), và **quản lý thay đổi định nghĩa dữ liệu hoặc nhãn** (*data/label definition change management*).

Sau bài học, bạn có thể:

1. Phân biệt **snapshot dữ liệu**, **phiên bản schema**, **phiên bản định nghĩa nhãn**, **phiên bản pipeline** và **phiên bản mô hình**.
2. Thiết kế bản mô tả dữ liệu (*data contract*) và bản ghi nguồn gốc để người khác tái tạo một lần huấn luyện.
3. Giải thích vì sao thay đổi từ điều kiện “trễ hơn 15 phút” sang “trễ từ 15 phút trở lên” có thể làm thay đổi nhãn.
4. Theo dõi dữ liệu từ nguồn đến bảng feature, nhãn, tập train/validation/test, mô hình và báo cáo.
5. Xây dựng quy trình công bố phiên bản, kiểm tra thay đổi, đối chiếu và quay lui khi cần.
6. Nhận diện rò rỉ thông tin theo thời gian, thay đổi schema, thay đổi phân phối và sai lệch do gán nhãn.
7. Áp dụng một ví dụ Python tối giản để kiểm tra dữ liệu, tạo nhãn có phiên bản và ghi manifest.

## 1. Vì sao cần quản lý dữ liệu như một tài sản có phiên bản?

Hãy tưởng tượng một nhóm xây hệ thống dự đoán đơn hàng sẽ **giao trễ hơn 15 phút so với giờ cam kết**, ngay tại thời điểm xác nhận đơn. Ngày đầu, nhóm huấn luyện mô hình hồi quy logistic trên file tên **orders.csv** và đo recall lớp trễ bằng 0,76. Vài ngày sau, một thành viên sửa cách xử lý đơn hủy, cập nhật một số thời điểm giao thực tế, rồi ghi đè file cũ bằng một file vẫn tên **orders.csv**. Người khác huấn luyện lại bằng đúng mã nhưng recall còn 0,69.

Hai kết quả **không thể so sánh trực tiếp** nếu không biết:

- Dữ liệu chứa những đơn nào, vào thời điểm chụp nào?
- Bản đầu và bản sau khác nhau ở số dòng, giá trị hay định nghĩa cột nào?
- Nhãn “giao trễ” được tính theo quy tắc nào, đơn chưa hoàn thành có được tính không?
- Cách tạo feature và chia dữ liệu có thay đổi không?
- Các lần thử có dùng cùng một tập kiểm tra và cùng định nghĩa chỉ số không?

Giữ lại **mã nguồn** là cần thiết nhưng chưa đủ. Để giải thích một kết quả học máy, ta cần biết **những byte dữ liệu nào**, **quy tắc biến đổi nào**, **định nghĩa nhãn nào** đã tạo ra các đặc trưng và nhãn được mô hình sử dụng.

### 1.1. Năm loại phiên bản không được đánh đồng

| Loại phiên bản | Câu hỏi trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Snapshot dữ liệu** | Chính xác những bản ghi và giá trị nào đã được chụp? | orders_snapshot_2026_10_a |
| **Schema/data contract** | Cột, kiểu, đơn vị, khóa và ý nghĩa được quy định thế nào? | order_schema_v2 |
| **Định nghĩa nhãn** | Quy tắc tạo mục tiêu dự đoán là gì? | late15_strict_v1 |
| **Pipeline/feature code** | Dữ liệu được làm sạch, ghép và biến đổi bằng mã nào? | Git commit hoặc pipeline_build_v3 |
| **Model artifact/run** | Mô hình nào được huấn luyện bằng tổ hợp đầu vào nào? | logistic_baseline_run_017 |

**Đường dẫn file** hoặc **tên dataset** không đồng nghĩa với một phiên bản. File cùng tên có thể chứa dữ liệu khác nhau sau một lần ghi đè. Ngược lại, hai tên khác nhau có thể trỏ đến những byte dữ liệu giống nhau.

### 1.2. Truy nguồn theo hai chiều

**Truy xuôi** (*downstream impact*): nếu một bản dữ liệu nguồn bị sửa, những bảng, mô hình và báo cáo nào có thể bị ảnh hưởng?

**Truy ngược** (*reproducibility/provenance*): nếu nhận một mô hình hoặc chỉ số, ta có thể xác định bản nguồn, quy tắc nhãn, cách chia và mã đã tạo ra nó không?

Ví dụ, khi đổi cách tính nhãn, nhóm không chỉ sửa một cột mà còn phải quyết định có cần **tạo lại tập train, validation, test, huấn luyện lại mô hình và phát hành báo cáo đánh giá mới** hay không.

## 2. Ví dụ xuyên suốt: định nghĩa nhãn “giao trễ”

Giả sử bài toán là dự đoán tại thời điểm **T0 = thời điểm xác nhận đơn hàng** xem đơn có giao trễ hơn 15 phút so với thời điểm đã cam kết tại T0 hay không. Các thời điểm và bản ghi dưới đây **hoàn toàn giả định để học cách quản lý dữ liệu**.

Đặt:

- **promised_at_T0:** thời điểm giao đã cam kết và biết tại T0.
- **delivered_at:** thời điểm giao thực tế, chỉ biết sau khi hoàn tất đơn.
- **lateness_minutes:** số phút chậm hơn cam kết, bằng delivered_at trừ promised_at_T0; có thể âm nếu giao sớm.
- **order_status:** trạng thái đơn, ví dụ delivered hoặc cancelled.

Quy tắc gán nhãn ban đầu:

$$
y_{\mathrm{v1}} =
\begin{cases}
1, & \text{nếu đơn đã giao và lateness\_minutes}>15,\\
0, & \text{nếu đơn đã giao và lateness\_minutes}\le15,\\
\text{chưa xác định}, & \text{nếu chưa có kết quả giao hợp lệ.}
\end{cases}
$$

Nhóm sau đó đề nghị đổi định nghĩa để tính cả trường hợp **đúng 15 phút** là trễ:

$$
y_{\mathrm{v2}} =
\begin{cases}
1, & \text{nếu đơn đã giao và lateness\_minutes}\ge15,\\
0, & \text{nếu đơn đã giao và lateness\_minutes}<15,\\
\text{chưa xác định}, & \text{nếu chưa có kết quả giao hợp lệ.}
\end{cases}
$$

Các ví dụ:

| Đơn | Giờ cam kết tại T0 | Giờ giao thực tế | Chênh lệch | Nhãn v1: > 15 | Nhãn v2: ≥ 15 |
| --- | --- | --- | ---: | ---: | ---: |
| D001 | 09:40 | 09:57 | +17 phút | 1 | 1 |
| D002 | 10:00 | 10:15 | +15 phút | 0 | 1 |
| D003 | 11:00 | 11:08 | +8 phút | 0 | 0 |
| D004 | 12:30 | Chưa giao, đã hủy | Không xác định | Thiếu | Thiếu |

Giả định tất cả mốc giờ ở cùng một ngày và cùng múi giờ; các đơn giao thực tế hoàn tất có đủ dữ liệu để tính chênh lệch.

**Chỉ một dấu bằng trong quy tắc đã làm thay đổi nhãn D002.** Một mô hình dự đoán y_v1 khác mô hình dự đoán y_v2 ở mục tiêu; recall, precision và tỷ lệ lớp dương cũng có thể khác. Không nên tuyên bố rằng mô hình “tiến bộ” hoặc “kém đi” nếu so sánh hai lần chạy trên **hai định nghĩa nhãn khác nhau** mà không kiểm soát sự thay đổi.

### 2.1. Tại sao không được gán đơn hủy thành nhãn 0?

Ở D004, chưa biết thời gian giao hợp lệ. Nếu đơn hủy bị mặc định thành “không trễ”, ta vô tình thay đổi mục tiêu sang một bài toán trộn giữa **giao đúng giờ** và **không giao**, có thể làm sai phân phối nhãn.

Có nhiều chính sách hợp lệ tùy nghiệp vụ: loại đơn hủy, xem hủy là một nhãn riêng, hoặc dự báo một kết quả tổng hợp “không giao đúng cam kết”. Nhưng **phải định nghĩa rõ**, thống nhất và ghi phiên bản trước khi đánh giá; không được ngầm coi dữ liệu thiếu là nhãn âm tính.

### 2.2. Giữ nguyên thời điểm tham chiếu

Nếu hệ thống điều phối sửa giờ cam kết sau khi đơn đã tạo, lấy **giờ cam kết cuối cùng** để tính nhãn có thể làm mục tiêu khác với dự đoán tại T0. Ví dụ:

~~~text
T0: 09:00  | Cam ket giao 09:40
T1: 09:20  | Doi cam ket thanh 10:00
T2: 09:57  | Giao thuc te
~~~

So với cam kết tại T0, đơn trễ **17 phút**. So với cam kết đã đổi tại T1, đơn được giao **sớm 3 phút**. Hai kết luận không thể thay thế nhau nếu bài toán là dự đoán **ngay tại T0**.

Vì vậy data contract cần ghi:

1. **Thời điểm dự đoán** (*prediction time*).
2. **Sự kiện/giờ tham chiếu** được dùng tạo nhãn.
3. **Thời điểm quan sát và thời điểm nhãn đủ điều kiện**.
4. **Quy tắc làm tròn**, đơn vị thời gian và múi giờ.
5. **Ngoại lệ**: hủy, hoàn trả, thiếu dữ liệu, đổi cam kết.

## 3. Data contract: quy định điều gì không được hiểu mơ hồ

**Data contract** là mô tả thống nhất giữa bên tạo và bên sử dụng dữ liệu, thường bao gồm **schema, ngữ nghĩa, đơn vị, điều kiện chất lượng, thời điểm có dữ liệu và quy tắc tương thích**.

Ví dụ contract tối giản cho bảng nguồn:

| Cột | Kiểu dữ liệu | Ý nghĩa | Quy tắc chất lượng | Có tại T0? |
| --- | --- | --- | --- | --- |
| order_id | Chuỗi | Khóa định danh đơn | Không rỗng, duy nhất trong snapshot | Có |
| created_at | Thời điểm có múi giờ | Giờ xác nhận đơn | Parse được, có múi giờ | Có |
| promised_at_T0 | Thời điểm có múi giờ | Giờ giao cam kết tại T0 | Không sớm hơn created_at theo nghiệp vụ giả định | Có |
| distance_km_T0 | Số thực, km | Quãng đường ước lượng tại T0 | Không âm; chính sách thiếu riêng | Có |
| order_status | Giá trị phân loại | Trạng thái đơn ở thời điểm chụp | Thuộc danh mục đã định nghĩa | Có thể thay đổi sau T0 |
| delivered_at | Thời điểm có múi giờ hoặc thiếu | Giờ giao thực tế | Chỉ có khi giao hoàn tất hợp lệ | **Không** |
| late_over_15m | 0/1/thiếu | Nhãn được dẫn xuất bằng quy tắc có phiên bản | Không được dùng làm feature | **Không** |

Các quy tắc chính:

- **Schema** trả lời kiểu và hình dạng: cột tồn tại không, giá trị là số hay chuỗi?
- **Ngữ nghĩa** trả lời một giá trị *có nghĩa gì*: là quãng đường dự kiến tại T0 hay quãng đường thực tế sau giao?
- **Tính khả dụng theo thời điểm** trả lời giá trị có thể biết khi cần dự đoán không.
- **Chất lượng dữ liệu** trả lời điều kiện duy nhất, phạm vi, tỷ lệ thiếu, tính đầy đủ và độ trễ cập nhật.
- **Phiên bản contract** cho biết các quy tắc nào đang được dùng để kiểm tra.

Một thay đổi dữ liệu có thể **không làm đổi kiểu cột** mà vẫn phá vỡ tính đúng: ví dụ distance_km_T0 trước đây là quãng đường đường bộ, sau này là khoảng cách đường thẳng; cả hai đều là số thực tính bằng km nhưng **không cùng ngữ nghĩa**.

### 3.1. Các nhóm thay đổi cần phân loại

| Nhóm thay đổi | Ví dụ | Tác động có thể có |
| --- | --- | --- |
| **Cấu trúc (schema)** | Đổi tên cột, đổi kiểu, thêm cột bắt buộc | Phần đọc dữ liệu hoặc pipeline có thể lỗi. |
| **Ngữ nghĩa (semantic)** | Đổi đơn vị từ mét sang km; quãng đường dự kiến thành thực tế | Feature và kết luận có thể sai dù chương trình vẫn chạy. |
| **Định nghĩa nhãn** | Từ >15 phút thành ≥15 phút | Mục tiêu dự đoán, tỷ lệ dương và metrics thay đổi. |
| **Bản ghi và giá trị** | Sửa ngày giao, xóa bản ghi trùng, cập nhật trạng thái hủy | Dataset snapshot khác dù schema và rule không đổi. |
| **Phân phối** | Thời tiết, khu vực, số đơn trễ thay đổi theo mùa | Chất lượng mô hình có thể giảm trên dữ liệu mới. |
| **Nguồn hoặc thời điểm cập nhật** | Chuyển nhà cung cấp, dữ liệu cập nhật trễ hơn | Có thể tạo feature chưa có ở T0 hoặc nhãn chưa hoàn thiện. |

Đổi nghĩa dữ liệu thường đáng chú ý không kém đổi schema. Người sử dụng dữ liệu cần được thông báo về **điều gì thay đổi, từ khi nào và có tương thích với pipeline cũ không**.

### 3.2. Tương thích ngược và thay đổi phá vỡ

Ví dụ việc thêm một cột **tùy chọn** và giữ nguyên mọi cột hiện tại có thể là thay đổi tương thích với những consumer chỉ đọc một tập cột đã biết. Trái lại, xóa cột, đổi đơn vị mà không thông báo, hoặc thay cách tính nhãn có thể **phá vỡ kết quả** của consumer.

Có thể dùng ký hiệu phiên bản kiểu major.minor.patch cho **contract** nếu nhóm thống nhất:

- **Major:** thay đổi không tương thích hoặc đổi ý nghĩa quan trọng.
- **Minor:** thêm khả năng/tài nguyên theo cách tương thích.
- **Patch:** sửa lỗi tài liệu hoặc thay đổi nhỏ không đổi ý nghĩa.

Đây là **quy ước tổ chức**, không phải luật bắt buộc. Không áp dụng máy móc cùng một số phiên bản cho toàn bộ dữ liệu: snapshot có thể thay hằng ngày, trong khi định nghĩa nhãn giữ nguyên nhiều tháng.

## 4. Snapshot bất biến, checksum và manifest

### 4.1. Vì sao cần snapshot bất biến?

Một **snapshot** là bản chụp dữ liệu tại một mốc hoặc trạng thái xác định. Với thí nghiệm đã công bố, snapshot nên **không bị ghi đè**. Khi hệ thống nguồn sửa bản ghi hoặc có dữ liệu đến muộn, hãy tạo snapshot mới hoặc lưu lịch sử thay đổi đủ để tái dựng đúng bản cũ.

Ví dụ:

~~~text
data/
  raw/
    orders_2026_10_snapshot_a.csv
    orders_2026_10_snapshot_b.csv
  processed/
    orders_2026_10_label_v1.csv
    orders_2026_10_label_v2.csv
  manifests/
    experiment_017.json
~~~

Tên file gợi ý nhưng **không chứng minh** nội dung bất biến. Một hệ thống lưu trữ có versioning, quyền ghi phù hợp hoặc các cơ chế quản lý dữ liệu như DVC, lakehouse/table versioning có thể hỗ trợ việc đó. Dữ liệu nhạy cảm phải ở nơi có phân quyền, không đưa công khai chỉ vì muốn tạo lịch sử phiên bản.

### 4.2. Checksum nhận diện byte, không thay thế nguồn gốc

Một checksum như **SHA-256** giúp kiểm tra hai bản byte có giống nhau hay file có bị thay đổi không. Cùng dữ liệu nhưng xuất CSV theo thứ tự cột/hàng hoặc định dạng dòng khác nhau cũng có thể cho hash khác; ngược lại, hash giống nhau cho thấy các byte được kiểm tra trùng nhau với xác suất va chạm thực tế cực nhỏ, nhưng **không giải thích các byte đó được tạo ra bằng cách nào**.

Nguồn gốc cần thêm metadata: ai cung cấp, khi nào, truy vấn/snapshot nào, bước xử lý nào, phiên bản mã nào và kiểm tra chất lượng nào đã chạy.

### 4.3. Manifest: bản ghi của một lần thử

Ví dụ một **manifest** giả định (các tên và hash mang tính minh họa):

~~~json
{
  "run_id": "logistic_baseline_run_017",
  "dataset_snapshot_id": "orders_2026_10_snapshot_a",
  "dataset_sha256": "<sha256-cua-file-thuc-te>",
  "schema_version": "order_schema_v2",
  "label_definition_id": "late15_strict_v1",
  "feature_definition_id": "features_asof_T0_v3",
  "pipeline_git_commit": "<git-commit-thuc-te>",
  "split_id": "time_split_2026q4_v1",
  "environment_id": "python_env_lock_v1",
  "evaluation_set": "validation",
  "artifacts": {
    "model": "artifacts/logistic_baseline_run_017/model.joblib",
    "metrics": "reports/logistic_baseline_run_017/metrics.json"
  }
}
~~~

Giá trị trong dấu góc là **placeholder**, không phải checksum hay commit đã được xác minh. Manifest nên được lưu **cùng phiên bản báo cáo**, để truy ngược từ chỉ số đến tập dữ liệu và quy tắc gán nhãn. Đối với hệ thống cần audit, có thể lưu thêm thời điểm chạy theo UTC, số dòng, người hoặc tiến trình thực hiện, ID workflow và kiểm tra dữ liệu đầu vào.

**Quan trọng:** manifest không nên chứa token, mật khẩu, thông tin khách hàng hoặc các bí mật truy cập. Tham chiếu đến kho dữ liệu có phân quyền thay vì sao chép dữ liệu nhạy cảm vào báo cáo chia sẻ rộng.

## 5. Provenance và lineage: bản đồ đường đi của dữ liệu

**Provenance** là thông tin về nguồn gốc và lịch sử tạo một tài sản dữ liệu. **Data lineage** diễn tả các quan hệ phụ thuộc và các phép biến đổi từ nguồn tới đầu ra, thường dưới dạng một **đồ thị có hướng** của các tác vụ/tài sản.

Ví dụ:

~~~text
Nguon orders + delivery events
               |
               v
    Raw snapshot co phien ban
               |
       Validate + deduplicate
               |
               v
       Bang interim / contract
           /               \
          v                 v
    Feature tai T0     Label rule v1/v2
          \                 /
           v               v
            Dataset dan xuat
                  |
     Time split train / val / test
                  |
          Fit tren train
                  |
              Model run
                  |
        Metrics + error report
~~~

Đồ thị trên là **mô tả luồng xử lý**, không phải đồ thị xác suất Markov. Mỗi cạnh thể hiện **đầu vào tạo hoặc ảnh hưởng đến đầu ra**; muốn tái tạo phải xác định được **phiên bản đầu vào và phép biến đổi của từng cạnh**.

### 5.1. Lineage ở mức dataset, cột và bản ghi

| Mức độ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dataset/table** | Bảng đầu ra được tạo từ những bảng nguồn nào? | orders_labeled từ orders và delivery_events. |
| **Cột/feature** | Giá trị này được tính từ những cột và quy tắc nào? | lateness_minutes từ delivered_at trừ promised_at_T0. |
| **Bản ghi (record)** | Một dòng đầu ra ứng với dòng nguồn nào? | Đơn D002 lấy thông tin từ order_id D002. |
| **Thời điểm (temporal)** | Giá trị đã tồn tại hoặc được biết khi nào? | Giá trị thời tiết được xuất bản sau T0 có dùng được không? |

Không phải hệ thống nào cũng cần lineage từng bản ghi ngay từ đầu. Độ chi tiết nên tương xứng rủi ro: bài tập nhỏ có thể dùng metadata và mã có phiên bản; hệ thống có yêu cầu kiểm toán hoặc quyết định quan trọng thường cần lịch sử sâu hơn.

### 5.2. Phân biệt event time và thời điểm hệ thống biết dữ liệu

Một sự kiện có thể **xảy ra** lúc 09:00 nhưng **đến hệ thống** lúc 09:08. Nếu mô hình cần dự đoán lúc 09:05, bản ghi đó **chưa sẵn có**, ngay cả khi cột event_time ghi 09:00.

| Khái niệm | Câu hỏi |
| --- | --- |
| **Event time / valid time** | Sự kiện có hiệu lực/xảy ra lúc nào? |
| **Ingestion / observed time** | Hệ thống nhận hoặc ghi nhận dữ liệu lúc nào? |
| **Prediction time T0** | Mô hình phải đưa ra dự đoán ở thời điểm nào? |
| **Label maturity time** | Khi nào nhãn được biết đủ chắc chắn để đánh giá? |

Trong một **point-in-time join**, feature dùng cho dự đoán tại T0 phải là phiên bản có hiệu lực và **thực sự có thể truy xuất tại T0** theo logic của hệ thống. Không được lấy bản ghi đã được sửa sau này rồi giả sử mô hình trước đây cũng biết nó.

Ví dụ:

~~~text
09:00  Mua bat dau
09:05  Don duoc xac nhan va can du doan (T0)
09:08  Ban tin "mua" moi den he thong
~~~

Nếu hệ thống vận hành không có thông tin mưa trước 09:08 thì một backtest ở 09:05 **không được dùng bản tin ấy**; kể cả khi dữ liệu lịch sử sau này ghi đúng rằng mưa bắt đầu lúc 09:00.

### 5.3. Khi dữ liệu nguồn được sửa hồi tố

Ví dụ hệ thống sửa delivered_at của D002 từ 10:14 thành 10:15 sau khi đối soát. Một snapshot mới sẽ làm thay đổi chênh lệch từ 14 thành 15 phút, và theo label rule v2 nhãn chuyển từ 0 sang 1. Trường hợp này là **dữ liệu nguồn thay đổi** trong khi **định nghĩa nhãn không đổi**.

Phân biệt rõ hai cơ chế:

- **Source correction:** một giá trị nguồn sai được sửa; giữ nguyên phiên bản rule, tạo snapshot mới, tính lại tài sản dẫn xuất.
- **Definition change:** nguồn giữ nguyên nhưng tiêu chí nhãn/thế nào là một trường dữ liệu đã đổi; tạo phiên bản rule/contract mới và tái tạo dữ liệu liên quan.

Nếu cả hai cùng thay, manifest phải ghi **cả snapshot mới và rule mới**. Không thể suy từ việc “tỷ lệ trễ tăng” rằng hoạt động kinh doanh thực sự xấu đi nếu không loại trừ tác động của thay đổi cách đo.

## 6. Quản lý thay đổi định nghĩa nhãn

### 6.1. Label policy là hợp đồng, không phải một câu comment

Tài liệu định nghĩa nhãn cần chứa tối thiểu:

1. **Tên/mã nhãn:** ví dụ late_over_15m.
2. **Thời điểm dự đoán và đối tượng:** một đơn tại T0, hay một khách hàng trong 30 ngày?
3. **Ngưỡng và toán tử:** > 15 hay ≥ 15; làm tròn trước hay sau so sánh?
4. **Nguồn sự thật:** hệ thống nào xác nhận thời gian giao thực tế?
5. **Đơn vị, múi giờ:** giây/phút, UTC hay giờ địa phương; xử lý daylight saving nếu có.
6. **Quy tắc loại trừ:** đơn hủy, đơn thiếu thông tin, đơn chưa hoàn thành.
7. **Thời điểm chốt nhãn:** nhãn được xem là đã hoàn thiện sau bao lâu?
8. **Phiên bản và người duyệt:** lý do thay đổi, ngày có hiệu lực và phương án chuyển tiếp.

Một ví dụ định nghĩa có thể mã hóa bằng YAML:

~~~yaml
label_definition_id: late15_strict_v1
entity: order
prediction_time: created_at
reference_time: promised_at_T0
outcome_time: delivered_at
eligible_statuses: [delivered]
positive_condition: "delivered_at - promised_at_T0 > 15 minutes"
negative_condition: "delivered_at - promised_at_T0 <= 15 minutes"
missing_policy: "non-delivered or missing timestamps => unlabeled"
unit: minutes
timezone_policy: normalize_to_UTC_before_difference
~~~

Nếu đổi ngưỡng hoặc toán tử, phải cập nhật **label_definition_id**, không sửa tài liệu v1 mà vẫn giữ cùng ID.

### 6.2. Nhãn thủ công cần thêm quy tắc gán và kiểm tra

Trong các bài toán văn bản, hình ảnh hoặc đánh giá chủ quan, nhãn có thể do **người gán nhãn** thực hiện thay vì một công thức thời gian. Khi đó cần quản lý:

- **Hướng dẫn gán nhãn** có ví dụ đúng, sai và trường hợp biên.
- **Phiên bản danh mục nhãn** và định nghĩa từng lớp; cách xử lý nhiều nhãn hoặc lớp “không chắc chắn”.
- **ID người gán và đợt gán** ở metadata được bảo vệ, để truy nguyên trường hợp bất đồng.
- **Kiểm tra chất lượng**: mẫu gán trùng, thảo luận bất đồng, tỷ lệ đồng thuận và quy trình phân xử.
- **Quy tắc sửa nhãn**: sửa lỗi một bản ghi hay cập nhật toàn bộ nhãn theo định nghĩa mới; lưu cả phiên bản trước nếu cần audit.

**Đồng thuận cao không tự động chứng minh nhãn đúng**, vì nhiều người có thể cùng hiểu sai hướng dẫn. Tương tự, một mô hình dự đoán khớp nhãn cũ không nhất thiết phù hợp định nghĩa nghiệp vụ mới.

### 6.3. Bảng đối chiếu trước/sau thay đổi

Trước khi phát hành label v2, nên tạo bảng chuyển đổi trên **cùng snapshot đầu vào**:

| Phân loại chuyển đổi | Diễn giải | Số lượng |
| --- | --- | ---: |
| 0 → 0 | Vẫn âm tính | $n_{00}$ |
| 0 → 1 | Từ âm tính sang dương tính | $n_{01}$ |
| 1 → 0 | Từ dương tính sang âm tính | $n_{10}$ |
| 1 → 1 | Vẫn dương tính | $n_{11}$ |
| Thiếu ↔ có nhãn | Tập đủ điều kiện thay đổi | Cần thống kê riêng |

Nếu chỉ thay quy tắc **> 15** thành **≥ 15** và giữ cùng snapshot, cùng chính sách đủ điều kiện, chỉ các đơn có chênh lệch **đúng 15 phút** có thể đổi 0 → 1. Khi xuất hiện nhiều thay đổi ở loại 1 → 0 hoặc biến mất bản ghi, phải kiểm tra có **thay đổi khác**: nguồn sửa hồi tố, quy tắc làm tròn, danh sách đơn hợp lệ hoặc lỗi pipeline.

Đây là một **bất biến kiểm thử** hữu ích, giúp phát hiện khi thay đổi định nghĩa dữ liệu bị trộn với thay đổi xử lý không được ghi nhận.

### 6.4. Khi nào cần huấn luyện lại?

Không có quy tắc rằng mọi thay đổi nhỏ đều bắt buộc huấn luyện lại ngay. Nhưng cần **đánh giá tác động có hệ thống**:

- Nếu **nhãn huấn luyện** đổi: tập mục tiêu học đã khác, nên xem xét tái tạo tập huấn luyện và huấn luyện lại.
- Nếu **nhãn validation/test** đổi: metrics cũ và mới không so trực tiếp, phải đánh giá lại trên một chuẩn mục tiêu được thống nhất.
- Nếu **feature hoặc đơn vị** đổi: mô hình cũ có thể nhận giá trị sai thang đo, cần xác minh pipeline và tính tương thích triển khai.
- Nếu **thay đổi chỉ là sửa tài liệu không ảnh hưởng phép tính**: có thể chỉ cần cập nhật metadata, vẫn phải kiểm chứng không làm thay kết quả.

Không nên kết hợp một thay đổi mục tiêu với việc đổi đồng thời thuật toán, cách chia tập và bộ dữ liệu rồi quy tất cả chênh lệch cho một nguyên nhân.

## 7. Quy trình thay đổi và phát hành một phiên bản mới

Giả sử nhóm quyết định phát hành **late15_inclusive_v2** thay cho **late15_strict_v1**. Một quy trình thay đổi có kiểm soát gồm:

1. **Đề xuất thay đổi:** ai yêu cầu, vì sao, mục tiêu nghiệp vụ là gì, khi nào dự kiến có hiệu lực? Nêu nguyên văn quy tắc cũ và mới.
2. **Phân loại tác động:** đổi schema, đổi ngữ nghĩa, sửa dữ liệu nguồn hay đổi label policy? Những người dùng downstream nào sẽ bị ảnh hưởng?
3. **Khóa đầu vào để đối chiếu:** chọn cùng một snapshot bất biến để chạy cả v1 và v2.
4. **Tạo phiên bản rule mới:** lưu tài liệu và mã riêng, không thay đổi ngầm đầu ra cũ đã phát hành.
5. **Đối chiếu thay đổi:** kiểm tra số dòng đủ điều kiện, số nhãn dương, số nhãn đổi chiều, phân phối theo khu vực và thời gian.
6. **Kiểm thử bất biến:** ví dụ với thay đổi >15 thành ≥15, chỉ đơn trễ đúng 15 phút được chuyển 0 → 1 trong cùng snapshot và chính sách đủ điều kiện.
7. **Đánh giá tác động đến mô hình:** tái tạo dữ liệu dẫn xuất, huấn luyện/đánh giá lại khi cần; không dùng metric theo v1 để tuyên bố chất lượng theo v2.
8. **Phê duyệt, phát hành và thông báo:** lưu ID phiên bản, tài liệu migration, người duyệt, đường dẫn dữ liệu và mốc bắt đầu áp dụng.
9. **Theo dõi và có kế hoạch quay lui:** nếu phát hiện lỗi, có thể trở lại bản rule/pipeline đã được xác minh và truy lại đúng các phiên bản đầu vào.

### 7.1. Không sửa lịch sử để “mọi thứ chỉ có một phiên bản”

Hai báo cáo từ hai tháng khác nhau có thể phải tiếp tục tham chiếu đến hai label policy khác nhau. Việc **ghi đè label v1 bằng dữ liệu v2 nhưng giữ nguyên tên/ID v1** sẽ phá vỡ khả năng giải thích những kết quả từng được công bố.

Một cách tổ chức:

~~~text
definitions/
  labels/
    late15_strict_v1.yaml
    late15_inclusive_v2.yaml
  schemas/
    order_schema_v2.yaml

snapshots/
  orders_2026_10_snapshot_a/
  orders_2026_10_snapshot_b/

derived/
  snapshot_a__label_v1/
  snapshot_a__label_v2/

reports/
  compare_label_v1_v2_on_snapshot_a.md
~~~

Đây là sơ đồ **minh họa cấu trúc tên**, không nhất thiết phải triển khai đúng số tầng thư mục hoặc lưu dữ liệu lớn trong Git. Quan trọng là **bất kỳ đầu ra nào cũng truy ngược được tới snapshot và định nghĩa đã sử dụng**.

### 7.2. Ma trận tương thích và kế hoạch chuyển tiếp

| Tài sản hoặc consumer | Dùng v1 được không? | Dùng v2 được không? | Việc cần kiểm tra |
| --- | --- | --- | --- |
| Bộ tạo nhãn đã lưu cùng mã v1 | Có | Không tự động | Cập nhật phép so sánh, giữ khả năng chạy v1. |
| Model được huấn luyện cho nhãn v1 | Có, với mục tiêu v1 | Không nên mặc định | Đánh giá lại hoặc huấn luyện lại với mục tiêu v2. |
| Dashboard tỷ lệ đơn trễ | Có nếu ghi rõ v1 | Có nếu ghi rõ v2 | Cập nhật định nghĩa chỉ số, chú thích mốc chuyển. |
| Báo cáo so sánh tháng trước | Có, nếu snapshot/rule cũ còn | Không thể diễn giải ngược tùy ý | So cùng tiêu chuẩn hoặc trình bày rõ không tương đương. |
| Consumer chỉ đọc order_id/created_at | Thường không ảnh hưởng | Thường không ảnh hưởng | Kiểm tra hợp đồng và việc dữ liệu nguồn có đổi không. |

Nếu cần duy trì đồng thời hai định nghĩa trong giai đoạn chuyển tiếp, có thể xuất **hai cột nhãn được đặt tên có phiên bản**, hoặc duy trì hai dataset dẫn xuất riêng. Tránh để một cột mang tên chung như **is_late** thay đổi nghĩa âm thầm mà không nâng phiên bản contract.

### 7.3. Phát hành và quay lui không phải chỉ đổi con trỏ file

Nếu mô hình v2 đã được triển khai, rollback có thể đòi hỏi **cả**:

- Pipeline xử lý feature phù hợp.
- Model artifact của phiên bản cũ.
- Quy tắc nhãn dùng để báo cáo, kiểm thử và giám sát.
- Schema giao tiếp với consumer.
- Các ngưỡng quyết định và cách giải thích đầu ra.

Không nên trả lại model cũ nếu feature đầu vào đã thay đổi đơn vị mà không có adapter hoặc cơ chế bảo đảm tương thích. Quay lui an toàn là khôi phục **một bộ thành phần đã kiểm chứng chung**, không chỉ thay tên model.

## 8. Phiên bản dữ liệu và đánh giá khả năng khái quát hóa

Để so sánh mô hình học máy cổ điển, người học cần tách riêng:

1. **Tập dữ liệu nào được sử dụng?**
2. **Mục tiêu/nhãn theo định nghĩa nào?**
3. **Dữ liệu được chia thế nào?**
4. **Tiền xử lý học tham số trên tập nào?**
5. **Chỉ số được đo trên tập nào và theo ngưỡng nào?**

### 8.1. Split ID và tập đánh giá bất biến

Giả sử một nhóm dùng những đơn được tạo:

| Tập | Giai đoạn giả định | Mục đích |
| --- | --- | --- |
| **Train** | Tháng 7–8/2026 | Fit tiền xử lý và tham số mô hình. |
| **Validation** | Tháng 9/2026 | Chọn model, feature, siêu tham số và ngưỡng. |
| **Test** | Tháng 10/2026 | Đánh giá cuối sau khi chốt mọi lựa chọn. |

Các tháng chỉ là ví dụ; ở thời điểm xây dựng thí nghiệm, các **nhãn phải đã đủ thời gian hoàn thiện**. Nhãn của một đơn được tạo vào cuối ngày có thể chưa có lúc chốt dữ liệu; cần tách ngày tạo đơn với ngày nhãn trở nên sẵn sàng.

Để tái tạo, lưu **split ID** và quy tắc chia, tốt hơn nữa lưu định danh các mẫu trong từng tập theo chính sách phù hợp. Nếu bản nguồn có bản ghi trùng/được sửa, cần xác định điều gì xảy ra với ranh giới các tập.

Những thao tác như **điền thiếu bằng trung bình, chuẩn hóa bằng thống kê, lựa chọn feature dựa vào nhãn, PCA và mã hóa danh mục bằng cách fit từ dữ liệu** phải được fit **trên train**, rồi áp dụng đúng biến đổi đã fit lên validation/test.

### 8.2. Thay đổi định nghĩa nhãn làm thay đổi điều gì?

Giả sử model v1 được đánh giá trên test với label rule v1, còn model v2 được đánh giá trên cùng danh sách đơn nhưng với label rule v2. Kể cả khi dữ liệu feature không đổi, **thước đo đã thay đổi**. Hai giá trị recall:

$$
\operatorname{Recall}=\frac{TP}{TP+FN}
$$

sử dụng **số lượng dương tính thật $TP+FN$** theo định nghĩa nhãn của lần đánh giá tương ứng. Vì tập dương tính có thể khác, chênh lệch recall không nhất thiết phản ánh cải thiện năng lực dự đoán.

Nếu muốn đánh giá liệu một cách huấn luyện mới có tốt hơn cách cũ cho **mục tiêu v2**, so hai mô hình trên **cùng tập test được gán nhãn theo v2**; tập này phải được giữ độc lập khỏi quá trình chọn mô hình. Nếu phải sử dụng lại tập đã xem nhiều lần để phát triển, cần thừa nhận giới hạn đánh giá và cân nhắc thu thập **tập kiểm tra mới**.

### 8.3. Nhãn đến muộn và thiên lệch dữ liệu chưa hoàn tất

Đơn có thể chưa được giao vào thời điểm chụp snapshot. Nếu chỉ giữ các đơn đã giao quá nhanh, tập dữ liệu có thể không đại diện cho những đơn giao lâu, đặc biệt là các trường hợp trễ nghiêm trọng.

Một cách xử lý là định nghĩa **thời gian hoàn thiện nhãn** (*label maturity window*) và chỉ đưa vào tập huấn luyện/đánh giá các đơn đã có đủ thời gian để quan sát kết quả theo chính sách đã thống nhất. Nếu không thể thu đủ kết quả cho một nhóm, phải chỉ ra **thiên lệch chọn mẫu** hoặc giới hạn của tập; không im lặng biến nhãn thiếu thành 0.

Đối với bài toán mà kết quả có thể bị **kiểm duyệt** (*censoring*) theo thời gian, các phương pháp thông thường có thể không đủ; cần cân nhắc mô hình thời gian đến sự kiện hoặc chính sách thu thập nhãn phù hợp thay vì áp dụng nhãn nhị phân không hợp lệ.

### 8.4. Dữ liệu bất biến không có nghĩa phân phối thế giới bất biến

Một snapshot có thể được bảo toàn nguyên vẹn nhưng môi trường triển khai thay đổi. Cần phân biệt:

| Hiện tượng | Ví dụ | Có phải đổi rule dữ liệu không? |
| --- | --- | --- |
| **Schema drift** | Một cột đổi kiểu từ số sang chuỗi. | Có thể là thay đổi cấu trúc, cần kiểm tra hợp đồng. |
| **Data/feature drift** | Tỷ lệ đơn từ khu vực xa tăng mạnh. | Không nhất thiết; có thể là thay đổi phân phối thực. |
| **Label prevalence shift** | Tỷ lệ đơn trễ tăng trong tháng mưa. | Không nhất thiết; kiểm tra cùng định nghĩa nhãn. |
| **Concept drift** | Cùng feature nhưng quan hệ với xác suất trễ thay đổi. | Không nhất thiết; mô hình có thể cần cập nhật. |
| **Definition drift** | Đổi từ trễ >15 phút thành trễ ≥15 phút. | **Có:** mục tiêu hoặc phép đo đổi. |
| **Source correction** | Hệ thống sửa giờ giao của một số đơn. | Rule có thể giữ nguyên nhưng snapshot thay. |

Để kết luận có *concept drift*, cần nhiều bằng chứng hơn một mức thay đổi metric: kiểm tra độ ổn định của nhãn, cách thu thập, quy tắc xử lý và sự dịch chuyển phân phối.

## 9. Thực hành Python: tạo nhãn hai phiên bản và kiểm tra thay đổi

Ví dụ dưới dùng **pandas** để xử lý bốn đơn ở phần 2, tạo hai cột nhãn theo đúng hai quy tắc. Chương trình minh họa xử lý timestamp theo UTC và giữ trạng thái thiếu cho đơn chưa có kết quả giao hợp lệ.

~~~python
import pandas as pd

# Du lieu HOAN TOAN GIA DINH de minh hoa.
rows = [
    {
        "order_id": "D001", "order_status": "delivered",
        "promised_at_T0": "2026-10-10T09:40:00+07:00",
        "delivered_at": "2026-10-10T09:57:00+07:00",
    },
    {
        "order_id": "D002", "order_status": "delivered",
        "promised_at_T0": "2026-10-10T10:00:00+07:00",
        "delivered_at": "2026-10-10T10:15:00+07:00",
    },
    {
        "order_id": "D003", "order_status": "delivered",
        "promised_at_T0": "2026-10-10T11:00:00+07:00",
        "delivered_at": "2026-10-10T11:08:00+07:00",
    },
    {
        "order_id": "D004", "order_status": "cancelled",
        "promised_at_T0": "2026-10-10T12:30:00+07:00",
        "delivered_at": None,
    },
]

df = pd.DataFrame(rows)
assert df["order_id"].is_unique

promised = pd.to_datetime(
    df["promised_at_T0"], utc=True, errors="raise"
)
delivered = pd.to_datetime(
    df["delivered_at"], utc=True, errors="coerce"
)

eligible = df["order_status"].eq("delivered") & delivered.notna()

# Don da giao ma thieu delivered_at can duoc bao loi / dieu tra.
unresolved = df["order_status"].eq("delivered") & delivered.isna()
if unresolved.any():
    raise ValueError("Delivered order has no valid delivered_at")

lateness = (delivered - promised).dt.total_seconds() / 60.0

# Kieu Int64 co the bieu dien ca 0, 1 va <NA>.
label_v1 = pd.Series(pd.NA, index=df.index, dtype="Int64")
label_v2 = pd.Series(pd.NA, index=df.index, dtype="Int64")

label_v1.loc[eligible] = (lateness.loc[eligible] > 15).astype(int)
label_v2.loc[eligible] = (lateness.loc[eligible] >= 15).astype(int)

df["late15_strict_v1"] = label_v1
df["late15_inclusive_v2"] = label_v2

print(
    df[["order_id", "late15_strict_v1", "late15_inclusive_v2"]]
    .to_string(index=False)
)

# Voi cung snapshot va chinh sach eligible, chi mau dung 15
# phut moi co the doi tu 0 sang 1.
changed = eligible & label_v1.ne(label_v2).fillna(False)
assert df.loc[changed, "order_id"].tolist() == ["D002"]
assert all(lateness.loc[changed].eq(15))
~~~

Kết quả kỳ vọng:

~~~text
order_id  late15_strict_v1  late15_inclusive_v2
    D001                 1                    1
    D002                 0                    1
    D003                 0                    0
    D004              <NA>                 <NA>
~~~

Trong ví dụ trên, thời điểm giao đã biết sau khi đơn hoàn tất nên chỉ dùng **tính nhãn và đánh giá**, không được dùng làm feature của dự đoán tại T0. Chương trình **không tự huấn luyện mô hình** và không phát sinh tệp dữ liệu; nó chỉ minh họa sự khác nhau giữa hai định nghĩa.

### 9.1. Khi chuyển sang file dữ liệu thật

Quy trình nên tách:

1. **Raw snapshot** có ID và checksum trước khi biến đổi.
2. **Kiểm tra schema và quy tắc nghiệp vụ**: trạng thái đơn, thời điểm, khóa duy nhất, giá trị không hợp lệ.
3. **Bước tạo nhãn có phiên bản**: cùng mã có thể thực thi rule rõ ràng được tham số hóa hoặc mỗi phiên bản có mã lưu trữ riêng.
4. **Bước so sánh hai nhãn trên cùng snapshot**, tạo báo cáo tác động.
5. **Đầu ra có ID riêng** và manifest chứa dataset, code, label rule, thời gian chạy, số dòng và checksum.

Không tự động chuyển mọi timestamp không parse được thành missing rồi đưa vào lớp 0. Trong đoạn ví dụ, **errors="coerce"** được dùng để cho phép None ở đơn cancelled; đối với đơn **delivered** nhưng timestamp không hợp lệ, chương trình **chủ động báo lỗi**.

### 9.2. Tính checksum bằng thư viện chuẩn

Có thể kiểm tra checksum của một file snapshot trong **một chương trình quản lý dữ liệu** như sau:

~~~python
from hashlib import sha256
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


# Chi goi khi file snapshot thuc su ton tai va da duoc cap quyen.
# print(sha256_file(Path("data/raw/orders_snapshot_a.csv")))
~~~

Hash kiểm tra **tính toàn vẹn byte của file cụ thể**, không bảo đảm dữ liệu đã được gán nhãn đúng, không chứng minh tính hợp pháp của nguồn và không thay thế các kiểm thử logic. Hash nên được ghi cùng thông tin kích thước, định dạng, schema và nguồn.

### 9.3. Kiểm thử thay đổi nhãn

Với quy tắc >15 sang ≥15 trên cùng dữ liệu, có thể dùng các bất biến:

~~~text
Input snapshot khong doi
   -> So dong eligible khong doi
   -> Don khong dung 15 phut: nhan khong doi
   -> Don dung 15 phut: 0 sang 1
   -> Khong co chuyen 1 sang 0
   -> Don chua du dieu kien: nhan van thieu
~~~

Nếu kiểm tra thất bại, trước tiên điều tra **nguồn dữ liệu, phép làm tròn, múi giờ, chính sách loại trừ và mã phiên bản**. Đừng vội coi đó là “mô hình hoạt động kém” khi lỗi nằm ở quy tắc dữ liệu.

## 10. Giám sát thay đổi dữ liệu và đánh giá tác động

Một thay đổi cần được theo dõi bằng các số liệu có thể kiểm tra, thay vì chỉ nói “dataset mới đã tốt hơn”.

### 10.1. Báo cáo đối chiếu phiên bản

Ví dụ các mục cần có khi đối chiếu v1/v2:

| Nhóm kiểm tra | Số liệu hoặc câu hỏi |
| --- | --- |
| **Quy mô** | Bao nhiêu dòng nguồn, dòng hợp lệ, dòng trùng, dòng nhãn thiếu? |
| **Khóa và sự kiện** | Số order_id mới/mất, số thời điểm giao bị sửa? |
| **Schema** | Cột nào thêm/bớt/đổi kiểu, giá trị hợp lệ có thay đổi không? |
| **Nhãn** | Số mẫu 0→1, 1→0, 0→0, 1→1 và thiếu↔có nhãn? |
| **Phân phối** | Tỷ lệ nhãn dương theo tháng, khu vực, giờ đặt hàng? |
| **Tính khả dụng** | Feature nào đến sau T0, thay đổi độ trễ cập nhật? |
| **Lineage** | Bảng nào, model nào, báo cáo nào dùng phiên bản cũ? |
| **Đánh giá mô hình** | Chỉ số trên cùng một chuẩn nhãn, cùng phép chia, cùng tập đo? |

Lưu ý tỷ lệ dương phải có **mẫu số rõ ràng**, ví dụ chỉ các đơn đã giao có nhãn hợp lệ, không phải tất cả đơn được tạo bao gồm cả đơn hủy. Khi số mẫu của một nhóm rất nhỏ, phần trăm có thể dao động mạnh và không nên diễn giải quá mức.

### 10.2. Báo cáo sai số có thể mất ý nghĩa khi nhãn đổi

Giả sử nhóm từng phân tích **false negative** là đơn bị dự đoán không trễ nhưng thực sự trễ theo rule v1. Sau khi đổi rule v2, các đơn giao trễ đúng 15 phút trở thành dương tính. Một số mẫu trước đây là **true negative** có thể chuyển thành **false negative** nếu dự đoán không đổi.

Vì thế khi phân tích lỗi, luôn ghi:

- Model run ID.
- Dataset snapshot ID.
- Label definition ID.
- Tập đánh giá.
- Ngưỡng dự đoán hoặc chính sách quyết định.
- Thời điểm trích xuất dữ liệu và ngày hoàn thiện nhãn.

Một biểu đồ lỗi không ghi định nghĩa nhãn có thể gây hiểu nhầm cho người ra quyết định.

### 10.3. Chọn cách phản ứng theo loại thay đổi

| Phát hiện | Bước đầu phù hợp |
| --- | --- |
| Một cột bắt buộc biến mất | Dừng pipeline, báo vi phạm contract, làm rõ với nguồn. |
| Đơn vị cột đổi từ mét sang km | Xác nhận ngữ nghĩa, sửa mapping/feature và kiểm thử tương thích. |
| Một số nhãn bị sửa do đối soát | Tạo snapshot mới, lập bảng diff và phân tích tác động. |
| Quy tắc nhãn đổi từ >15 sang ≥15 | Tạo label rule mới, đối chiếu cùng snapshot, đánh giá lại mô hình. |
| Dữ liệu mới khác phân phối nhưng rule không đổi | Đánh giá drift và chất lượng trên dữ liệu mới; cân nhắc cập nhật mô hình. |
| Nguồn cung cấp dữ liệu đến muộn | Kiểm tra point-in-time availability, sửa quy trình ghép feature và thu thập nhãn. |

Không phải mọi thay đổi đều xấu. Một số bản sửa hồi tố làm dữ liệu **đúng hơn**; thay đổi định nghĩa nhãn có thể làm mục tiêu nghiệp vụ **phù hợp hơn**. Vấn đề cần tránh là **thay đổi không có dấu vết và so sánh kết quả khác chuẩn như thể chúng cùng một điều kiện**.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Ghi đè orders.csv mà không lưu bản cũ | Không truy lại được thí nghiệm cũ. | Snapshot bất biến, ID phiên bản và checksum. |
| Chỉ lưu Git commit của mã | Không biết chính xác dữ liệu nào đã được dùng. | Manifest gắn commit với snapshot ID và label definition ID. |
| Đổi tên cột nhưng không cập nhật contract | Consumer có thể lỗi hoặc đọc nhầm. | Version contract, kiểm thử schema và quy trình migration. |
| Giữ tên nhãn cũ sau khi đổi toán tử/ngưỡng | Metrics các lần chạy bị so sai mục tiêu. | Tạo phiên bản label mới và báo cáo tác động. |
| Coi đơn không có nhãn là âm tính | Làm méo phân phối và đánh giá. | Chính sách eligible/missing rõ ràng, kiểm tra độ hoàn thiện nhãn. |
| Dùng thời gian giao thực tế làm feature tại T0 | Rò rỉ thông tin từ tương lai. | Point-in-time validation, data contract ghi thời điểm khả dụng. |
| Dùng feature đến hệ thống sau T0 chỉ vì event_time trước T0 | Backtest có thông tin mà hệ thống thật không có. | Kiểm tra cả thời điểm xảy ra và thời điểm dữ liệu sẵn sàng. |
| So hai model trên hai định nghĩa test label khác nhau | Không biết khác biệt do model hay tiêu chí. | Cùng chuẩn nhãn, cùng tập đánh giá độc lập. |
| Bỏ qua bản sửa nguồn hồi tố | Kết quả cũ khó lặp lại hoặc dữ liệu sai vẫn lan truyền. | Lưu snapshot, correction log và recompute lineage. |
| Chỉ theo dõi trung bình tỷ lệ nhãn | Không phát hiện vấn đề theo nhóm hoặc thời gian. | Phân tích theo khu vực, tháng, thời điểm và cỡ mẫu. |
| Commit dữ liệu khách hàng và secrets lên kho chung | Rủi ro bảo mật và quyền riêng tư. | Kho có phân quyền, manifest chỉ giữ metadata an toàn. |

## 12. Bài tập tự luyện

### Bài 1 — Phân biệt các loại thay đổi

Một nhóm có bộ dữ liệu đơn hàng và gặp bốn sự kiện:

a. Hệ thống nguồn sửa thời điểm giao của 120 đơn sau khi đối soát.

b. Cột quãng đường trước đây được tính bằng mét, nay được xuất bằng km.

c. Quy tắc nhãn đổi từ trễ hơn 15 phút thành trễ từ 15 phút trở lên.

d. Dữ liệu năm nay có nhiều đơn ở khu vực ngoại thành hơn năm trước nhưng schema và quy tắc giữ nguyên.

Hãy phân loại mỗi sự kiện và nêu phiên bản/tài liệu cần cập nhật.

### Bài 2 — Tính và so sánh nhãn

Cho ba đơn đã giao, có thời gian chậm so với cam kết tại T0 lần lượt là **14, 15, 16 phút**.

a. Tính nhãn theo rule v1: trễ >15 phút.

b. Tính nhãn theo rule v2: trễ ≥15 phút.

c. Có bao nhiêu nhãn đổi từ 0 sang 1? Có nhãn nào từ 1 sang 0 không?

### Bài 3 — Point-in-time leakage

Một đơn được xác nhận lúc 08:30. Cảm biến ghi sự kiện mưa có event_time 08:20 nhưng bản tin chỉ được chuyển đến hệ thống lúc 08:35. Hệ thống phải dự đoán tại 08:30.

Có thể dùng bản tin đó làm feature để tái hiện dự đoán tại 08:30 không? Hãy giải thích dựa trên hai loại thời gian.

### Bài 4 — Thẩm định báo cáo mô hình

Báo cáo A ghi: “Logistic regression, recall = 0,80”. Báo cáo B ghi: “Random forest, recall = 0,85”. Không có thông tin nào khác.

Hãy liệt kê **ít nhất sáu thông tin** cần đối chiếu trước khi kết luận mô hình B tốt hơn A.

### Bài 5 — Thiết kế manifest

Bạn cần tái tạo một lần huấn luyện tháng trước. Hãy đề xuất manifest tối thiểu cho biết dữ liệu, nhãn, feature, mã, môi trường, split, mô hình và báo cáo. Phân biệt **checksum của file** với **phiên bản quy tắc tạo nhãn**.

### Bài 6 — Chỉ số thay đổi có phải lỗi mô hình không?

Trên cùng snapshot có 1.000 đơn **đã giao và đủ nhãn**. Rule v1 có 180 đơn dương tính. Rule v2 chuyển thêm 20 đơn trễ đúng 15 phút từ 0 sang 1 và không đổi các nhãn khác.

a. Tỷ lệ dương của v1 và v2 là bao nhiêu?

b. Nếu một mô hình giữ nguyên các dự đoán, có thể so recall v1 với recall v2 để tuyên bố mô hình bị giảm chất lượng hay không?

c. Bảng chuyển nhãn phải có bao nhiêu dòng 0→1 và 1→0?

### Bài 7 — Quy trình công bố

Một bên cung cấp dữ liệu thông báo sẽ bỏ cột cũ **distance_m** và thay bằng **distance_km** từ tháng tới. Bạn phụ trách pipeline feature đã được huấn luyện trên distance_m.

Hãy đề xuất các bước trước khi triển khai: kiểm tra hợp đồng, thử chuyển đổi, đánh giá tương thích, lưu phiên bản, thông báo consumer và phương án rollback.

### Gợi ý tự đối chiếu

1. (a) **Source correction**: tạo snapshot mới, ghi diff/lineage; label có thể phải tính lại. (b) **Semantic/unit change**: version contract/feature mapping, đảm bảo chuyển đổi đúng. (c) **Label definition change**: rule ID mới, bảng đối chiếu và đánh giá lại. (d) **Data/feature drift**: kiểm tra phân phối và chất lượng ngoài mẫu, không mặc định rule đổi.
2. (a) v1 = **[0,0,1]**. (b) v2 = **[0,1,1]**. (c) Có **1** nhãn 0→1; **0** nhãn 1→0.
3. **Không**, vì lúc 08:30 hệ thống chưa nhận bản tin (ingestion/availability time 08:35), dù event_time là 08:20. Dùng bản tin trong backtest sẽ đưa thông tin chưa có tại thời điểm quyết định.
4. Cần so: snapshot dữ liệu, định nghĩa nhãn, cách chia và ID tập đánh giá, thời điểm dự đoán, các feature có sẵn tại thời điểm đó, tiêu chí recall cùng lớp dương, ngưỡng quyết định, cách xử lý thiếu, pipeline/siêu tham số, tính độc lập của test và độ không chắc chắn do cỡ mẫu.
5. Manifest có thể gồm run_id, dataset_snapshot_id, checksum, schema_version, label_definition_id, feature_definition_id, Git commit, environment/lockfile, split_id, model config, artifacts, metrics và tập đánh giá. Checksum xác nhận **byte** của file; label_definition_id xác nhận **quy tắc ngữ nghĩa**, hai thứ không thay thế nhau.
6. (a) v1 = **180/1000 = 18%**, v2 = **200/1000 = 20%**. (b) **Không thể kết luận trực tiếp**, vì tập dương tính và mẫu số recall đã đổi. (c) **20** dòng 0→1, **0** dòng 1→0.
7. Version contract mới, xác nhận đơn vị và thời điểm bắt đầu, tạo mapping **distance_m = distance_km × 1000** nếu cùng ngữ nghĩa quãng đường, kiểm thử các ví dụ, so feature trước/sau trên mẫu đối chiếu, kiểm tra pipeline/model, giữ artifact cũ tương thích, phát hành và thông báo migration, chuẩn bị rollback theo cả pipeline và contract.

## 13. Checklist trước khi công bố dữ liệu hoặc kết quả

Một người kiểm tra có thể dùng danh sách sau:

- [ ] Đã ghi **snapshot ID**, đường dẫn lưu và checksum hoặc cơ chế bảo đảm toàn vẹn thích hợp?
- [ ] Đã ghi **schema/data contract** và giải thích rõ các cột, đơn vị, miền giá trị, khóa?
- [ ] Đã ghi **label definition ID**, quy tắc chính xác, trường hợp biên và chính sách missing?
- [ ] Đã xác định **thời điểm dự đoán**, thời điểm feature sẵn sàng và thời điểm nhãn hoàn thiện?
- [ ] Đã lưu **lineage** từ nguồn đến bảng feature, nhãn, split, model và metrics?
- [ ] Đã kiểm tra **data leakage**, nhất là dữ liệu đến muộn và thống kê fit ngoài train?
- [ ] Đã báo cáo **số lượng bản ghi, tỷ lệ thiếu, tỷ lệ dương và thay đổi so với phiên bản trước**?
- [ ] Nếu đổi định nghĩa, đã đối chiếu **0→1, 1→0 và thiếu↔có nhãn** trên cùng snapshot?
- [ ] Đã ghi **split ID, commit, config, phiên bản môi trường, run ID** cho mỗi thí nghiệm?
- [ ] Đã kiểm tra quyền truy cập và **không lưu secrets hoặc dữ liệu nhạy cảm trong manifest/báo cáo công khai**?
- [ ] Đã thông báo consumer, chuẩn bị migration và rollback cho thay đổi phá vỡ?
- [ ] Đã giữ **test độc lập** và mô tả rõ những giới hạn của kết luận?

## 14. Tổng kết

**Phiên bản dữ liệu** xác định *những quan sát nào đã được dùng*. **Nguồn gốc và lineage** giải thích *quan sát và kết quả được tạo ra qua những bước nào*. **Phiên bản định nghĩa dữ liệu/nhãn** xác định *mỗi giá trị và lớp mục tiêu thực sự mang ý nghĩa gì*. Ba lớp thông tin này độc lập nhưng phải được liên kết trong mỗi lần huấn luyện, đánh giá và triển khai.

Một thay đổi nhỏ như chuyển **trễ >15 phút** thành **trễ ≥15 phút** có thể làm đổi nhãn, tỷ lệ lớp dương, các mẫu false negative và chỉ số recall, dù mô hình không đổi. Vì vậy, muốn kết luận một mô hình học máy **tốt hơn, xấu hơn hoặc khái quát hóa tốt hơn**, trước hết phải bảo đảm các kết quả đang được so sánh trên **dữ liệu, quy tắc nhãn và tiêu chí đánh giá đã được xác định rõ**.

Mục tiêu cuối cùng không chỉ là lưu nhiều phiên bản, mà là **đủ bằng chứng để tái tạo thí nghiệm, tìm nguyên nhân chênh lệch, phát hiện lỗi và đưa ra quyết định dựa trên dữ liệu đáng tin cậy**.
