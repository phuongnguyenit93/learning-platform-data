# Di chuyển quyền, catalog, lineage và thông tin vận hành

## 1. Mục tiêu và phạm vi

Di chuyển một bảng không chỉ là chép các hàng sang nơi lưu trữ mới. Một pipeline có thể đọc được dữ liệu nhưng vẫn chưa sẵn sàng phục vụ nếu người dùng không có quyền truy cập, catalog không mô tả đúng bảng, lineage bị đứt hoặc lịch chạy chưa có người chịu trách nhiệm.

Trong chương **Di chuyển dữ liệu** của module **DATA_ENGINEERING**, bài này tập trung vào phần ngữ cảnh đi kèm dữ liệu khi chuyển kho dữ liệu, lakehouse hoặc nền tảng xử lý. Phần đó liên quan trực tiếp đến các luồng theo lô, luồng thời gian thực, dbt, Spark, điều phối và thực hành DataOps.

Sau bài học, bạn cần có khả năng:

- Phân loại thông tin cần chuyển cùng dữ liệu và thông tin cần xây dựng lại.
- Ánh xạ danh tính, quyền và chính sách mà không mở rộng truy cập ngoài ý muốn.
- Giữ được định danh, mô tả, quan hệ lineage và bằng chứng lịch sử.
- Chuyển lịch chạy, cảnh báo, kiểm tra chất lượng và trách nhiệm vận hành.
- Xác định các điều kiện nghiệm thu, cutover và rollback cho lớp metadata.

Các cấu hình trong bài là mô hình minh họa trung lập nhà cung cấp, không phải định dạng có thể nạp trực tiếp vào một dịch vụ. Không sử dụng ví dụ để thực hiện thay đổi trên môi trường thật.

## 2. Dữ liệu và ngữ cảnh quản trị phải đi cùng nhau

Có thể chia một nền tảng dữ liệu thành ba lớp để lập kế hoạch migration:

| Lớp | Thành phần tiêu biểu | Rủi ro nếu chỉ chuyển dữ liệu |
|---|---|---|
| Dữ liệu | Hàng, tệp, partition, phiên bản bảng, log sự kiện | Dữ liệu thiếu, sai hoặc không nhất quán |
| Metadata và quản trị | Catalog, schema, chủ sở hữu, quyền, nhãn, chính sách, lineage | Không tìm được dữ liệu, mất kiểm soát truy cập, không giải thích được nguồn gốc |
| Vận hành | Lịch chạy, dependency, watermark, kiểm tra chất lượng, cảnh báo, runbook | Pipeline chạy trùng, bỏ sót kỳ dữ liệu hoặc không ai xử lý sự cố |

Các lớp này có quan hệ phụ thuộc. Chẳng hạn, quyền truy cập được gán lên một định danh bảng; lineage cũng tham chiếu định danh đó; cảnh báo lại tham chiếu một job tạo bảng. Nếu bảng được đổi tên nhưng không cập nhật các tham chiếu, từng thành phần có thể tồn tại độc lập mà hệ thống vẫn sai.

Một cách nhìn hữu ích là:

> Đơn vị di chuyển không phải chỉ là bảng, mà là bảng cùng hợp đồng truy cập, nguồn gốc và cách vận hành của nó.

### 2.1. Phân biệt bốn cách xử lý metadata

Không phải metadata nào cũng được sao chép nguyên trạng.

| Cách xử lý | Khi nào dùng | Ví dụ |
|---|---|---|
| Chuyển nguyên nội dung có kiểm soát | Ý nghĩa không phụ thuộc nền tảng | Mô tả nghiệp vụ đã được duyệt |
| Ánh xạ và chuyển đổi | Đích có mô hình hoặc định danh khác | Role nguồn sang nhóm và role đích |
| Tái tạo từ trạng thái đích | Metadata là kết quả tính toán hoặc quan sát | Thống kê phục vụ tối ưu truy vấn, một phần lineage thu được khi chạy job |
| Lưu trữ làm bằng chứng | Lịch sử không thể nhập trực tiếp hoặc không cần cho phục vụ | Run ID cũ, lịch sử thay đổi quyền, lineage theo phiên bản cũ |

Với mỗi trường, cần chỉ rõ nguồn có thẩm quyền. Ví dụ, mô tả bảng được quản lý trong mã dbt không nên bị một bản mô tả cũ từ công cụ catalog ghi đè sau migration. Nếu nhiều hệ thống cùng chứa một trường, phải có quy tắc ưu tiên và cơ chế giải quyết xung đột.

## 3. Lập hồ sơ di chuyển metadata

Trước khi xuất hoặc áp dụng cấu hình, tạo một manifest: danh sách có phiên bản mô tả đối tượng nguồn, đối tượng đích và cách kiểm chứng chúng. Manifest phải tham chiếu đến cùng đợt di chuyển dữ liệu, không phải một bản xuất metadata không rõ thời điểm.

### 3.1. Nội dung tối thiểu của một manifest

