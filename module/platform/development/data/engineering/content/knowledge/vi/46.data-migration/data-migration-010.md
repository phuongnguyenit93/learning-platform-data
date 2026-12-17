# Ngừng nền tảng cũ cùng chính sách lưu giữ và thu hồi quyền

## 1. Vì sao di chuyển xong chưa có nghĩa là kết thúc

Một kho dữ liệu mới đã chạy ổn định không tự làm cho nền tảng cũ biến mất. Các bản sao lưu vẫn có thể chứa dữ liệu cá nhân, một lịch Spark vẫn có thể ghi vào bảng cũ, và tài khoản dịch vụ của công cụ BI vẫn có thể tải dữ liệu từ điểm cuối cũ. Nếu chỉ tắt máy chủ, tổ chức vừa để lại rủi ro truy cập vừa đánh mất khả năng phục hồi có kiểm soát.

Trong kỹ thuật dữ liệu, **ngừng nền tảng cũ** là quá trình kết thúc có bằng chứng đối với toàn bộ hệ thống dữ liệu nguồn sau di chuyển: dừng luồng đọc và ghi không còn cần thiết, lưu giữ phần phải giữ, thu hồi quyền, xử lý các bản sao, giải phóng tài nguyên và bàn giao trách nhiệm còn lại.

Ba kết quả phải đồng thời đạt được:

- **Nghiệp vụ tiếp tục hoạt động:** các báo cáo, mô hình dbt, tác vụ Spark và luồng thời gian thực đã sử dụng nền tảng đích đúng kỳ vọng.
- **Dữ liệu có vòng đời rõ ràng:** mỗi tập dữ liệu được chuyển, lưu trữ hoặc xóa theo chính sách đã được phê duyệt.
- **Quyền cũ không còn hiệu lực:** người dùng và tiến trình không thể tiếp tục sử dụng một đường truy cập bị bỏ quên.

Bài này thuộc chương Di chuyển dữ liệu của DATA_ENGINEERING. Trọng tâm là đóng vòng đời một hệ thống kho dữ liệu hoặc lakehouse, không phải hướng dẫn xóa tài nguyên trên một nhà cung cấp cụ thể.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chuyển hướng sử dụng, đóng băng, ngừng vận hành và tiêu hủy dữ liệu.
2. Xây dựng các cổng nghiệm thu trước khi bỏ nền tảng cũ.
3. Lập ma trận lưu giữ, xử lý ngoại lệ và bảo toàn khả năng đọc dữ liệu mã hóa.
4. Thu hồi quyền theo phụ thuộc mà không làm hỏng nền tảng mới.
5. Thu thập bằng chứng đủ để bàn giao một hệ thống đã ngừng hoạt động.

## 2. Phân biệt các trạng thái

Không nên gom tất cả thành một trạng thái “đã migration”.

| Trạng thái | Điều đang xảy ra | Điều chưa được phép kết luận |
|---|---|---|
| Đã chuyển hướng sử dụng | Người dùng và ứng dụng chính dùng hệ thống mới | Không còn người đọc hệ thống cũ |
| Đã đóng băng | Các đường ghi đã được chặn theo phạm vi xác định | Mọi bản sao đều không thay đổi hoặc đã hết quyền truy cập |
| Chỉ đọc có kiểm soát | Một nhóm nhỏ được đọc phục vụ đối chiếu hoặc phục hồi | Có thể giữ tài khoản cũ vô thời hạn |
| Chờ ngừng vận hành | Các điều kiện nghiệm thu đang được hoàn tất | Có thể xóa ngay dữ liệu và khóa mã hóa |
| Đã ngừng vận hành | Dịch vụ cũ không còn phục vụ; tài nguyên xử lý đã dừng hoặc được gỡ bỏ | Mọi bản sao lưu và dữ liệu lưu trữ đã hết hạn |
| Đã tiêu hủy trong phạm vi | Các bản sao thuộc phạm vi đã được xử lý và kiểm chứng | Bản sao do một bên khác quản lý cũng đã bị xóa |

Một vòng đời có thể được mô hình hóa như sau:

```mermaid
flowchart LR
    A["Hệ thống cũ đang chạy"] --> B["Đã chuyển sang đích"]
    B --> C["Đóng băng và theo dõi"]
    C --> D{"Đạt cổng nghiệm thu?"}
    D -- "Chưa" --> C
    D -- "Có" --> E["Lưu trữ và kiểm thử phục hồi"]
    E --> F["Thu hồi quyền và ngừng dịch vụ"]
    F --> G["Theo dõi bản sao còn phải giữ"]
    G --> H["Xóa khi đủ điều kiện và chốt bằng chứng"]
```

Mốc kết thúc cửa sổ quay lui phải rõ ràng. Trước mốc đó, một số thay đổi cần đảo ngược được. Sau mốc đó, hệ thống có thể chỉ còn khả năng khôi phục từ lưu trữ, không còn khả năng “đổi lại địa chỉ kết nối” để phục vụ ngay.

**Nguyên tắc:** trạng thái của dịch vụ và trạng thái của dữ liệu là hai trục khác nhau. Có thể ngừng máy tính toán hôm nay nhưng vẫn phải giữ bản lưu trữ có kiểm soát trong nhiều tháng.

## 3. Xác định phạm vi thực sự của nền tảng cũ

### 3.1. Không chỉ kiểm kê máy chủ

