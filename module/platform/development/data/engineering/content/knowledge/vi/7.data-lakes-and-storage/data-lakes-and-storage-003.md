# Thiết kế đường dẫn, cấu trúc thư mục và quy ước tổ chức dataset

Một data lake có thể chứa dữ liệu đúng nhưng vẫn khó sử dụng nếu không biết prefix nào là đầu vào hoàn tất, ngày trong đường dẫn có ý nghĩa gì hoặc những tệp nào thuộc cùng một phiên bản bảng. Khi retry, backfill và thay đổi schema tăng lên, cách tổ chức tùy tiện có thể dẫn đến đọc trùng, bỏ sót dữ liệu hoặc dọn nhầm đầu vào cần thiết.

Thiết kế đường dẫn cần phục vụ ba mục đích: **nhận diện dataset, hỗ trợ đọc và vận hành, giữ ranh giới quyền cùng vòng đời dữ liệu**. Tên thư mục là một phần của thiết kế; nó không thay thế catalog, hợp đồng, cơ chế công bố hoặc metadata bảng.

Trong chương data lake và lưu trữ của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt dataset logic với vị trí vật lý và prefix lưu trữ.
- Tổ chức namespace theo trách nhiệm, nguồn, miền và lớp xử lý.
- Chọn ý nghĩa ngày, phân vùng và tên tệp phù hợp.
- Thiết kế phạm vi batch, attempt và manifest để tránh đọc dữ liệu chưa hoàn tất.
- Hiểu ranh giới giữa thư mục tệp thông thường với bảng được quản lý bằng metadata.
- Kết nối tổ chức lưu trữ với Spark, dbt, lineage và thực hành DataOps.

Các đường dẫn trong bài là ví dụ tương đối dưới một gốc lưu trữ được cấu hình. Chúng không trỏ tới một bucket, tài khoản hoặc thư mục thực tế cần tạo.

## 1. Dataset không chỉ là một thư mục

Một dataset là tập dữ liệu có mục đích và hợp đồng xác định. Nó cần được nhận diện bằng những thông tin như:

- Tên logic ổn định và chủ sở hữu.
- Grain, khóa, schema và đơn vị.
- Nguồn hoặc miền nghiệp vụ liên quan.
- Độ mới, phạm vi lịch sử và cách cập nhật.
- Quyền, thời hạn lưu và giao diện sử dụng.
- Vị trí lưu cùng cơ chế xác định tệp hoặc phiên bản hợp lệ.

Một dataset có thể gồm nhiều tệp, phân vùng hoặc phiên bản. Ngược lại, một prefix chứa nhiều định dạng và tập dữ liệu không tự trở thành một dataset nhất quán.

Có thể hình dung:

```text
Tên logic: sales.order_items
    -> hợp đồng và catalog
    -> vị trí được phép đọc
    -> schema, phân vùng và phiên bản dữ liệu
    -> tập tệp thuộc bản công bố hoặc bảng
```

Người dùng nên dựa vào tên logic cùng giao diện được công bố khi có thể. Nếu mọi truy vấn tự ghép một đường dẫn vật lý, thay đổi nơi lưu sẽ làm tăng số phụ thuộc phải chuyển đổi.

## 2. Thư mục và prefix không luôn có cùng ngữ nghĩa

Trong hệ thống tệp, thư mục thường là đối tượng có quan hệ phân cấp. Trong một số dịch vụ object storage, hình ảnh thư mục được dựng từ prefix của object key.

Ví dụ, tài liệu AWS mô tả general purpose bucket của S3 có namespace phẳng; giao diện trình bày các object chung prefix thành thư mục. Xem [cách S3 tổ chức object theo folder](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-folders.html).

Với key:

```text
raw/commerce/order_changes/ingest_date=2026-11-21/part-00000.jsonl.gz
```

phần trước tên tệp có thể là prefix, không nhất thiết là chuỗi thư mục có mọi hành vi giống hệ thống tệp cục bộ. Các dịch vụ và loại lưu trữ khác nhau có ngữ nghĩa riêng, cần được xác minh.

### 2.1. Hệ quả cho thiết kế