| Nhóm | Thông tin cần lưu |
|---|---|
| Phạm vi | Mã đợt chuyển, môi trường, danh sách đối tượng, phần loại trừ |
| Định danh | ID nguồn, tên đầy đủ nguồn, ID hoặc tên đích, trạng thái ánh xạ |
| Phiên bản | Thời điểm quan sát, revision cấu hình, phiên bản mã, mốc dữ liệu liên quan |
| Trách nhiệm | Data owner, người duyệt quyền, nhóm trực vận hành |
| Chuyển đổi | Quy tắc đổi tên, đổi role, thay chính sách, phần không thể biểu diễn tương đương |
| Nghiệm thu | Kiểm tra phải chạy, kết quả mong đợi, bằng chứng, người duyệt |
| Khôi phục | Bản trạng thái trước thay đổi và cách quay lại điểm phục vụ cũ |

Trong thực tế, nên dùng định danh bất biến do hệ thống cung cấp hoặc định danh logic nội bộ khi có thể. Tên bảng là thông tin hiển thị hữu ích nhưng có thể đổi, trùng giữa các môi trường hoặc được tái sử dụng cho đối tượng mới.

Ví dụ manifest rút gọn:

```yaml
# Mô hình minh họa, không phải cấu hình của một sản phẩm cụ thể.
migration_id: finance-metadata-r1
environment: production
source_revision: metadata-rev-41
data_reference: orders-committed-snapshot-318
objects:
  - logical_id: dataset-finance-orders
    source_name: legacy_warehouse.finance.orders
    target_name: lakehouse.finance.orders
    owner_group: finance-data-owners
    description_source: versioned-model-definition
    policy_mapping: finance-access-v3
    lineage_mapping: finance-lineage-v2
    operations_mapping: finance-operations-v4
    unsupported_semantics: []
```

`data_reference` trong ví dụ là định danh quy ước cho một trạng thái dữ liệu đã commit. Trên một hệ thống cụ thể, nó có thể tương ứng với snapshot, version, transaction hoặc mốc nhất quán khác. Không mặc định mọi kho và mọi bảng đều có cùng loại snapshot ID.

### 3.2. Không để metadata trôi khỏi dữ liệu

Giả sử metadata được xuất vào thứ Hai, còn dữ liệu được chốt vào thứ Tư. Trong khoảng đó, một cột nhạy cảm được thêm vào và một nhóm người dùng bị thu hồi quyền. Nếu chỉ nhập bản xuất thứ Hai, đích có thể vừa thiếu chính sách cho cột mới vừa phục hồi quyền đã bị thu hồi.

Cần một trong các cơ chế có kiểm soát:

1. Chốt thay đổi cấu hình trong một cửa sổ ngắn, xuất metadata và gắn với mốc dữ liệu tương ứng.
2. Hoặc lấy baseline trước, ghi nhận các thay đổi tiếp theo, áp dụng phần chênh lệch trước khi cutover.
3. Dù chọn cách nào, xác minh lại schema, chính sách và quyền có hiệu lực ngay trước lúc mở truy cập.

Không cần đóng băng toàn bộ doanh nghiệp, nhưng phải biết thay đổi nào được phép tiếp tục và cách đưa chúng vào bản chuyển cuối cùng. Mỗi ngoại lệ phải có chủ sở hữu, thời hạn và tác động rõ ràng.

## 4. Di chuyển danh tính và quyền truy cập

### 4.1. Ánh xạ danh tính trước, cấp quyền sau

Danh tính nguồn có thể là tài khoản người dùng, nhóm, role, service account hoặc danh tính liên kết từ hệ thống đăng nhập tập trung. Không dùng tên hiển thị giống nhau để kết luận hai danh tính là một.

Một bảng ánh xạ cần ghi:

- Định danh nguồn và định danh đích đã được xác minh.
- Loại danh tính và môi trường sử dụng.
- Nhóm nghiệp vụ chịu trách nhiệm.
- Cách xác nhận thành viên hoặc quan hệ kế thừa.
- Cách xử lý danh tính không còn hoạt động hoặc không tìm được đối ứng.

Danh tính không ánh xạ được phải được giữ ở trạng thái chưa cấp quyền và đưa vào danh sách xử lý. Không thay thế bằng tài khoản quản trị chung để làm cho job chạy được.

### 4.2. Bảo toàn ý nghĩa của quyền, không chỉ danh sách GRANT

Hai hệ thống có thể cùng hỗ trợ quyền đọc nhưng khác nhau về điều kiện để quyền đó có hiệu lực:

- Có cần quyền đi qua catalog và schema cha hay không?
- Quyền được kế thừa từ nhóm hoặc từ đối tượng cha như thế nào?
- Chủ sở hữu có được tự cấp lại quyền không?
- View chạy theo danh tính người gọi hay danh tính chủ sở hữu?
- Chính sách từ chối, lọc hàng, che cột và quyền quản trị tương tác ra sao?
- Người có quyền trên bảng có đồng thời đọc được tệp lưu trữ bên dưới không?