Một nền tảng dữ liệu gồm nhiều mặt phẳng phụ thuộc:

| Nhóm | Thành phần cần kiểm kê |
|---|---|
| Dữ liệu | Bảng, view, vùng raw, staging, mart, tệp xuất, dữ liệu tạm |
| Thu thập | Kết nối nguồn, CDC, tiến trình polling, topic, hàng đợi, schema |
| Biến đổi | Dự án dbt, Spark job, thư viện dùng chung, UDF, thủ tục |
| Điều phối | DAG, lịch chạy, trigger, retry, backfill, cảm biến |
| Tiêu thụ | BI, notebook, API, ứng dụng, tác vụ xuất dữ liệu, đối tác |
| Danh tính và bí mật | Tài khoản, nhóm, role, service principal, token, khóa API, secret |
| Hạ tầng | Cụm xử lý, endpoint, network rule, storage, catalog, kết nối riêng |
| Khả năng phục hồi | Snapshot, backup, bản sao vùng khác, khóa mã hóa, cấu hình khôi phục |
| Quản trị | Catalog, lineage, kiểm tra chất lượng, nhật ký truy cập, cảnh báo |

Đặc biệt chú ý các công việc chỉ chạy theo tuần, tháng hoặc khi đóng sổ. Không thấy truy vấn trong một vài ngày không chứng minh một bảng đã không còn người dùng.

### 3.2. Kết hợp nhiều nguồn bằng chứng

Một danh sách cấu hình chỉ cho biết hệ thống *có thể* được sử dụng. Nhật ký chạy và truy cập cho biết hệ thống *đã* được sử dụng trong khoảng quan sát.

Nên đối chiếu ít nhất:

- Lineage từ nguồn đến bảng đích và các báo cáo sử dụng bảng.
- Lịch sử truy vấn, xác thực và truy cập kho đối tượng.
- Mã nguồn chứa hostname, tên catalog, bucket hoặc chuỗi kết nối cũ.
- Cấu hình runtime, biến môi trường, secret và cấu hình triển khai.
- Lịch điều phối, lần chạy gần nhất và các lần chạy đã lên lịch.
- Xác nhận của chủ sở hữu nghiệp vụ đối với các quy trình ít xuất hiện.

Với dbt, cần cập nhật cả cấu hình kết nối, khai báo source, mô hình downstream, test, snapshot và tài liệu. Một source freshness check vẫn trỏ về kho cũ có thể gây cảnh báo sai dù mô hình chính đã di chuyển.

Với Spark, cần kiểm tra đường dẫn đọc/ghi, catalog, checkpoint và trạng thái xử lý. Không xóa checkpoint chỉ vì cụm cũ đã dừng nếu đích vẫn cần trạng thái đó để phục hồi hoặc tránh đọc lại dữ liệu sai cách.

Kết quả kiểm kê nên có chủ sở hữu và quyết định cho từng mục:

| Tài sản | Chủ sở hữu | Phụ thuộc còn lại | Quyết định | Bằng chứng |
|---|---|---|---|---|
| Bảng doanh thu cũ | Nhóm phân tích | Báo cáo tháng | Chuyển báo cáo rồi lưu trữ | ID lần chạy báo cáo trên đích |
| Tiến trình CDC | Nhóm ingestion | Nguồn giao dịch | Dừng sau khi đích bắt kịp điểm chốt | Vị trí log và kết quả đối chiếu |
| Tài khoản BI cũ | Nhóm BI | Không còn | Thu hồi | Kết quả thử truy cập bị từ chối |
| Kho backup | Nhóm hạ tầng | Phục hồi và chính sách giữ | Giữ hạn chế đến ngày đủ điều kiện xóa | Manifest, lịch hết hạn, người quản lý |

Nếu không tìm được chủ sở hữu cho một tài sản có dữ liệu nhạy cảm, đó là một blocker cần xử lý, không phải lý do để mặc định giữ mãi hoặc xóa ngay.

## 4. Thiết kế cổng nghiệm thu trước khi ngừng

Cổng nghiệm thu là điều kiện cụ thể, có người phê duyệt và bằng chứng có thể kiểm tra. “Hệ thống mới có vẻ ổn” không phải một tiêu chí.

### 4.1. Cổng dữ liệu

Cần trả lời được:

- Tất cả bảng và phân vùng trong phạm vi đã được chuyển chưa?
- Có thiếu cập nhật hoặc bản ghi xóa không?
- Kiểu dữ liệu, múi giờ, độ chính xác số và quy tắc xử lý null có thay đổi không?
- Các tổng số nghiệp vụ có khớp theo ngưỡng đã thống nhất không?
- Có dữ liệu đến muộn cần một đường tiếp nhận sau chuyển đổi không?

Đối với batch, lưu lại mốc dữ liệu của mỗi bên khi đối chiếu. So sánh một bảng nguồn tiếp tục thay đổi với bảng đích tại thời điểm khác sẽ tạo chênh lệch không phản ánh lỗi di chuyển.

Đối với CDC hoặc streaming, cần chứng minh đích đã áp dụng dữ liệu đến **điểm chốt xác định**. Điểm chốt có thể là vị trí log hoặc tập offset theo phân vùng; nó không nhất thiết là một timestamp duy nhất.