- Không giả định đổi tên một prefix là thao tác nguyên tử trên mọi tệp.
- Không coi một lần liệt kê thư mục là giao dịch cho toàn dataset.
- Không dùng thời điểm sửa object để thay thế thời gian nghiệp vụ nếu chưa có hợp đồng.
- Không giả định một dấu hiệu hoàn tất có cùng ý nghĩa trên mọi bộ máy đọc.
- Cần biết quyền, vòng đời và cơ chế cập nhật được thực thi ở mức nào.

Một thao tác chuyển vị trí có thể phải tạo object mới và xử lý object cũ hoặc thay metadata theo cơ chế nền tảng. Thiết kế công bố phải dựa trên những bảo đảm thực tế được hỗ trợ.

## 3. Chọn các chiều tổ chức namespace

Những chiều thường cần phân biệt:

| Chiều tổ chức | Mục đích | Ví dụ |
| --- | --- | --- |
| Môi trường | Giới hạn phát triển, kiểm tra và phục vụ thực tế | dev, test, prod |
| Lớp dữ liệu | Phân biệt ý nghĩa và trách nhiệm xử lý | raw, standardized, curated, published |
| Nguồn | Truy vết dữ liệu chưa hợp nhất | commerce, partner_feed |
| Miền | Tổ chức sản phẩm theo nghiệp vụ | sales, inventory |
| Dataset | Nhận diện tập có hợp đồng riêng | order_changes, order_items |
| Phạm vi dữ liệu | Giảm đọc và hỗ trợ vòng đời khi phù hợp | ingest_date hoặc order_business_date |
| Phiên xử lý | Phân biệt đầu vào logic và lần thử vật lý | batch_id, attempt_id |
| Phiên bản giao diện | Tách thay đổi không tương thích khi cần | v1, v2 |

Không bắt buộc đưa tất cả thành thư mục. Môi trường có thể được tách bằng tài khoản, container hoặc gốc lưu trữ; một số thông tin thích hợp hơn trong catalog và manifest.

### 3.1. Không thêm cấp chỉ để mô tả cùng một điều nhiều lần

Một đường dẫn quá dài như môi trường-nền tảng-lớp-vùng-nhóm-miền-dự án-nguồn-dataset có thể khó quản lý nếu nhiều thành phần thay đổi theo tổ chức.

Nên giữ những thành phần có mục đích rõ về định danh, đọc, quyền hoặc vận hành. Cơ cấu phòng ban có thể đổi; tên dataset không nên phụ thuộc vào tên một cá nhân hay một nhóm tạm thời nếu không có lý do.

### 3.2. Môi trường và quyền

Tách tên `prod/` và `dev/` không tự ngăn truy cập chéo. Quyền phải được cấu hình ở các cơ chế tương ứng của nền tảng, catalog và bộ máy đọc.

Khi cần ranh giới mạnh về chính sách, chi phí hoặc vận hành, có thể phải tách tài nguyên ở mức cao hơn prefix. Lựa chọn cần dựa trên yêu cầu, không chỉ sự thuận tiện khi nhìn cây thư mục.

## 4. Tổ chức theo lớp và trách nhiệm

Một cấu trúc minh họa dưới gốc của môi trường:

```text
raw/
  commerce/
    order_changes/

standardized/
  sales/
    order_items/

curated/
  sales/
    orders/

published/
  sales/
    daily_paid_orders/

metadata/
  manifests/
  contracts/

temporary/
quarantine/
```

| Vùng | Vai trò | Lưu ý |
| --- | --- | --- |
| Raw | Giữ đầu vào gần biểu diễn nguồn và metadata | Không tự bảo đảm đầu vào đã đủ hoặc hợp lệ nghiệp vụ |
| Standardized | Kiểu, đơn vị, khóa và thời gian đã được chuẩn hóa | Grain và chính sách trùng, xóa, cập nhật phải rõ |
| Curated | Thực thể và mô hình nghiệp vụ dùng lại | Có định nghĩa, lịch sử và quan hệ phù hợp |
| Published | Giao diện hoặc kết quả được công bố | Có quyền, độ mới và điều kiện hoàn tất |
| Metadata | Manifest, hợp đồng và thông tin điều khiển theo thiết kế | Không trộn vào tập tệp mà bộ máy coi là dữ liệu nghiệp vụ |
| Temporary | Kết quả chưa được công bố hoặc tài nguyên tạm | Có chủ sở hữu và điều kiện dọn an toàn |
| Quarantine | Dữ liệu lỗi cần điều tra hoặc xử lý lại | Giữ lý do, nguồn gốc, quyền và vòng đời phù hợp |