Không giả định quy tắc “deny luôn thắng” hoặc “quyền giống tên thì giống nghĩa” trên mọi nền tảng. Khi đích không diễn đạt được chính sách nguồn, đánh dấu đó là khoảng trống ngữ nghĩa. Cách xử lý có thể là đổi kiến trúc truy cập, dùng đối tượng phục vụ riêng hoặc chưa chuyển đối tượng đó. Không âm thầm bỏ chính sách.

### 4.3. Kiểm tra toàn bộ đường truy cập

Trong lakehouse, người dùng có thể đi qua SQL endpoint, công cụ catalog, notebook, Spark, API hoặc tầng lưu trữ. Một chính sách che cột ở SQL không đủ nếu cùng người đó có thể đọc tệp gốc chứa giá trị đầy đủ.

Phân tích quyền theo các lớp:

| Lớp | Câu hỏi kiểm tra |
|---|---|
| Đăng nhập và danh tính | Người hoặc job đang dùng đúng danh tính nào? |
| Catalog và đối tượng | Có thể liệt kê, tìm thấy, đọc hoặc sửa đối tượng nào? |
| Chính sách dữ liệu | Các hàng và cột nào thực sự xuất hiện trong kết quả? |
| Compute | Có được chạy tác vụ, gắn tài nguyên hay đổi ngữ cảnh thực thi không? |
| Lưu trữ | Có đường đọc hoặc ghi trực tiếp bỏ qua lớp quản trị không? |
| Quản trị và ủy quyền | Có thể đổi owner, chính sách hoặc cấp quyền lại cho người khác không? |

Quyền có hiệu lực là kết quả của toàn bộ đường truy cập và mô hình thực thi, không chỉ một dòng trong bảng cấp quyền.

### 4.4. Tách quyền triển khai khỏi quyền chạy thường ngày

Tài khoản dùng để tạo schema có thể cần quyền rộng hơn tài khoản chạy dbt hoặc Spark. Không để job sản xuất giữ quyền quản trị chỉ vì tài khoản đó từng được dùng trong giai đoạn migration.

Một trình tự hợp lý:

1. Dùng danh tính triển khai đã được phê duyệt để tạo cấu trúc và chính sách.
2. Gán owner cho nhóm chịu trách nhiệm, không để owner là tài khoản cá nhân tạm thời.
3. Gán quyền chạy tối thiểu cho danh tính pipeline.
4. Kiểm tra job bằng chính danh tính chạy thực tế.
5. Thu hồi quyền triển khai tạm thời theo kế hoạch và kiểm tra lại.

Các bí mật như mật khẩu, token hoặc khóa riêng không nằm trong manifest hay gói catalog. Chuyển tham chiếu và cấu hình truy cập tới kho bí mật; tạo hoặc luân chuyển thông tin xác thực theo quy trình bảo mật của môi trường đích. Cả bản xuất metadata cũng cần được bảo vệ vì có thể chứa tên tài khoản, cấu trúc hệ thống và vị trí dữ liệu nhạy cảm.

## 5. Di chuyển catalog và hợp đồng dữ liệu

### 5.1. Catalog chứa nhiều hơn schema

Tối thiểu cần kiểm kê các nhóm sau:

- Tên đầy đủ, ID đối tượng, môi trường, loại đối tượng.
- Schema cột, kiểu dữ liệu, khả năng nhận null, đơn vị, timezone và ý nghĩa nghiệp vụ.
- Khóa nghiệp vụ, mức chi tiết của một hàng, quan hệ tham chiếu và hợp đồng tương thích.
- Owner, steward, thông tin liên hệ và đối tượng sử dụng.
- Nhãn phân loại, thuật ngữ nghiệp vụ, chính sách liên quan và trạng thái chứng nhận.
- Vị trí lưu trữ, cấu trúc partition, định dạng và thuộc tính bảng có ý nghĩa.
- View, hàm, dependency, đường dẫn đến mã và tài liệu liên quan.
- Quy tắc lưu giữ, thời hạn xóa và quy trình thực thi tương ứng.

Không phải thuộc tính nào cũng có trường đích tương đương. Một nhãn phân loại chỉ mang tính mô tả ở nguồn có thể kích hoạt chính sách tự động ở đích. Vì vậy, việc sao chép nhãn cũng cần đánh giá ảnh hưởng trước khi áp dụng.

### 5.2. Mô tả nghiệp vụ khác với ràng buộc được thực thi

Một catalog ghi “order_id là duy nhất” không có nghĩa cơ sở dữ liệu đang cưỡng chế tính duy nhất. Khi chuyển:

- Ghi rõ ràng buộc nào được engine thực thi.
- Ghi rõ quy tắc nào được kiểm tra bởi dbt, Spark hoặc tác vụ chất lượng riêng.
- Giữ lại mức độ nghiêm trọng, ngưỡng và hành động khi vi phạm.
- Không biến một ghi chú thành cam kết kỹ thuật chưa được kiểm chứng.