Lag bằng không tại một lần đo không đủ nếu nguồn vẫn tiếp tục ghi. Cần phối hợp việc chặn ghi, drain luồng hoặc bàn giao quyền ghi, ghi nhận điểm chốt và kiểm tra cách xử lý các sự kiện đến muộn. Các ngữ nghĩa cập nhật, xóa và chống trùng cũng phải được kiểm tra.

### 4.2. Cổng vận hành và nghiệp vụ

Các tiêu chí cần phản ánh công việc thực:

- Mô hình dbt và các kiểm tra chất lượng đạt yêu cầu trên đích.
- Các tác vụ Spark và DAG chạy qua đủ chu kỳ đại diện.
- Báo cáo quan trọng được chủ nghiệp vụ nghiệm thu.
- Độ trễ, thời gian chạy, chi phí và khả năng chịu lỗi trong giới hạn chấp nhận.
- Đã thử phục hồi từ bản lưu trữ nếu phương án ngừng phụ thuộc vào bản lưu đó.
- Có người nhận vận hành nền tảng mới và xử lý các nghĩa vụ lưu trữ còn lại.

Ví dụ bộ cổng nghiệm thu:

| Cổng | Tiêu chí minh họa | Người xác nhận |
|---|---|---|
| Toàn vẹn | Không thiếu phân vùng; kiểm tra khóa và tổng nghiệp vụ đạt ngưỡng riêng cho từng tập | Data owner |
| Tính liên tục | Báo cáo quan trọng chạy thành công trên đích qua chu kỳ đã chọn | Chủ nghiệp vụ |
| Luồng ghi | Không còn producer ghi vào cũ; đích vượt điểm chốt đã lưu | Nhóm ingestion |
| Phục hồi | Khôi phục mẫu trong môi trường cách ly, đọc và giải mã được | Nhóm vận hành |
| An toàn | Quyền quản trị, token và đường truy cập cũ được xử lý theo kế hoạch | Nhóm bảo mật |
| Lưu giữ | Ma trận lưu giữ và ngoại lệ đã được duyệt | Chủ dữ liệu và người phụ trách tuân thủ |

“Ngưỡng đạt” phải được định nghĩa trước, không điều chỉnh sau chỉ để khiến kết quả đẹp hơn. Tập dữ liệu dùng cho đối soát tài chính có thể yêu cầu khớp chính xác; tập số thực tính toán có thể cần dung sai được giải thích rõ.

## 5. Xây dựng ma trận lưu giữ dữ liệu

### 5.1. Mỗi quy tắc cần đủ thành phần

Một chính sách có ích phải chỉ rõ:

1. **Đối tượng:** dữ liệu nào, gồm cả bản sao và tệp xuất.
2. **Mục đích giữ:** phục hồi, kiểm toán, nghĩa vụ hợp đồng hoặc nhu cầu nghiệp vụ đã được duyệt.
3. **Mốc bắt đầu:** thời điểm tạo, kết thúc kỳ, ngừng sử dụng hoặc một sự kiện khác.
4. **Thời hạn:** số ngày, tháng hoặc một điều kiện kết thúc xác định.
5. **Nơi lưu và mức bảo vệ:** mã hóa, giới hạn đọc, bất biến nếu cần.
6. **Quyền truy cập:** ai được đọc, trong trường hợp nào và có cần phê duyệt không.
7. **Cách xử lý hết hạn:** xóa tự động, xóa có phê duyệt hoặc đánh giá lại.
8. **Ngoại lệ:** giữ do tranh chấp, điều tra hoặc yêu cầu bảo toàn.
9. **Chủ sở hữu:** ai chịu trách nhiệm khi đội migration đã giải tán.
10. **Bằng chứng:** tài liệu phê duyệt, manifest và nhật ký thực thi.

Các con số dưới đây chỉ là giả định học tập, **không phải thời hạn pháp lý áp dụng chung**. Thời hạn thật cần theo chính sách được tổ chức phê duyệt và nghĩa vụ liên quan.

| Loại dữ liệu | Mốc tính thời hạn | Giả định thời hạn | Cách quản lý |
|---|---|---|---|
| Tệp staging dùng cho migration | Khi đích được nghiệm thu | 7 ngày | Xóa có kiểm tra, trừ ngoại lệ |
| Bản xuất phục vụ phục hồi | Thời điểm tạo bản lưu trữ | 90 ngày | Kho riêng, mã hóa, truy cập theo yêu cầu |
| Backup của nền tảng cũ | Ngày tạo từng bản backup | 35 ngày | Theo dõi hết hạn từng thế hệ và bản sao |
| Nhật ký nghiệm thu | Khi hồ sơ được chốt | 365 ngày | Chỉ lưu thông tin cần thiết, phân quyền riêng |
| Tập đang được yêu cầu bảo toàn | Theo quyết định giữ riêng | Chưa có ngày xóa khi giữ còn hiệu lực | Chặn xóa, định kỳ rà soát và ghi chủ sở hữu |

Không áp dụng thời hạn của bản lưu trữ 90 ngày cho toàn bộ dữ liệu đích. Dữ liệu đang vận hành trên đích có vòng đời riêng.

### 5.2. Phân biệt hết thời hạn và đã xóa

Có ít nhất ba mốc khác nhau:

- **Đủ điều kiện xóa:** thời hạn tối thiểu đã hết và không có lệnh giữ.
- **Đã yêu cầu hoặc đã chạy tác vụ xóa:** hệ thống đã tiếp nhận hoặc thực thi thao tác.
- **Đã kiểm chứng theo phạm vi:** không còn phiên bản truy cập được trong các vị trí đã kiểm kê, hoặc có xác nhận xử lý phù hợp từ bên quản lý lưu trữ.

Một tác vụ lifecycle chạy bất đồng bộ có thể xử lý chậm hơn ngày hết hạn. Không báo “đã xóa toàn bộ” chỉ vì đã cấu hình quy tắc.

Ngoài thời hạn tối thiểu phải giữ, có thể tồn tại yêu cầu không giữ quá lâu. Nếu cơ chế backup hoặc khóa bất biến không đáp ứng được, phải đưa thành xung đột chính sách và giải quyết trước khi đóng hồ sơ, không âm thầm kéo dài lưu giữ.

### 5.3. Ngoại lệ bảo toàn dữ liệu

Yêu cầu bảo toàn, thường gọi là legal hold, có thể ngăn xóa một tập dữ liệu dù thời hạn bình thường đã hết. Cách xử lý:

- Xác định chính xác phạm vi dữ liệu, bản sao và người phê duyệt yêu cầu giữ.
- Gắn ngoại lệ vào hồ sơ vòng đời và cơ chế ngăn xóa tương ứng.
- Giới hạn người được đọc; yêu cầu giữ không có nghĩa là mở quyền truy cập.
- Theo dõi thời điểm rà soát, người có quyền dỡ giữ và bằng chứng quyết định.
- Chỉ tiếp tục quy trình xóa sau khi có quyết định hợp lệ và đã kiểm tra lại các điều kiện khác.

Không suy luận rằng một lệnh xóa mới luôn thắng một yêu cầu bảo toàn cũ. Những xung đột này cần người có thẩm quyền của tổ chức giải quyết.

## 6. Lưu trữ phải đi kèm khả năng đọc lại

Một thư mục chứa tệp không tự trở thành bản lưu trữ có thể sử dụng.

### 6.1. Bộ thông tin lưu trữ tối thiểu

Nên lưu cùng dữ liệu:

- Danh sách dataset, phân vùng, khoảng thời gian và số lượng bản ghi.
- Schema, định dạng, encoding, múi giờ và quy ước null.
- Manifest tên tệp, kích thước và checksum.
- Từ điển dữ liệu và các quy tắc biến đổi quan trọng.
- Phiên bản mã hoặc cấu hình cần để diễn giải dữ liệu.
- Điểm chốt CDC, thông tin snapshot hoặc phiên bản bảng liên quan.
- Hướng dẫn phục hồi và kiểm tra sau phục hồi.
- Mối liên hệ tới khóa mã hóa, không chứa vật liệu khóa bí mật.
- Chính sách lưu giữ, ngoại lệ, người sở hữu và yêu cầu phê duyệt truy cập.

Checksum giúp phát hiện thay đổi byte; nó không chứng minh rằng phép join hoặc phép tính doanh thu đã đúng. Kiểm tra toàn vẹn vật lý và đối chiếu nghiệp vụ là hai lớp khác nhau.

### 6.2. Đặc thù của lakehouse

Trong lakehouse, một bảng không chỉ gồm các tệp dữ liệu nhìn thấy trong thư mục. Khả năng đọc bảng có thể phụ thuộc vào metadata, transaction log, manifest, snapshot và tham chiếu đến các tệp cũ.

Do đó:

- Không chỉ sao chép các tệp dữ liệu hiện tại rồi giả định có thể tái tạo đúng trạng thái bảng.
- Xác định rõ lưu trạng thái bảng tại một mốc hay lưu toàn bộ lịch sử cần thiết.
- Kiểm tra tác động của việc hết hạn snapshot, dọn tệp không còn tham chiếu và vòng đời đối tượng.
- Phân biệt xóa khỏi catalog với xóa các tệp vật lý của bảng, đặc biệt với bảng external.
- Xác minh các bản sao, phiên bản đối tượng và vùng lưu trữ liên quan.

Nếu chỉ cần dữ liệu dạng bảng tại một mốc, có thể chọn xuất sang định dạng mở kèm schema và tài liệu thay vì giữ toàn bộ engine cũ. Quyết định này phải phản ánh nhu cầu phục hồi thật: đọc lại dữ liệu khác với tái dựng đầy đủ hành vi của hệ thống.

### 6.3. Khóa mã hóa là một phụ thuộc lưu giữ

Giữ tệp mã hóa nhưng xóa khóa giải mã sẽ khiến bản lưu trữ không còn dùng được. Ngược lại, giữ quyền giải mã quá rộng lại làm suy yếu việc thu hồi quyền.

Cần tách:

- Danh tính từng dùng để vận hành nền tảng cũ.
- Quyền quản lý khóa.
- Quyền giải mã bản lưu trữ.
- Danh tính tạm thời dùng để khôi phục có phê duyệt.

Khóa phục vụ bản lưu còn phải giữ được quản lý bởi một chủ sở hữu rõ ràng, với quyền tối thiểu và nhật ký sử dụng. Không xóa khóa trước khi tất cả bản sao phụ thuộc đã được xử lý và các ngoại lệ đã kết thúc.

Xóa khóa có thể là một phần của chiến lược tiêu hủy mật mã trong một thiết kế phù hợp. Nó không tự chứng minh rằng mọi bản sao dữ liệu đã bị tiêu hủy: còn phải xét khóa sao chép, bản xuất rõ, cơ chế phục hồi khóa và các kho lưu khác.