Các tên có thể thay đổi theo tổ chức. Điều cần giữ là mỗi vùng có mục đích, quyền ghi và quy tắc chuyển dữ liệu rõ ràng.

Không coi việc chuyển tệp từ `raw` sang `curated` là bằng chứng đã thực hiện chuẩn hóa. Chất lượng phải được xác minh bằng biến đổi và kiểm tra, không bằng tên prefix.

## 5. Chọn ngày trong đường dẫn

Một ngày trong đường dẫn có thể là:

- Ngày nền tảng tiếp nhận dữ liệu.
- Ngày sự kiện xảy ra.
- Ngày nghiệp vụ sau chuyển múi giờ.
- Ngày snapshot đại diện.
- Ngày tác vụ chạy hoặc bản công bố được tạo.

Không nên dùng một tên chung `date=` rồi để người đọc tự đoán.

### 5.1. Raw theo ngày tiếp nhận

Ví dụ:

```text
raw/commerce/order_changes/
  ingest_date=2026-11-21/
    batch_id=b_021/
      attempt_id=a02/
        part-00000.jsonl.gz
        part-00001.jsonl.gz
```

`ingest_date` hỗ trợ tìm dữ liệu đã nhận trong ngày. Nó không khẳng định mọi bản ghi có ngày nghiệp vụ 21/11.

Ngày trong ví dụ được xác định theo quy ước tiếp nhận đã thống nhất. Nếu hệ thống dùng UTC, phải ghi điều đó trong metadata thay vì chỉ suy từ dạng ngày.

### 5.2. Vùng phân tích theo ngày nghiệp vụ

Với dataset tệp phân vùng thông thường, có thể tổ chức:

```text
standardized/sales/order_items/
  order_business_date=2026-11-20/
    part-00000.parquet
  order_business_date=2026-11-21/
    part-00000.parquet
```

Cách này phù hợp khi nhu cầu đọc thường lọc theo ngày nghiệp vụ và tải cho phép. Một bảng được quản lý bằng định dạng bảng có thể dùng metadata phân vùng riêng thay cho việc người dùng tự điều khiển thư mục như ví dụ này.

### 5.3. Ví dụ dữ liệu đến muộn

| Bản ghi | Ngày nghiệp vụ | Ngày tiếp nhận |
| --- | --- | --- |
| I1 | 2026-11-20 | 2026-11-20 |
| I2 | 2026-11-20 | 2026-11-21 |
| I3 | 2026-11-21 | 2026-11-21 |

Raw ngày 21/11 có thể chứa cả I2 và I3. Khi xử lý, những ngày nghiệp vụ bị ảnh hưởng là 20/11 và 21/11.

Nếu pipeline chỉ cập nhật phân vùng nghiệp vụ 21/11 vì “hôm nay nhận dữ liệu”, I2 có thể bị bỏ khỏi kết quả 20/11. Phạm vi tiếp nhận và phạm vi cần tính lại là hai tập khác nhau.

## 6. Chọn phân vùng có mục đích

Phân vùng giúp giảm phạm vi đọc hoặc quản lý dữ liệu khi bộ máy tận dụng được nó. Tuy nhiên, mỗi chiều phân vùng có thể làm tăng số đơn vị và tệp cần quản lý.

| Tiêu chí | Câu hỏi |
| --- | --- |
| Mẫu truy vấn | Người dùng thường lọc theo trường nào? |
| Khối lượng | Mỗi phân vùng có đủ dữ liệu để tránh quá nhiều tệp nhỏ không? |
| Số giá trị | Trường có số giá trị quá lớn hoặc phân bố quá lệch không? |
| Cập nhật | Dữ liệu mới, sửa và xóa tác động những phân vùng nào? |
| Vòng đời | Cần dọn hoặc lưu trữ theo mốc nào? |
| Bộ máy | Có pruning hoặc cơ chế quản lý phân vùng nào được hỗ trợ? |

Phân vùng theo từng khách hoặc từng đơn thường cần cân nhắc kỹ vì có thể tạo rất nhiều nhóm nhỏ. Nếu truy vấn cần tra cứu chọn lọc theo khóa, có thể còn những cơ chế tổ chức khác phù hợp nền tảng; không nên tự tạo một thư mục cho mọi ID trước khi đo tải.