Ví dụ, nếu khóa duy nhất chỉ được kiểm tra mỗi ngày, tài liệu đích phải phản ánh đúng cơ chế đó. Việc thêm constraint ở đích, nếu được hỗ trợ, là một thay đổi thiết kế cần đánh giá riêng.

### 5.3. Xác minh khả năng khám phá và sử dụng

Sau khi di chuyển catalog, thử từ góc nhìn của người tiêu dùng dữ liệu:

1. Tìm được tập dữ liệu bằng thuật ngữ nghiệp vụ.
2. Nhận ra đúng môi trường, đúng phiên bản được chứng nhận.
3. Đọc được mô tả, owner và mức độ cập nhật.
4. Mở được bảng hoặc view mà tài liệu trỏ tới, nếu được cấp quyền.
5. Nhận được thông báo hoặc đường liên hệ phù hợp nếu chưa có quyền.

Không dùng số lượng entry đã nhập làm bằng chứng duy nhất. Một catalog đủ entry nhưng trỏ về các đường dẫn cũ vẫn chưa đạt yêu cầu.

## 6. Di chuyển lineage và bảo toàn lịch sử

Lineage mô tả dữ liệu đi từ đâu, qua phép biến đổi nào và đến đâu. Cần phân biệt:

| Loại | Nội dung | Cách xử lý thường gặp |
|---|---|---|
| Lineage thiết kế | Dependency khai báo trong mã, cấu hình hoặc mô hình | Biên dịch lại và ánh xạ định danh |
| Lineage quan sát | Quan hệ thu được từ các lần chạy hoặc truy vấn | Thu thập lại ở đích và đối chiếu |
| Lineage lịch sử | Nguồn gốc gắn với lần chạy hoặc phiên bản dữ liệu trước đây | Nhập nếu hỗ trợ, nếu không thì lưu trữ có truy xuất |
| Lineage mức cột | Cột đầu ra phụ thuộc vào cột đầu vào và phép biến đổi nào | Kiểm tra riêng, không suy ra từ lineage mức bảng |

### 6.1. Cạnh lineage cần nhiều hơn hai tên bảng

Một cạnh có ích nên có ngữ cảnh như:

- ID logic và ID vật lý của đầu vào, đầu ra.
- Job hoặc mô hình tạo ra quan hệ.
- Phiên bản mã, run ID và thời gian hiệu lực khi có.
- Mốc dữ liệu hoặc phiên bản bảng liên quan khi có.
- Nguồn thu thập và mức độ tin cậy: khai báo, quan sát hay bổ sung thủ công.

Chỉ thay tên catalog trong một chuỗi ký tự có thể tạo ra lineage sai nếu hai bảng cùng tên nhưng khác môi trường. Ánh xạ cần dựa trên manifest đã duyệt.

### 6.2. dbt và Spark đóng vai trò khác nhau

Với dbt, artifact mô tả đồ thị mô hình và kết quả chạy có thể hỗ trợ tái dựng dependency và kiểm tra sau migration. Cần giữ chúng cùng revision mã và ngữ cảnh môi trường. Dependency khai báo không tự chứng minh rằng mọi dữ liệu ngoài đồ thị, SQL động hay xử lý bên ngoài đều đã được bao phủ.

Với Spark, mã, kế hoạch xử lý, sự kiện thực thi và tích hợp catalog có thể cung cấp bằng chứng về các đầu vào và đầu ra. Mức độ thu thập thực tế phụ thuộc cách tích hợp. Một job có UDF hoặc đường dẫn được tạo động có thể cần bổ sung tài liệu và kiểm chứng thủ công.

Không hứa có lineage mức cột đầy đủ chỉ vì job đã chạy thành công. Ghi rõ phần đã quan sát được và phần chưa xác minh.

### 6.3. Không viết lại quá khứ thành hiện tại

Giả sử báo cáo tháng trước được tạo từ bảng nguồn cũ. Sau migration, không nên sửa toàn bộ lineage lịch sử để khẳng định báo cáo đó đã đọc bảng mới.

Cách đúng là giữ quan hệ lịch sử gắn với nguồn cũ, đồng thời ghi quan hệ chuyển đổi sang đối tượng mới và thời điểm nó bắt đầu phục vụ. Nếu không nhập được lịch sử vào công cụ mới, giữ kho lưu trữ chỉ đọc có chỉ mục tra cứu và kiểm tra khả năng mở bằng chứng khi cần điều tra.

Một phép kiểm tra lineage thực tế là chọn vài đầu ra quan trọng, lần ngược về nguồn rồi lần xuôi về người tiêu thụ. Kết quả phải giải thích được tác động khi một nguồn thay đổi hoặc một kỳ dữ liệu bị lỗi, không chỉ hiển thị một đồ thị đẹp.

## 7. Di chuyển thông tin vận hành

### 7.1. Hợp đồng vận hành của pipeline

Với mỗi pipeline, cần mang theo hoặc thiết kế lại:

| Nhóm | Nội dung cần đối chiếu |
|---|---|
| Điều phối | Lịch chạy, timezone, dependency, lịch nghỉ, điều kiện kích hoạt |
| Cửa sổ dữ liệu | Watermark, partition xử lý, thời gian sự kiện và thời gian xử lý |
| Chạy lại | Retry, backoff, timeout, tính idempotent, quy tắc backfill |
| Tài nguyên | Cấu hình compute, giới hạn đồng thời, hàng đợi, giới hạn chi phí |
| Chất lượng | Quy tắc, ngưỡng, quarantine, mức chặn xuất bản |
| Theo dõi | Log, metric, dashboard, cảnh báo, tuyến nhận và cách xác nhận |
| Trách nhiệm | Owner, nhóm trực, thời gian hỗ trợ, runbook và quyền xử lý sự cố |

Tên lịch hoặc biểu thức lịch giống nhau chưa đủ. Phải kiểm tra timezone và cách hệ thống xử lý thời điểm không tồn tại hoặc lặp lại do đổi giờ mùa hè nếu múi giờ đó áp dụng. Với luồng phụ thuộc dữ liệu, điều kiện “nguồn đã sẵn sàng” còn quan trọng hơn giờ trên đồng hồ.

### 7.2. State xử lý không phải metadata mô tả thông thường

Watermark, offset và checkpoint quyết định tác vụ sẽ đọc tiếp từ đâu. Sai ở đây có thể gây mất hoặc lặp dữ liệu dù catalog hoàn hảo.

- Với batch, ghi rõ kỳ cuối đã commit thành công và quy tắc bắt đầu kỳ tiếp theo.
- Với streaming, gắn vị trí đọc với phạm vi partition, trạng thái xử lý và trạng thái commit đầu ra.
- Với Spark có state, không mặc định checkpoint có thể chép giữa runtime, truy vấn hoặc nền tảng khác rồi tiếp tục an toàn.
- Nếu phải phát lại, cần còn đủ dữ liệu nguồn trong thời hạn lưu giữ và có cơ chế chống trùng hoặc ghi idempotent đã được kiểm chứng.

Chỉ biết offset đã đọc chưa đủ để biết bản ghi đã được ghi thành công vào đích. Cần một điểm tiếp tục nhất quán giữa nguồn đọc, state biến đổi và sink. Khi không chứng minh được tính tương thích của state, nên thiết kế khởi tạo lại có kiểm soát, kiểm thử trên dữ liệu đại diện và đo ảnh hưởng trước cutover.

Không thể đạt bảo đảm xử lý đúng một lần chỉ bằng cách sao chép offset hoặc bật retry.

### 7.3. Chạy song song mà không tạo hai nguồn ghi chính thức

Trong giai đoạn kiểm thử, nguồn và đích có thể cùng tính toán. Tuy nhiên, chỉ nên có một tuyến xuất bản chính thức cho cùng hợp đồng dữ liệu, trừ khi đã có thiết kế ghi kép và hòa giải riêng.

Một mô hình shadow an toàn hơn là cho pipeline đích ghi vào vùng cách ly, không gửi cảnh báo nghiệp vụ hoặc kích hoạt tác vụ hạ nguồn thật. Sau khi so sánh đạt yêu cầu, mới chuyển điểm phục vụ và bật các tác động bên ngoài theo kế hoạch.

Phải kiểm tra cả job theo lịch, trigger sự kiện và thao tác chạy lại thủ công. Tắt lịch không chắc đã ngăn được một lượt đang chạy hoặc một trigger khác.

## 8. Quy trình chuyển đổi có kiểm soát

### Bước 1: Kiểm kê và chốt phạm vi

Liệt kê đối tượng, danh tính, chính sách, nguồn metadata, job, người tiêu thụ và owner. Đánh dấu những thành phần quan trọng không thể bỏ trống. Ghi rõ phần không chuyển và lý do.

### Bước 2: Tạo baseline và ma trận ánh xạ

Xuất trạng thái đã được phép, ghi revision và mốc dữ liệu liên quan. Tạo ánh xạ ID, nhóm, role, vị trí lưu trữ, job và đường dẫn tài liệu. Kiểm tra xung đột tên trước khi áp dụng.

### Bước 3: Chuẩn bị đích trong trạng thái hạn chế truy cập

Thiết lập danh tính, cấu trúc catalog, owner và chính sách bằng danh tính triển khai. Nếu nền tảng cần tạo đối tượng trước mới gắn chính sách, giữ đối tượng chưa được mở cho người tiêu dùng cho tới khi hoàn tất kiểm chứng.

### Bước 4: Áp dụng metadata theo phụ thuộc

Thứ tự phổ biến là danh tính và nhóm, cấu trúc catalog, đối tượng dữ liệu, owner và chính sách, view phụ thuộc, lineage, sau đó cấu hình vận hành. Thứ tự cụ thể phải theo mô hình của nền tảng; mục tiêu là không tạo khoảng thời gian dữ liệu nhạy cảm bị mở mặc định.

Nên tạo bản diff và áp dụng có khả năng chạy lại: chạy thêm lần nữa không cấp quyền trùng, không xóa nhầm cấu hình và không ghi đè thay đổi mới ngoài phạm vi. Cần phân biệt quyền do gói migration quản lý với quyền do quy trình khác quản lý.