## 7. Thu hồi quyền theo thứ tự phụ thuộc

### 7.1. Lập bản đồ danh tính

Với mỗi danh tính, ghi lại:

- Người hoặc dịch vụ sở hữu.
- Tài nguyên được truy cập và mức quyền.
- Cơ chế xác thực: mật khẩu, token, chứng chỉ hoặc danh tính liên kết.
- Nơi đang sử dụng: ứng dụng, job, công cụ BI, CI/CD.
- Có dùng chung với nền tảng mới hay không.
- Kế hoạch thay thế, thu hồi và cách xác minh.

Đừng vô hiệu hóa một service account dùng chung khi chưa tách các tác vụ của hệ thống mới. Nếu không, việc “dọn hệ thống cũ” sẽ trở thành sự cố của hệ thống đích.

### 7.2. Thứ tự thực hiện thực dụng

Một trình tự thông thường:

1. Tạo hoặc xác nhận danh tính riêng cho hệ thống đích.
2. Chuyển các consumer và producer sang danh tính, endpoint và secret mới.
3. Dừng lịch chạy và chặn các đường ghi cũ sau điểm chốt được duyệt.
4. Thu hồi quyền đọc thường trực không còn cần thiết.
5. Chỉ giữ quyền phục hồi hoặc lưu trữ theo cơ chế có phê duyệt.
6. Thu hồi role binding, quyền kế thừa, kết nối liên tài khoản và quyền chia sẻ.
7. Vô hiệu hóa credential cũ, xử lý token hoặc phiên đang tồn tại theo cơ chế của hệ thống.
8. Kiểm tra truy cập bị từ chối và kiểm tra nền tảng đích vẫn hoạt động.
9. Gỡ cấu hình, tham chiếu secret và tự động hóa có thể cấp lại quyền cũ.

Thứ tự có thể thay đổi theo sản phẩm, nhưng nguyên tắc không đổi: **tách phụ thuộc trước, thu hồi quyền sau, xác minh cả hai phía**.

Vô hiệu hóa một tài khoản không phải lúc nào cũng vô hiệu ngay mọi token hoặc phiên đang tồn tại. Cần kiểm tra cơ chế hiệu lực của từng loại credential, thời hạn còn lại và cách thu hồi phù hợp. Chặn mạng có thể là lớp bảo vệ bổ sung, không thay thế việc thu hồi quyền ở lớp danh tính.

### 7.3. Kiểm tra âm và kiểm tra dương

Hai nhóm kiểm tra cần chạy song song:

- **Kiểm tra âm:** danh tính cũ không đọc, ghi hoặc cấp quyền vào tài nguyên cũ ngoài ngoại lệ được duyệt.
- **Kiểm tra dương:** danh tính mới vẫn chạy được pipeline, đọc dữ liệu đích và phục hồi bản lưu đúng phạm vi.

Không dùng dữ liệu nhạy cảm để thử một cách không cần thiết. Một phép kiểm tra quyền bằng danh tính kiểm thử được duyệt, trên tài nguyên đại diện và có nhật ký thường phù hợp hơn việc tải hàng loạt dữ liệu.

Nếu một truy cập thử vẫn thành công, kiểm tra quyền nhóm, quyền kế thừa, phiên đã cấp, credential khác và đường truy cập trực tiếp. Sửa đúng nguyên nhân thay vì chỉ xóa một tên người dùng khỏi giao diện.

### 7.4. Đừng để mã tự tạo lại thứ vừa xóa

Hệ thống có thể bị “hồi sinh” bởi:

- Pipeline CI/CD triển khai lại cấu hình cũ.
- Infrastructure as Code còn khai báo role hoặc tài nguyên.
- DAG có retry hoặc backfill chưa hủy.
- Template môi trường vẫn chứa endpoint cũ.
- Công cụ đồng bộ quyền tự thêm lại nhóm đã bị gỡ.

Phải cập nhật nguồn cấu hình có thẩm quyền và xử lý lần chạy chờ. Xóa thủ công trên giao diện mà không sửa nguồn quản lý sẽ không bền vững.

## 8. Xử lý backup, bản sao và chi phí còn lại

### 8.1. Backup không phải “vùng ngoài chính sách”

Kiểm kê cả:

- Backup tự động và thủ công.
- Snapshot trước nâng cấp hoặc trước migration.
- Bản sao khác vùng hoặc tài khoản.
- Phiên bản cũ của đối tượng.
- Tệp xuất về máy trung gian hoặc công cụ hỗ trợ.
- Cache và trích xuất dữ liệu của BI.
- Log, dead-letter queue và checkpoint chứa dữ liệu hoặc thông tin nhạy cảm.

Một backup có thời hạn 35 ngày tính từ ngày tạo từng bản không nhất thiết hết hạn cùng ngày với hệ thống nguồn. Nếu backup tiếp tục được sinh sau cutover, phải tính lại mốc cuối cùng.

Nếu không thể xóa chọn lọc bản ghi trong backup bất biến, cần làm rõ cách hạn chế sử dụng, thời hạn hết hiệu lực và quy trình xử lý khi phục hồi. Một bản phục hồi không được trở thành đường đưa dữ liệu đã bị hạn chế hoặc đã có yêu cầu xóa quay lại môi trường sản xuất.