### 6.1. Cấp thư mục không tự là phân vùng truy vấn

`batch_id` và `attempt_id` trong raw chủ yếu hỗ trợ vận hành. Không nên mặc định mọi cấp dạng `key=value` phải trở thành một chiều phân vùng nghiệp vụ được công bố.

Cần kiểm soát cách bộ máy khám phá đường dẫn. Nếu reader tự suy schema từ cấu trúc prefix, các trường kỹ thuật có thể xuất hiện ngoài ý muốn hoặc có kiểu không đúng hợp đồng.

### 6.2. Kích thước tệp và số phân vùng

Giả sử một ngày có 96 GiB dữ liệu vật lý sau nén. Nếu thử một mục tiêu tệp 256 MiB:

```text
96 × 1.024 / 256 = 384 tệp
```

Đây chỉ là ước lượng số tệp theo mục tiêu giả định, không phải chuẩn chung. Số tệp thực tế còn phụ thuộc phân vùng, độ lệch dữ liệu, công cụ ghi và các ranh giới không được gộp.

Một prefix theo ngày có 384 tệp không tự tốt hơn mọi cách khác. Cần đo thời gian đọc, tác vụ, mở tệp, ghi và bảo trì với kích thước phù hợp nền tảng. Chia tiếp thành hàng chục nghìn ID có thể làm mỗi nhóm rất nhỏ dù tổng dung lượng ngày khá lớn.

## 7. Quy ước tên dataset, thư mục và tệp

Một tập quy ước minh họa:

| Thành phần | Quy ước |
| --- | --- |
| Dataset và tên kỹ thuật | Chữ thường, từ rõ nghĩa, dấu gạch dưới nhất quán |
| Ngày | Dạng `YYYY-MM-DD`, có tên trường nêu ý nghĩa |
| Batch | Định danh phạm vi đầu vào logic ổn định |
| Attempt | Định danh lần thử thực thi, tách khỏi batch |
| Tệp dữ liệu | Tên do writer hoặc quy tắc đã kiểm soát tạo, tránh đè không chủ ý |
| Phần mở rộng | Phản ánh định dạng và nén khi giao diện cần dựa vào đó |
| Phiên bản | Có nghĩa xác định: schema, giao diện hay bản công bố |

Tên `final`, `final_new`, `final_latest_2` không tạo được vòng đời rõ. Cần một bản công bố hoặc tham chiếu có metadata thay vì yêu cầu người dùng đoán tệp nào là mới nhất.

### 7.1. Kiểm soát giá trị đưa vào đường dẫn

Không ghép trực tiếp chuỗi tùy ý từ nguồn vào vị trí dataset hoặc thư mục. Dấu `/`, ký tự điều khiển, các đoạn giống `..`, khác biệt kiểu chữ và ký tự phải escape có thể làm sai cấu trúc hoặc cách công cụ diễn giải.

Cần bộ quy tắc cho định danh kỹ thuật và cách mã hóa giá trị phân vùng phù hợp bộ máy. Giữ ánh xạ khi chuẩn hóa tên nguồn để không mất khả năng truy vết.

Không đưa thông tin liên hệ khách, bí mật hoặc token vào object key. Đường dẫn có thể xuất hiện trong log, công cụ quan sát và danh sách metadata. Bảo vệ nội dung tệp không tự loại thông tin đã lộ trong tên.

### 7.2. Chuỗi rỗng, NULL và mã đặc biệt

Một giá trị thiếu cần quy ước rõ. Chuỗi ký tự `NULL`, phân vùng không có tên và giá trị rỗng không tự đồng nghĩa.

Nếu dùng mã thay thế, phải biết có xung đột với giá trị thật không và reader trả lại kiểu nào. Không chỉ đổi tên thư mục rồi coi dữ liệu nghiệp vụ đã được chuẩn hóa.

## 8. Batch và attempt phải có ý nghĩa khác nhau

Giả sử phạm vi nguồn b_021 cần hai lần thử:

```text
raw/commerce/order_changes/ingest_date=2026-11-21/
  batch_id=b_021/
    attempt_id=a01/    dữ liệu của lần thử chưa được chấp nhận
    attempt_id=a02/    dữ liệu đã kiểm tra và được chọn cho batch
```

Nếu reader đọc đệ quy mọi tệp dưới `batch_id=b_021`, nó có thể lấy cả a01 và a02, dù tên tệp ở hai prefix không giống nhau.