### Bước 5: Kiểm tra trong vùng cách ly

Kiểm tra dữ liệu, quyền cho phép và từ chối, catalog, lineage, lịch, chất lượng và cảnh báo. Chạy bằng danh tính sử dụng thực tế, không chỉ bằng tài khoản quản trị. Giữ lại bằng chứng gắn với revision đích đã kiểm tra.

### Bước 6: Đồng bộ phần thay đổi cuối và cutover

Chốt hoặc thu phần thay đổi phát sinh từ baseline, xác minh lại các mục bắt buộc, ngăn tuyến cũ tiếp tục xuất bản ngoài kế hoạch rồi chuyển điểm phục vụ. Bật lịch và tuyến cảnh báo đúng thứ tự phụ thuộc. Ghi thời điểm, phiên bản và người quyết định.

### Bước 7: Theo dõi và đóng đợt chuyển

Theo dõi trong khoảng đã thống nhất, có bao phủ các chu kỳ vận hành quan trọng. Kiểm tra truy cập bất thường, độ trễ, lỗi chất lượng và job còn trỏ về nguồn cũ. Chỉ đóng nguồn sau khi hết cửa sổ rollback, hoàn thành lưu giữ bằng chứng và thu hồi quyền tạm thời.

## 9. Tình huống thực hành: chuyển bảng đơn hàng tài chính

### 9.1. Đề bài

Một nhóm chuyển `legacy_warehouse.finance.orders` sang `lakehouse.finance.orders`. Đây là tình huống học tập độc lập với các số liệu giả định sau:

- Bảng có 12 cột, trong đó `customer_email` là thông tin cá nhân.
- Schema và mức chi tiết của bảng không đổi trong đợt chuyển.
- Nhóm `finance-analysts` có 8 thành viên đã được xác minh; chỉ được đọc qua `orders_reporting`, nơi không có cột email.
- Nhóm `customer-support` có 5 thành viên đã được xác minh; đọc qua `orders_support`, có email nhưng chỉ thấy hàng có `region = 'VN'`.
- Danh tính `orders-transform` đọc vùng nguồn đã duyệt và ghi bảng đích; không được cấp quyền cho người khác.
- Người dùng ngoài hai nhóm không được đọc bảng hoặc các view trên. Người dùng tiêu thụ không được đọc trực tiếp tệp lưu trữ.
- Nhóm `finance-data-owners` chịu trách nhiệm quản trị bảng và duyệt chính sách.
- Có một pipeline batch chạy hằng ngày lúc 02:00 theo `Asia/Ho_Chi_Minh`. Chỉ xử lý ngày trước đó sau khi tín hiệu nguồn sẵn sàng xuất hiện.
- dbt tạo mô hình phục vụ; Spark chuẩn hóa nguồn đầu vào. Dashboard tài chính đọc `orders_reporting`.
- Chất lượng bắt buộc: `order_id` không null và duy nhất; tổng doanh thu theo ngày khớp với tập đối chiếu đã chốt trước khi xuất bản.
- Mốc dữ liệu chuyển là snapshot quy ước `318`; revision metadata được duyệt là `41`. Mọi thay đổi sau đó phải có trong delta cuối.

Yêu cầu:

1. Đề xuất hồ sơ mapping quyền, catalog, lineage và vận hành.
2. Nêu ít nhất sáu kiểm tra phân biệt được “cấp quyền đúng” với “job chỉ tình cờ chạy được”.
3. Nêu điều kiện chặn cutover và cách xử lý nếu một view hỗ trợ không lọc đúng vùng.
4. Xác định thông tin phải giữ để điều tra một báo cáo được tạo trước migration.

Không giả định 8 và 5 thành viên là hai tập không giao nhau. Số người duy nhất chỉ tính được khi có danh sách thành viên và quy tắc hợp nhất. Nếu có người thuộc cả hai nhóm, phải xác định quyền hợp nhất mong muốn và kiểm thử riêng.

### 9.2. Gợi ý tự đối chiếu

#### Hồ sơ ánh xạ

| Thành phần | Trạng thái đích cần có |
|---|---|
| Danh tính | Mapping nhóm và danh tính máy đã xác minh, không dùng tài khoản quản trị thay thế |
| Bảng gốc | Chỉ nhóm quản trị và pipeline có quyền theo vai trò cần thiết; không mở đọc cho nhóm tiêu thụ |
| View phân tích | Không lộ email, vẫn đọc được khi chạy dưới cơ chế thực thi đã thiết kế |
| View hỗ trợ | Chính sách hoặc định nghĩa phục vụ bảo đảm chỉ trả hàng vùng VN |
| Catalog | Đủ 12 cột ở bảng gốc; mô tả, owner, nhãn email và view phục vụ đúng vai trò |
| Lineage | Nguồn → Spark chuẩn hóa → mô hình dbt → bảng/view phục vụ → dashboard |
| Vận hành | Lịch 02:00, đúng múi giờ, có điều kiện nguồn sẵn sàng và chặn xuất bản khi chất lượng lỗi |