### 8.2. Ngừng chi phí nhưng không mất khả năng quản lý

Có thể tắt compute trước khi xóa storage. Tuy nhiên, vẫn phải giữ đủ khả năng:

- Kiểm tra truy cập và tình trạng lưu trữ.
- Theo dõi lifecycle và lỗi xóa.
- Truy cập metadata cần cho phục hồi.
- Quản lý khóa mã hóa.
- Ghi và đọc nhật ký cần thiết.

So sánh chi phí trước và sau theo các nhóm: compute, storage, backup, mạng, giấy phép và các dịch vụ quản trị còn lại. Một nền tảng đã tắt cluster nhưng vẫn giữ snapshot đắt tiền chưa đạt mục tiêu chi phí ban đầu.

Đừng xóa nhật ký vận hành trước khi xuất bằng chứng cần thiết. Cũng không giữ toàn bộ log vô thời hạn chỉ để “phòng khi cần”; bản thân log có thể chứa dữ liệu nhạy cảm.

## 9. Runbook minh họa cho một migration kho dữ liệu

### 9.1. Bối cảnh giả định

Một nhóm chuyển kho dữ liệu LegacyDW sang lakehouse mới:

- Dữ liệu đơn hàng đi qua CDC.
- dbt tạo bảng doanh thu theo ngày.
- Spark tổng hợp một tập dữ liệu lớn phục vụ phân tích.
- Có ba dashboard hằng ngày và một báo cáo đóng sổ hằng tháng.
- Đã chọn D0 là mốc bàn giao quyền ghi và bắt đầu cửa sổ quay lui.
- Cửa sổ quay lui kéo dài 14 ngày tính từ D0.
- Bản lưu trữ cuối được tạo tại D0 và phải giữ 90 ngày tính từ lúc tạo.
- Backup cũ có thời hạn 35 ngày từ ngày tạo từng bản; bản cuối được tạo tại D0.
- Không có yêu cầu bảo toàn tại thời điểm lập kế hoạch.

Đây là các điều kiện riêng của ví dụ, không phải khuyến nghị mặc định.

### 9.2. Các bước và điểm dừng

| Giai đoạn | Hành động | Bằng chứng hoặc điều kiện dừng |
|---|---|---|
| Trước D0 | Chuyển consumer, tách tài khoản dùng chung, thử khôi phục | Danh sách consumer, kết quả thử, phê duyệt |
| Tại D0 | Chốt luồng ghi, ghi vị trí CDC, xác minh đích đã áp dụng đến điểm chốt | Điểm chốt và kết quả đối chiếu được lưu |
| Sau D0 | Chặn ghi cũ, giới hạn đọc, theo dõi tải và chất lượng trên đích | Không có writer cũ ngoài phạm vi được duyệt |
| D0 đến D+14 | Quan sát pipeline, dashboard và chu kỳ nghiệp vụ cần thiết | Sự cố hoặc thiếu nghiệm thu thì giữ cổng đóng |
| Từ D+14 | Chỉ ngừng dịch vụ nếu tất cả cổng đạt | Phê duyệt kết thúc khả năng quay lui |
| Từ D+35 | Kiểm tra xử lý backup đủ điều kiện hết hạn | Xác nhận từng bản, không chỉ một lịch chung |
| Từ D+90 | Đánh giá xóa bản lưu trữ nếu không có ngoại lệ mới | Kiểm tra hold, thực thi xóa, kiểm chứng |

**Điểm quan trọng:** báo cáo đóng sổ chỉ chạy hằng tháng. Nếu chưa có một lần chạy đại diện trên nền tảng mới hoặc kiểm thử được chủ nghiệp vụ chấp nhận, 14 ngày trôi qua không tự mở cổng ngừng. Nhóm phải bổ sung kiểm thử hoặc lùi mốc, không chỉ chờ đồng hồ.

Tại D+35 hoặc D+90, dữ liệu chỉ *đủ điều kiện xử lý theo giả định*. Cần xét các phiên bản, bản sao, khóa bất biến và thời gian thực thi thực tế trước khi chốt bằng chứng đã xóa.

### 9.3. Quay lui không chỉ là đổi endpoint

Nếu nền tảng đích đã nhận dữ liệu mới sau D0, nền tảng cũ có thể bị lạc hậu. Trước khi quay lui, cần biết:

- Dữ liệu mới có được đồng bộ ngược hay phải phát lại?
- Các cập nhật và xóa có bảo toàn thứ tự, tránh trùng không?
- Schema hai phía còn tương thích không?
- Writer nào được phép hoạt động trong quá trình chuyển lại?
- Mốc đối chiếu nào chứng minh nền tảng cũ đủ mới để phục vụ?

Nếu không trả lời được, phương án phải được gọi là khôi phục và hòa giải dữ liệu, không nên mô tả như quay lui tức thời. Sau khi đã xóa thành phần cần thiết, không hứa một đường quay lui không còn tồn tại.

## 10. Quản lý công việc ngừng bằng dữ liệu

Công việc này nên được theo dõi như một sản phẩm vận hành có trạng thái, thay vì một chuỗi tin nhắn.

### 10.1. Sổ theo dõi tài sản

Ví dụ cấu trúc bảng quản trị, chỉ mang tính minh họa:

```sql
CREATE TABLE retirement_inventory (
    asset_id                 VARCHAR(200),
    asset_type               VARCHAR(80),
    owner_team               VARCHAR(120),
    disposition              VARCHAR(40),
    retention_until          TIMESTAMP,
    hold_active              BOOLEAN,
    credentials_reviewed     BOOLEAN,
    recovery_test_passed     BOOLEAN,
    evidence_ref             VARCHAR(500),
    retirement_state         VARCHAR(40)
);
```

Trong triển khai thật, cần ràng buộc khóa, kiểm soát sửa đổi, giá trị trạng thái hợp lệ và lịch sử thay đổi phù hợp với hệ quản trị đang dùng. Không lưu token hoặc mật khẩu vào sổ theo dõi.

Một truy vấn rà soát các tài sản còn thiếu quyết định:

```sql
SELECT asset_id, owner_team, disposition, evidence_ref
FROM retirement_inventory
WHERE owner_team IS NULL
   OR disposition IS NULL
   OR evidence_ref IS NULL;
```

Truy vấn này chỉ kiểm tra sự đầy đủ của hồ sơ, không chứng minh hệ thống đã hết quyền truy cập. Bằng chứng phải đến từ hệ thống thực thi quyền, lưu trữ và điều phối tương ứng.

### 10.2. Tự động hóa có cổng phê duyệt

Pipeline DataOps có thể tự động:

- Tổng hợp tài sản và phụ thuộc.
- So sánh cấu hình mong muốn với quyền và tài nguyên thực tế.
- Kiểm tra các bài test dbt hoặc báo cáo chất lượng.
- Tạo danh sách dữ liệu sắp hết hạn.
- Cảnh báo truy vấn còn vào endpoint cũ.
- Lưu kết quả kiểm tra và nhắc người sở hữu xử lý ngoại lệ.

Không nên nối thẳng “ngày hết hạn đã qua” với xóa không kiểm soát. Luồng quyết định tối thiểu phải kiểm tra ngoại lệ giữ, phạm vi, phê duyệt cần thiết và khả năng kiểm chứng kết quả. Tác vụ phá hủy cần được thiết kế riêng, giới hạn quyền và có cơ chế dừng.

## 11. Hồ sơ bàn giao và trách nhiệm sau migration

### 11.1. Ai chịu trách nhiệm gì?

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ dữ liệu | Nghiệm thu ý nghĩa dữ liệu, mục đích giữ và quyết định xử lý |
| Nhóm kỹ thuật dữ liệu | Chốt pipeline, đối chiếu, lineage và bàn giao luồng đích |
| Nhóm vận hành | Phục hồi, tắt dịch vụ, quản lý tài nguyên và kiểm chứng |
| Nhóm bảo mật | Xem xét danh tính, credential, đường truy cập và khóa |
| Người phụ trách tuân thủ | Làm rõ nghĩa vụ lưu giữ, yêu cầu bảo toàn và ngoại lệ |
| Chủ nghiệp vụ | Xác nhận báo cáo, kỳ đóng sổ và quy trình sử dụng |
| Người quản lý chi phí | Xác nhận chi phí còn lại và các nghĩa vụ hợp đồng liên quan |

Tên vai trò có thể khác theo tổ chức, nhưng mỗi quyết định phải có một người hoặc nhóm chịu trách nhiệm rõ ràng.

### 11.2. Bộ hồ sơ hoàn tất

Nên có:

- Phạm vi tài sản và các hạng mục loại trừ.
- Biên bản nghiệm thu dữ liệu và nghiệp vụ.
- Điểm chốt dữ liệu và thời điểm dừng ghi.
- Manifest bản lưu trữ và kết quả phục hồi.
- Ma trận lưu giữ, ngoại lệ và ngày rà soát tiếp theo.
- Kết quả thu hồi quyền, kiểm tra truy cập và các quyền còn được giữ.
- Danh sách tài nguyên đã ngừng, chi phí còn lại và lý do.
- Bằng chứng xóa trong phạm vi đã hoàn thành.
- Người nhận trách nhiệm với những bản sao chưa hết hạn.

Ví dụ cách ghi kết luận rõ ràng:

> LegacyDW đã ngừng phục vụ truy vấn và ghi dữ liệu. Các pipeline trong phạm vi đã chuyển sang lakehouse. Bản lưu trữ phục hồi và backup còn được giữ theo chính sách; nhóm vận hành chịu trách nhiệm theo dõi hết hạn. Quyền đọc thường trực đã được thu hồi, ngoại trừ cơ chế phục hồi có phê duyệt được liệt kê trong hồ sơ.