Cần một cơ chế xác định lần thử hoặc tập tệp nào thuộc batch đã được tiếp nhận hoàn tất. Đó có thể là manifest, metadata điều phối hoặc cơ chế giao dịch của một bảng được quản lý, tùy thiết kế.

### 8.1. Tên tệp duy nhất không chống trùng nghiệp vụ

Retry ghi tên tệp mới giúp tránh đè tệp cũ, nhưng có thể tạo hai bản sao cùng bản ghi. Cần định danh phạm vi nguồn và khóa xử lý trùng ở mức dữ liệu hoặc giao thức công bố.

Ngược lại, ghi đè cùng tên tệp cũng không tự an toàn nếu người đọc có thể nhìn thấy các tệp từ những lần ghi khác nhau. Phải xem cơ chế ghi và công bố toàn tập, không chỉ tên một object.

## 9. Manifest làm rõ tập tệp được chấp nhận

Manifest là một tài liệu hoặc bản ghi metadata chỉ rõ tập tệp cùng phạm vi của một lần tiếp nhận hoặc công bố theo giao thức. Nó không phải chỉ một tệp có tên đặc biệt rồi mọi reader tự hiểu.

Ví dụ khái niệm cho b_021, gồm hai dòng I2 và I3 ở hai tệp của attempt a02:

```json
{
  "dataset_id": "commerce.order_changes",
  "batch_id": "b_021",
  "accepted_attempt_id": "a02",
  "schema_version": 1,
  "ingest_date": "2026-11-21",
  "row_count": 2,
  "commit_state": "COMMITTED",
  "data_files": [
    "raw/commerce/order_changes/ingest_date=2026-11-21/batch_id=b_021/attempt_id=a02/part-00000.jsonl.gz",
    "raw/commerce/order_changes/ingest_date=2026-11-21/batch_id=b_021/attempt_id=a02/part-00001.jsonl.gz"
  ]
}
```

Tùy yêu cầu, cần thêm vị trí nguồn, checksum hoặc thông tin toàn vẹn thích hợp, kích thước, phạm vi thời gian, phiên bản writer và metadata kiểm tra.

`COMMITTED` trong ví dụ chỉ có nghĩa theo giao thức tiếp nhận đã định. Nó không tự nói dữ liệu đã đạt mọi kiểm tra nghiệp vụ hoặc đã được công bố cho người dùng cuối.

### 9.1. Giao thức đi cùng manifest

Một trình tự tham khảo:

1. Xác định batch tương ứng một phạm vi nguồn rõ.
2. Ghi dữ liệu của một attempt vào vị trí chưa được reader coi là bản hợp lệ.
3. Kiểm tra đủ tệp, cấu trúc và các điều kiện của bước tiếp nhận.
4. Chọn tập tệp được chấp nhận và công bố metadata commit theo cơ chế nền tảng hỗ trợ.
5. Reader chỉ đọc những tập được giao thức xác nhận.
6. Tiến checkpoint nguồn theo thiết kế khôi phục.
7. Dọn attempt không được chọn khi không còn người dùng hoặc lần chạy cần tới.

Cần xử lý cạnh tranh giữa hai writer hoặc retry cùng batch. Một tệp JSON ghi chữ COMMITTED không tự cung cấp khóa đồng thời hay giao dịch nhiều object. Cơ chế thực tế có thể cần thao tác điều kiện, catalog hoặc hệ thống trạng thái có bảo đảm phù hợp.

Không cập nhật checkpoint trước khi dữ liệu cần thiết đã được lưu theo thiết kế; lỗi giữa các bước phải có đường tiếp tục không mất hoặc nhân dữ liệu.

## 10. Không trộn dữ liệu nghiệp vụ với tệp điều khiển

Nếu reader lấy mọi tệp trong một prefix làm JSON hoặc Parquet, một tệp manifest, log hoặc dữ liệu lỗi đặt cùng nơi có thể gây lỗi hoặc tạo schema không mong muốn.

Có thể tổ chức metadata tách khỏi gốc được đọc như dữ liệu:

```text
metadata/manifests/commerce/order_changes/b_021.json
raw/commerce/order_changes/.../attempt_id=a02/part-00000.jsonl.gz
```