Nếu nền tảng buộc người gọi view phải có quyền đọc bảng gốc, thiết kế này cần được điều chỉnh trước khi nghiệm thu. Không cấp quyền bảng gốc cho người tiêu thụ chỉ để làm mất lỗi truy vấn view, vì điều đó phá hợp đồng truy cập.

#### Ma trận kiểm tra tối thiểu

| Ca kiểm tra | Danh tính | Kết quả mong đợi |
|---|---|---|
| Đọc view phân tích | Thành viên chỉ thuộc `finance-analysts` | Thành công, không có cột email |
| Đọc bảng gốc | Cùng thành viên phân tích | Bị từ chối |
| Đọc view hỗ trợ | Thành viên chỉ thuộc `customer-support` | Thành công, mọi hàng trả về đều thuộc VN |
| Đọc email qua đường khác | Thành viên phân tích | Không truy cập được bảng, view hỗ trợ hoặc tệp gốc để lấy email |
| Truy cập dữ liệu phục vụ | Người ngoài các nhóm | Bị từ chối |
| Chạy pipeline | `orders-transform` | Đọc và ghi đúng phạm vi đã duyệt |
| Cấp quyền lại | `orders-transform` | Bị từ chối |
| Đọc trực tiếp tệp gốc | Thành viên nhóm tiêu thụ | Bị từ chối |
| Thiếu tín hiệu nguồn sẵn sàng | Danh tính điều phối | Không xuất bản kỳ dữ liệu mới |
| Có bản ghi trùng `order_id` | Danh tính kiểm tra chất lượng | Phát hiện lỗi và chặn xuất bản |

Ca thử lọc vùng phải có cả hàng VN và hàng ngoài VN trong tập dữ liệu kiểm thử. Nếu chỉ có hàng VN, việc nhận được toàn hàng VN không chứng minh bộ lọc hoạt động. Tương tự, dùng một email giả có thể nhận biết để kiểm tra rò rỉ cột, không dùng thông tin cá nhân thật cho dữ liệu thử nghiệm.

Đối với người thuộc nhiều nhóm, quyền hợp nhất phải theo quyết định chính sách đã duyệt. Không kết luận sai rằng người đó bị lộ email chỉ vì quyền phân tích không có email, trong khi họ đồng thời được duyệt quyền hỗ trợ có email trong phạm vi VN. Phải so sánh với toàn bộ quyền có hiệu lực của chính người đó.

#### Điều kiện chặn cutover

View hỗ trợ trả hàng ngoài VN là lỗi bắt buộc chặn mở quyền. Giữ đích cách ly, sửa cơ chế lọc hoặc kiến trúc phục vụ, chạy lại cả ca cho phép lẫn ca từ chối rồi mới xin nghiệm thu lại. Không ghi ngoại lệ “sẽ sửa sau” cho rò rỉ dữ liệu.

Các lỗi khác như thiếu owner, chưa gắn mốc dữ liệu, còn hai lịch xuất bản cùng hoạt động hoặc chưa chứng minh được danh tính chạy thật cũng cần được xử lý trước khi đáp ứng cổng nghiệm thu tương ứng.

#### Bằng chứng lịch sử cần giữ

Giữ revision mã tạo báo cáo cũ, run ID, đầu vào hoặc mốc dữ liệu, đồ thị lineage nguồn cũ, cấu hình và lịch sử quyền liên quan trong phạm vi lưu giữ được phê duyệt. Thêm mapping từ đối tượng cũ sang mới nhưng không thay toàn bộ tham chiếu lịch sử thành bảng đích.

## 10. Đo độ đầy đủ và nghiệm thu

Tỷ lệ bao phủ giúp theo dõi tiến độ nhưng không thay thế kiểm tra đúng nghĩa. Ví dụ:

```text
coverage_mapping = số đối tượng bắt buộc đã có mapping được duyệt
                   / tổng số đối tượng bắt buộc trong phạm vi

coverage_access_tests = số ca truy cập bắt buộc đã PASS
                        / tổng số ca truy cập bắt buộc
```

Mẫu số phải được chốt theo phiên bản phạm vi. Nếu bỏ một chính sách khó khỏi danh sách để tăng tỷ lệ, chỉ số không còn phản ánh mức sẵn sàng.

Đặc biệt, 99% mapping không cho phép bỏ qua một chính sách bảo vệ dữ liệu nhạy cảm. Cổng nghiệm thu nên tách rõ:

- **Bắt buộc đạt:** tất cả chính sách bảo mật quan trọng, danh tính chạy, mốc tiếp tục dữ liệu, owner và ca vận hành chặn xuất bản.
- **Được chấp nhận có điều kiện:** phần không ảnh hưởng đến bảo mật hoặc tính đúng đắn, có người nhận trách nhiệm và thời hạn xử lý.
- **Không áp dụng:** phải có lý do và người duyệt, không coi như tự động PASS.