Kết luận này chính xác hơn “đã xóa hệ thống cũ” khi dữ liệu vẫn còn trong backup.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Tắt cluster trước khi kiểm kê | Mất cấu hình, metadata hoặc bằng chứng cần phục hồi | Chốt kiểm kê và xuất hồ sơ trước |
| Chỉ xem truy vấn gần đây | Bỏ sót báo cáo tháng hoặc tác vụ theo sự kiện | Quan sát đủ chu kỳ và xác nhận với chủ sở hữu |
| Giữ read-only cho mọi người | Dữ liệu cũ vẫn bị khai thác ngoài mục đích | Thu hẹp đọc theo nhu cầu đã duyệt |
| Xóa tài khoản dùng chung | Pipeline mới bị gián đoạn | Tách danh tính và kiểm tra phụ thuộc |
| Xóa khóa cùng máy chủ | Bản lưu còn phải giữ không giải mã được | Quản lý khóa theo vòng đời mọi bản sao phụ thuộc |
| Xóa bảng nhưng quên tệp external | Dữ liệu còn truy cập được qua storage | Kiểm kê catalog và dữ liệu vật lý riêng |
| Cấu hình lifecycle rồi báo đã xóa | Kết luận trước khi tác vụ hoàn tất | Theo dõi thực thi và kiểm chứng |
| Quên CI/CD và IaC | Quyền hoặc tài nguyên cũ được tạo lại | Sửa nguồn cấu hình có thẩm quyền |
| Kéo dài cửa sổ quay lui vô hạn | Tăng chi phí và phạm vi tấn công | Đặt mốc, người duyệt và tiêu chí kết thúc |
| Gắn mọi việc vào nhóm migration | Bản lưu hết hạn không ai xử lý | Bàn giao chủ sở hữu và lịch kiểm tra rõ ràng |

## 13. Bài tập tự kiểm tra

### Đề bài

Dựa trên tình huống LegacyDW ở mục 9, tại D+14 xuất hiện các thông tin:

1. Ba dashboard hằng ngày chạy đúng, nhưng báo cáo đóng sổ chưa được kiểm thử.
2. Tài khoản dịch vụ dùng chung vẫn được Spark trên đích sử dụng.
3. Một snapshot thủ công không có ngày hết hạn trong sổ kiểm kê.
4. Một tập dữ liệu vừa nhận yêu cầu bảo toàn được người có thẩm quyền xác nhận.
5. Có đề xuất xóa khóa mã hóa ngay khi tắt cluster để “thu hồi toàn bộ quyền”.

Hãy xác định:

- Những việc nào chặn phê duyệt ngừng dịch vụ theo kế hoạch hiện tại?
- Có thể thu hồi quyền nào trước mà không làm hỏng hệ thống mới?
- Cần sửa ma trận lưu giữ và trách nhiệm bàn giao ra sao?
- Bằng chứng nào cần bổ sung trước khi tuyên bố hoàn tất?

### Gợi ý tự đối chiếu

- Báo cáo đóng sổ chưa được nghiệm thu là khoảng trống của cổng nghiệp vụ. Cần kiểm thử đại diện được chấp nhận hoặc điều chỉnh mốc.
- Không được vô hiệu hóa ngay tài khoản dùng chung. Tách danh tính của Spark đích trước, sau đó xử lý quyền cũ.
- Snapshot chưa có quyết định vòng đời làm phạm vi lưu giữ chưa đầy đủ. Cần xác định nội dung, chủ sở hữu, mục đích và thời hạn.
- Yêu cầu bảo toàn làm thay đổi quyết định xóa cho tập liên quan và các bản sao thuộc phạm vi. Nó không nhất thiết buộc giữ compute của LegacyDW nếu đã có phương án bảo toàn và đọc lại được phê duyệt.
- Không xóa khóa đang phục vụ bản lưu còn phải giữ. Có thể thu hồi quyền giải mã của danh tính cũ và giữ cơ chế phục hồi có kiểm soát.
- Cần thêm kết quả nghiệm thu báo cáo, bằng chứng tách tài khoản, cập nhật snapshot và hold, kết quả kiểm thử truy cập và phục hồi.
- Các quyền đọc hoặc ghi cũ đã chứng minh không còn phụ thuộc có thể được thu hồi theo phạm vi được duyệt, dù một số hạng mục khác còn chờ xử lý.

## 14. Checklist trước khi chốt

- [ ] Mỗi tài sản có chủ sở hữu và quyết định vòng đời.
- [ ] Không còn consumer hoặc producer chưa xử lý.
- [ ] Đích đã đạt điểm chốt và các kiểm tra dữ liệu.
- [ ] Các chu kỳ nghiệp vụ quan trọng đã được nghiệm thu.
- [ ] Cửa sổ quay lui có mốc kết thúc và phương án thực tế.
- [ ] Bản lưu trữ đọc được, giải mã được và đã thử phục hồi.
- [ ] Backup, snapshot, phiên bản đối tượng và tệp xuất đã được kiểm kê.
- [ ] Thời hạn lưu giữ có mốc bắt đầu và cách xử lý rõ ràng.
- [ ] Ngoại lệ bảo toàn được gắn vào cả chính sách và cơ chế thực thi.
- [ ] Danh tính, credential, phiên và quyền kế thừa đã được rà soát.
- [ ] Cấu hình CI/CD, IaC và lịch điều phối không tạo lại hệ thống cũ.
- [ ] Có kiểm tra truy cập bị từ chối và kiểm tra nền tảng mới hoạt động.
- [ ] Chi phí còn lại có lý do và người chịu trách nhiệm.
- [ ] Bằng chứng xóa ghi đúng phạm vi, không khẳng định vượt quá khả năng kiểm chứng.
- [ ] Người nhận bàn giao biết việc gì còn phải làm và khi nào làm.

**Kết luận:** di chuyển dữ liệu kết thúc tốt khi hệ thống mới vận hành đúng, dữ liệu cũ có vòng đời được quản lý và quyền cũ không còn tồn tại ngoài ngoại lệ được kiểm soát. Ngừng nền tảng là một quy trình nghiệm thu và bàn giao có bằng chứng, không phải một thao tác tắt máy.