Nếu dùng quy ước tên đặc biệt để reader bỏ qua, phải kiểm tra đúng hành vi của từng công cụ. Không mặc định mọi bộ máy đều bỏ qua cùng một kiểu tên hoặc thư mục.

Quarantine cũng cần được loại khỏi đường đọc hoàn tất. Nó nên giữ lý do, tham chiếu nguồn và phạm vi lần nạp để điều tra, cùng quyền và thời hạn lưu phù hợp dữ liệu gốc.

## 11. Thư mục Parquet thông thường khác bảng được quản lý

Một dataset có nhiều tệp Parquet có thể được đọc bằng file source. Nó chưa tự có đầy đủ cơ chế quản lý phiên bản, cập nhật đồng thời, xóa và công bố nhất quán của một hệ thống bảng.

Với bảng lakehouse được quản lý bằng định dạng bảng và catalog tương thích, metadata có thể quyết định những tệp nào thuộc phiên bản bảng. Đường dẫn vật lý là chi tiết do writer cùng cơ chế bảng quản lý theo cấu hình.

```text
Vị trí bảng được quản lý
    -> metadata phiên bản và tập tệp hợp lệ
    -> tệp dữ liệu theo cấu trúc do cơ chế bảng hỗ trợ
```

Không tự đổi tên, di chuyển hoặc xóa tệp bên trong chỉ để cây thư mục trông gọn hơn. Một tệp không nằm trong kết quả hiện hành vẫn có thể cần cho phiên bản còn được giữ hoặc một hoạt động hợp lệ khác.

### 11.1. Đọc bằng giao diện bảng

Nếu sản phẩm là một bảng được quản lý, reader nên dùng giao diện hiểu metadata tương ứng. Đọc đệ quy mọi tệp ở gốc bằng Parquet thông thường có thể bỏ qua quy tắc phiên bản, xóa hoặc tập tệp đang được công bố.

Điều này cũng ảnh hưởng quy tắc vòng đời. Tác vụ dọn nên theo cơ chế được bảng hỗ trợ và chính sách đã xác nhận, không chỉ xóa mọi object có ngày sửa cũ hơn một mốc.

### 11.2. Phân vùng logic không bắt buộc lộ nguyên dạng trong đường dẫn

Một bảng có thể quản lý phân vùng hoặc cách sắp xếp thông qua metadata. Không nên buộc mọi cơ chế phải có thư mục `date=...` giống dataset tệp thông thường.

Người dùng cần biết trường và ngữ nghĩa có thể lọc; cách writer bố trí tệp có thể thay đổi trong phạm vi tương thích. Catalog giúp tách hợp đồng logic khỏi vị trí vật lý.

## 12. Đọc phân vùng bằng Spark: gốc đọc có ý nghĩa