Mỗi bằng chứng nên ghi ca thử, danh tính thực thi, đối tượng, revision, kết quả mong đợi, kết quả thực tế và vị trí log được bảo vệ. Chỉ thu thập lượng kết quả cần thiết; tránh lưu tràn dữ liệu nhạy cảm vào log kiểm thử.

Một gói nghiệm thu ngắn có thể gồm manifest cuối, diff quyền và catalog, ma trận kiểm thử, các đường lineage đã kiểm tra, kết quả chạy shadow, biên bản cutover và phương án rollback còn hiệu lực.

## 11. Rollback và các lỗi thường gặp

Rollback không có nghĩa chỉ đổi đường kết nối về nguồn. Sau cutover, đích có thể đã có dữ liệu mới, quyền mới và người dùng đã thực hiện công việc dựa trên trạng thái mới.

Kế hoạch rollback cần trả lời:

1. Điều kiện nào kích hoạt rollback và ai có quyền quyết định?
2. Làm sao dừng tuyến đích xuất bản hoặc ghi thêm mà không tạo kỳ dở dang?
3. Dữ liệu phát sinh sau cutover được giữ, phát lại hoặc hòa giải thế nào?
4. Điểm phục vụ, lịch chạy, tuyến cảnh báo và danh tính nào được khôi phục?
5. Quyền đích nào cần thu hồi để ngăn tiếp tục truy cập ngoài ý muốn?
6. Làm sao giữ lại log và bằng chứng để điều tra mà không xóa dấu vết?

Nếu có khả năng quyền đích đã mở sai, cần cô lập đường truy cập theo quy trình sự cố và đánh giá ảnh hưởng. Quay lại nguồn không tự hủy quyền đã cấp ở đích, cũng không tự khắc phục việc dữ liệu đã bị đọc.

| Lỗi thường gặp | Vì sao sai | Cách phòng tránh |
|---|---|---|
| Chép toàn bộ GRANT theo tên | Không bảo toàn danh tính và ngữ nghĩa | Mapping ID, kiểm tra quyền có hiệu lực |
| Chỉ chạy thử bằng admin | Che giấu thiếu quyền hoặc quyền quá rộng | Kiểm thử bằng danh tính tiêu thụ và máy thật |
| Chép nhãn mà không kiểm tra tác động | Nhãn ở đích có thể kích hoạt chính sách | Đánh giá ngữ nghĩa và diff trước khi áp dụng |
| Sửa mọi lineage sang tên mới | Làm sai nguồn gốc lịch sử | Giữ lịch sử và thêm quan hệ chuyển đổi |
| Mang checkpoint sang rồi bật job ngay | State có thể không tương thích | Chứng minh tương thích hoặc khởi tạo lại có kiểm soát |
| Giữ nguyên hai lịch chính thức | Gây xuất bản trùng hoặc ghi cạnh tranh | Một chủ thể xuất bản và điểm chuyển rõ ràng |
| Nhập catalog rồi bỏ qua kiểm thử tìm kiếm | Entry có thể trỏ sai hoặc thiếu quyền | Kiểm tra hành trình người dùng cuối |
| Đóng nguồn ngay khi chạy đầu tiên thành công | Mất đường rollback và bằng chứng | Theo dõi đủ chu kỳ đã cam kết, đóng nguồn có điều kiện |

## 12. Checklist cuối bài

- [ ] Mỗi đối tượng bắt buộc có định danh nguồn, đích, owner và mốc phiên bản.
- [ ] Nguồn có thẩm quyền cho từng nhóm metadata đã được xác định.
- [ ] Danh tính và thành viên nhóm đã được xác minh, không ghép chỉ theo tên.
- [ ] Đã kiểm tra quyền cho phép, quyền từ chối và đường truy cập bỏ qua catalog.
- [ ] Nhãn, lọc hàng, che cột và quyền ủy quyền giữ đúng ý nghĩa đã duyệt.
- [ ] Catalog mô tả đúng hợp đồng dữ liệu và trỏ đến đối tượng sử dụng được.
- [ ] Lineage hiện tại có thể truy ngược, truy xuôi; lịch sử vẫn tra cứu được.
- [ ] dbt, Spark, công cụ điều phối và kiểm tra chất lượng dùng đúng môi trường đích.
- [ ] Lịch, timezone, dependency, state tiếp tục và tuyến cảnh báo đã kiểm thử.
- [ ] Có một tuyến xuất bản chính thức và kế hoạch cho lượt đang chạy lúc chuyển.
- [ ] Delta metadata cuối đã được áp dụng và bằng chứng gắn với đúng revision.
- [ ] Rollback bao phủ dữ liệu mới, quyền đích, vận hành và lưu giữ bằng chứng.

**Kết luận:** Một đợt di chuyển chỉ sẵn sàng khi dữ liệu vẫn được tìm thấy, được truy cập đúng người, giải thích được nguồn gốc và được vận hành có trách nhiệm. Bảo toàn ý nghĩa của quyền, định danh và trạng thái xử lý quan trọng hơn việc sao chép đủ số lượng đối tượng cấu hình.