Với Parquet phân vùng theo thư mục thông thường, Spark có khả năng khám phá thông tin phân vùng từ đường dẫn. Gốc đọc và tùy chọn `basePath` ảnh hưởng phần đường dẫn được xét là phân vùng. Xem [tài liệu Spark về Partition Discovery](https://spark.apache.org/docs/latest/sql-data-sources-parquet.html#partition-discovery).

Ví dụ minh họa, trong một phiên Spark đã được cấu hình:

```python
dataset_root = storage_root + '/standardized/sales/order_items'

orders = (
    spark.read
    .option('basePath', dataset_root)
    .parquet(dataset_root + '/order_business_date=2026-11-20/')
)
```

`storage_root` và quyền được cung cấp bởi môi trường. Ví dụ này dành cho dataset Parquet thông thường, không phải cách bỏ qua metadata của một bảng được quản lý.

Cần kiểm tra schema được đọc và kiểu của trường phân vùng. Tự suy kiểu có thể không giữ ngữ nghĩa của một mã chuỗi có số 0 ở đầu nếu bị diễn giải như số. Schema, cấu hình reader và hợp đồng phải phù hợp; không nên để tên thư mục tự quyết mọi kiểu nghiệp vụ.

Với dbt hoặc một lớp SQL phục vụ, có thể công bố quan hệ logic đã được cấu hình từ dataset hoặc bảng thích hợp. Người viết mô hình không cần lặp một chuỗi đường dẫn theo môi trường trong mọi công thức.

## 13. Thay đổi schema và phiên bản dataset

Một đường dẫn có chữ `v2` cần nói rõ phiên bản của cái gì:

- Cấu trúc payload nguồn.
- Hợp đồng dataset được công bố.
- Phiên bản logic biến đổi.
- Một lần công bố dữ liệu.

Không nên gộp các ý nghĩa này vào một số phiên bản không có tài liệu.

### 13.1. Khi nào tách vị trí?

Một thay đổi không tương thích có thể cần vị trí hoặc giao diện mới để không trộn các tệp mà reader cũ không hiểu. Một thay đổi tương thích không nhất thiết cần tạo cây thư mục hoàn toàn mới, nhưng vẫn phải cập nhật hợp đồng và kiểm tra.

Không mặc định reader sẽ tự hợp nhất mọi schema. Cùng tên trường nhưng đổi đơn vị hoặc ý nghĩa vẫn là thay đổi ngữ nghĩa dù kiểu vật lý còn đọc được.

### 13.2. Chuyển vị trí không chỉ là di chuyển tệp

Cần kiểm tra catalog, quyền, tham chiếu trong công việc, manifest, lineage, checkpoint và chính sách vòng đời. Nếu tệp đã được tham chiếu bởi một phiên bản bảng, việc chuyển còn phụ thuộc cơ chế bảng.

Nên xác định đường chuyển cho người dùng và điều kiện ngừng vị trí cũ. Một view hoặc tên logic ổn định có thể giảm số phụ thuộc vật lý nhưng không tự xử lý mọi khác biệt ngữ nghĩa.

## 14. Vòng đời, dọn dữ liệu và quyền

Mỗi vùng cần một chính sách theo mục đích:

| Vùng hoặc đối tượng | Điều cần xác định |
| --- | --- |
| Raw được chấp nhận | Thời hạn phục vụ truy vết và tái xử lý, mốc tính thời hạn |
| Attempt chưa được chọn | Khi nào có thể dọn mà không ảnh hưởng retry hoặc điều tra |
| Temporary | Chủ sở hữu, lần chạy đang dùng, điều kiện hết hiệu lực |
| Quarantine | Quyền, thời hạn và cách sửa hoặc tái nạp |
| Dữ liệu bảng có phiên bản | Chính sách giữ phiên bản cùng cơ chế dọn được hỗ trợ |
| Tệp xuất và published | Phạm vi chia sẻ, thời hạn, khả năng giải thích bản đã giao |
| Manifest và metadata | Giữ đủ lâu cho nhu cầu truy vết, không để tham chiếu trở thành mơ hồ |

Nếu dọn theo ngày nghiệp vụ, một bản ghi cũ mới nhận có thể rơi ngay ngoài cửa sổ. Nếu dọn theo ngày nhận, thời gian lịch sử nghiệp vụ được giữ không nhất thiết bằng cùng số ngày. Mốc tính phải phù hợp yêu cầu.

Không dọn tệp chỉ vì không xuất hiện trong một danh sách tự liệt kê chưa hiểu hết người dùng, phiên bản hoặc lần chạy đang dùng. Cần xác định tập hợp còn được tham chiếu và điều kiện an toàn của nền tảng.

Quyền cũng cần được kiểm tra tại nơi dữ liệu thực sự đọc được. Tên `restricted/` không bảo vệ nội dung nếu người dùng vẫn có quyền đọc object hoặc bảng qua đường khác.

## 15. Metadata và kiểm tra cấu trúc tổ chức

Một hồ sơ dataset nên ghi:

1. Tên logic và vị trí được công bố.
2. Chủ sở hữu và người có quyền ghi.
3. Schema, grain, khóa và định dạng.
4. Phân vùng cùng ngữ nghĩa thời gian.
5. Giao thức xác định tệp hoặc phiên bản hợp lệ.
6. Quy tắc batch, attempt và nạp lại.
7. Thời hạn lưu cùng mốc tính.
8. Cách thay đổi schema và chuyển vị trí.
9. Phạm vi lineage cùng cơ chế quan sát.

Những kiểm tra có ích:

- Reader đọc đúng tập tệp đã được chấp nhận.
- Không có metadata hoặc quarantine lẫn vào đầu vào nghiệp vụ.
- Giá trị ngày trong dữ liệu phù hợp trường phân vùng theo hợp đồng.
- Dữ liệu đến muộn tác động đúng ngày nghiệp vụ.
- Nạp lại cùng batch không tăng số bản ghi hợp lệ ngoài ý muốn.
- Phạm vi chưa hoàn tất không được trình bày như đã hoàn tất.
- Tệp được bảng quản lý không bị tác vụ ngoài ý muốn sửa trực tiếp.
- Quyền và vòng đời được thực thi đúng phạm vi.

DataOps đưa những quy tắc này vào cấu hình có phiên bản, kiểm tra trước triển khai và quan sát khi chạy. Số tệp, kích thước, byte đọc và lỗi công bố có thể giúp phát hiện vấn đề, nhưng cần gắn với grain cùng mục tiêu sử dụng thay vì chỉ theo một ngưỡng tên thư mục.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Có thư mục raw/curated là đã có kiến trúc đầy đủ | Cần hợp đồng, quyền, biến đổi và điều kiện công bố |
| Ngày trong đường dẫn luôn là ngày nghiệp vụ | Có thể là ngày nhận, chạy, snapshot hoặc công bố |
| Mọi cấp key=value đều là phân vùng nghiệp vụ | Có cấp chỉ phục vụ vận hành; phải cấu hình reader phù hợp |
| Nhiều thư mục nhỏ luôn đọc nhanh hơn | Có thể tăng tệp nhỏ, metadata và công việc lập kế hoạch |
| Tên tệp mới mỗi retry chống trùng dữ liệu | Có thể lưu nhiều bản của cùng dữ kiện |
| Thấy tệp là dữ liệu đã hoàn tất | Cần giao thức commit hoặc trạng thái bảng tương ứng |
| Đọc mọi Parquet dưới gốc là đọc đúng bảng | Có thể bỏ qua metadata phiên bản hoặc xóa của bảng được quản lý |
| Manifest có chữ COMMITTED tự tạo giao dịch | Cần reader và cơ chế công bố thực thi đúng giao thức |
| Đổi prefix giống đổi tên thư mục cục bộ | Phải xác minh ngữ nghĩa của nền tảng và tham chiếu liên quan |
| Prefix phân quyền bằng chính tên gọi | Cần cơ chế thực thi quyền thực tế |

## 17. Bài tập tự đánh giá

Một nhóm đang ghi vào đường dẫn minh họa:

```text
sales/latest/date=2026-11-21/
```

Bên trong có tệp JSON nguồn, Parquet đã xử lý, log, manifest và dữ liệu lỗi. Retry tạo tên mới. Reader đọc đệ quy toàn bộ prefix. Có những đơn ngày nghiệp vụ 20/11 được nhận ngày 21/11. Nhóm còn dự kiến chuyển một bảng lakehouse sang đây bằng cách sao chép mọi tệp dữ liệu, bỏ phần metadata để tiết kiệm chỗ.

Hãy thực hiện:

1. Chỉ ra những ý nghĩa chưa rõ trong đường dẫn hiện tại.
2. Đề xuất namespace và gốc đọc cho các loại dữ liệu khác nhau.
3. Phân biệt batch với attempt và cách chọn tập tệp hợp lệ.
4. Nêu những ngày nghiệp vụ có thể cần cập nhật khi xử lý ngày nhận 21/11.
5. Giải thích vì sao sao chép chỉ tệp dữ liệu chưa bảo đảm giữ nguyên nghĩa của một bảng được quản lý.
6. Viết hai kiểm tra về retry, dữ liệu đến muộn hoặc dữ liệu chưa hoàn tất.

**Gợi ý tự đối chiếu:** cần làm rõ `latest` là bản nào, `date` là ngày gì, grain và định dạng nào là hợp đồng. Raw, dữ liệu chuẩn hóa, metadata, tạm và lỗi nên có phạm vi đọc cùng quyền rõ. Retry không được tự làm mọi tệp thành dữ liệu hợp lệ; cần giao thức xác định attempt hoặc phiên bản được chấp nhận. Ngày nhận 21/11 có thể ảnh hưởng cả 20/11 và 21/11 theo những bản ghi thực tế, không chỉ ngày trùng tên đường dẫn. Metadata bảng có thể quyết định tệp, phiên bản và thay đổi hợp lệ nên không thể bỏ qua mà mặc định giữ nguyên sản phẩm. Kiểm tra phải chứng minh không đọc attempt thất bại, không tăng trùng khi retry và không trình bày tập chưa hoàn tất như dữ liệu hoàn tất.
