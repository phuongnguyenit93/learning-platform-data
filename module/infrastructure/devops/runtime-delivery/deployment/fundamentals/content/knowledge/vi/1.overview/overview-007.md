# Rủi ro về gián đoạn, mất dữ liệu, bảo mật và hiệu năng

Một lần triển khai có thể hoàn tất về mặt kỹ thuật nhưng vẫn gây ra sự cố cho người dùng. Phiên bản mới có thể khởi động thành công nhưng không nhận được lưu lượng, xử lý sai dữ liệu, để lộ thông tin bí mật hoặc làm hệ thống chậm đến mức không đáp ứng được nhu cầu. Vì vậy, đánh giá một lần phát hành cần xem xét tác động trong suốt quá trình chuyển đổi từ phiên bản đang chạy sang phiên bản mới.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này đặt việc nhận diện rủi ro vào toàn bộ vòng đời triển khai: từ artifact, cấu hình và môi trường đích đến kiểm tra sức khỏe, điều phối lưu lượng và xác minh sau phát hành. Bốn nhóm rủi ro cần theo dõi là **gián đoạn dịch vụ**, **mất hoặc sai lệch dữ liệu**, **vi phạm bảo mật** và **suy giảm hiệu năng**. Chúng có thể xuất hiện riêng lẻ, nhưng thường liên quan và khuếch đại lẫn nhau.

## 1. Nhận diện bốn nhóm rủi ro

### Gián đoạn dịch vụ

Gián đoạn xảy ra khi người dùng không thể sử dụng một phần hoặc toàn bộ chức năng trong thời gian triển khai. Sự cố có thể kéo dài vài giây, ảnh hưởng một nhóm người dùng, hoặc làm dịch vụ ngừng hoạt động hoàn toàn.

Các nguyên nhân thường gặp gồm:

- Phiên bản mới không khởi động được do thiếu biến môi trường, sai cấu hình, thiếu quyền truy cập hoặc không tương thích với môi trường đích.
- Kiểm tra readiness thất bại khiến instance không được nhận lưu lượng; kiểm tra liveness cấu hình sai có thể khiến instance liên tục bị khởi động lại.
- Instance cũ bị dừng trước khi instance mới sẵn sàng, hoặc hệ thống không còn đủ năng lực phục vụ khi hai phiên bản cùng chạy.
- Kết nối đang xử lý bị đóng đột ngột vì quá trình thay thế instance không có thời gian drain phù hợp.
- Bộ định tuyến, load balancer, DNS hoặc service discovery chuyển lưu lượng sai đích.
- Dịch vụ phụ thuộc như cơ sở dữ liệu, hàng đợi hoặc dịch vụ xác thực không sẵn sàng khi phiên bản mới bắt đầu hoạt động.

Gián đoạn không chỉ được đo bằng việc máy chủ có đang chạy hay không. Một dịch vụ vẫn có thể trả về HTTP 200 nhưng chức năng quan trọng bị lỗi, chẳng hạn người dùng đăng nhập được nhưng không thể thanh toán. Vì vậy, cần kết hợp kiểm tra sức khỏe của tiến trình với kiểm tra chức năng và các giao dịch tổng hợp mô phỏng hành vi thực tế.

### Mất dữ liệu và sai lệch dữ liệu

Rủi ro dữ liệu gồm hai tình huống khác nhau:

- **Mất dữ liệu:** dữ liệu đã ghi bị xóa, ghi đè, không được lưu hoặc không thể khôi phục.
- **Sai lệch dữ liệu:** dữ liệu vẫn tồn tại nhưng không còn đúng, không nhất quán giữa các thành phần hoặc không phản ánh cùng một trạng thái nghiệp vụ.

Rủi ro thường xuất hiện khi thay đổi schema cơ sở dữ liệu, chuyển nơi lưu trữ, chạy tác vụ backfill, thay đổi định dạng thông điệp hoặc triển khai nhiều phiên bản ứng dụng cùng lúc. Ví dụ, phiên bản mới đổi tên một cột trong khi instance cũ vẫn đang đọc cột đó. Nếu xóa cột ngay trong cùng lần phát hành, các instance cũ có thể lỗi trong giai đoạn rolling deployment.

Một số nguyên nhân khác:

- Migration chạy nhầm môi trường, sai thứ tự hoặc tác động đến nhiều bản ghi hơn dự kiến.
- Tác vụ cập nhật dữ liệu bị chạy lặp, xử lý không idempotent hoặc dừng giữa chừng mà không có cơ chế tiếp tục an toàn.
- Hai phiên bản ghi cùng một bản ghi theo quy tắc khác nhau, gây ghi đè hoặc mất cập nhật.
- Queue được tiêu thụ lại sau khi khôi phục, tạo bản ghi trùng hoặc thực hiện lặp một thao tác nghiệp vụ.
- Volume, bucket hoặc đường dẫn lưu trữ bị cấu hình sai; instance mới ghi vào vùng lưu trữ tạm thay vì vùng dữ liệu bền vững.
- Bản sao lưu không đầy đủ, quá cũ hoặc chưa từng được thử khôi phục.

Có bản sao lưu không đồng nghĩa đã có khả năng khôi phục. Cần kiểm tra dữ liệu nào được sao lưu, thời điểm gần nhất có thể phục hồi, thời gian khôi phục và quy trình đưa ứng dụng trở lại trạng thái nhất quán. Hai chỉ số hữu ích là **RPO (Recovery Point Objective)**, mức mất dữ liệu tối đa có thể chấp nhận tính theo thời gian, và **RTO (Recovery Time Objective)**, thời gian mục tiêu để khôi phục dịch vụ.

### Rủi ro bảo mật

Triển khai thay đổi những thành phần có quyền truy cập vào dữ liệu, mạng và hạ tầng. Một cấu hình sai có thể mở rộng bề mặt tấn công ngay cả khi mã ứng dụng không có lỗ hổng mới.

Các tình huống cần chú ý:

- Secret, token hoặc khóa riêng bị đưa vào mã nguồn, image, artifact, log hoặc thông tin lỗi.
- Tài khoản triển khai có quyền rộng hơn mức cần thiết, hoặc quyền của workload mới không được giới hạn theo nhiệm vụ.
- Cổng quản trị, endpoint debug, dịch vụ nội bộ hoặc kho lưu trữ bị công khai ngoài dự kiến.
- Image nền và thư viện phụ thuộc chứa lỗ hổng đã biết, hoặc artifact không xác định được nguồn tạo.
- Cấu hình TLS, chứng thư, chính sách mạng hay xác thực bị thiếu hoặc thay đổi ngoài ý muốn.
- Quy trình triển khai cho phép người không phù hợp sửa artifact, thay đổi cấu hình production hoặc bỏ qua bước phê duyệt cần thiết.

Rủi ro bảo mật có thể ảnh hưởng cả tính bí mật, tính toàn vẹn và tính sẵn sàng. Chẳng hạn, một credential bị lộ có thể dẫn đến truy cập trái phép và sửa dữ liệu; việc kẻ tấn công xóa dữ liệu hoặc làm cạn tài nguyên cũng có thể gây gián đoạn dịch vụ.

### Suy giảm hiệu năng

Phiên bản mới có thể hoạt động ổn định nhưng xử lý chậm hơn, tiêu thụ nhiều CPU hoặc bộ nhớ hơn, tạo nhiều truy vấn hơn hoặc làm hàng đợi tăng nhanh. Khi tải tăng, suy giảm hiệu năng có thể chuyển thành lỗi và gián đoạn.

Nguyên nhân phổ biến:

- Cache rỗng sau khi thay instance, khiến cơ sở dữ liệu hoặc dịch vụ phụ thuộc nhận tải tăng đột biến.
- Thay đổi truy vấn, schema hoặc execution plan làm tăng thời gian truy cập dữ liệu.
- Giới hạn CPU, bộ nhớ, connection pool hoặc số worker không phù hợp với phiên bản mới.
- Autoscaling phản ứng chậm hơn tốc độ tăng lưu lượng.
- Một thay đổi làm tăng số lần gọi dịch vụ phụ thuộc hoặc kích hoạt retry quá mức.
- Lưu lượng được phân phối không đều, khiến một số instance quá tải trong khi instance khác còn nhàn rỗi.
- Tác vụ migration hoặc backfill cạnh tranh tài nguyên với giao dịch phục vụ người dùng.

Không nên chỉ nhìn thời gian phản hồi trung bình. Giá trị trung bình có thể che khuất một nhóm nhỏ yêu cầu rất chậm. Các phân vị như **p95** và **p99**, tỷ lệ lỗi, thông lượng, mức sử dụng tài nguyên và độ dài hàng đợi giúp phát hiện vấn đề rõ hơn. Nên so sánh các chỉ số này với đường cơ sở trước triển khai và với mục tiêu dịch vụ (SLO) đã xác định.

## 2. Hiểu cách các rủi ro khuếch đại lẫn nhau

Một thay đổi có thể khởi phát nhiều loại sự cố. Ví dụ, migration giữ khóa bảng quá lâu làm truy vấn tăng độ trễ. Ứng dụng hết thời gian chờ rồi tự retry; số yêu cầu tăng thêm khiến connection pool cạn, tỷ lệ lỗi tăng và dịch vụ có thể mất khả năng phục vụ. Nếu đội triển khai chỉ nhìn thấy lỗi ứng dụng mà không theo dõi migration và tài nguyên cơ sở dữ liệu, nguyên nhân gốc sẽ khó được nhận ra.

Sơ đồ sau minh họa một chuỗi sự cố có thể xảy ra:

~~~mermaid
flowchart TD
    A["Thay đổi schema hoặc migration"] --> B["Truy vấn bị chặn hoặc chậm"]
    B --> C["Độ trễ và timeout tăng"]
    C --> D["Ứng dụng retry nhiều hơn"]
    D --> E["Connection pool và tài nguyên bị bão hòa"]
    E --> F["Tỷ lệ lỗi tăng, dịch vụ gián đoạn"]
    A --> G["Phiên bản cũ và mới không tương thích"]
    G --> F
    F --> H["Rollback ứng dụng"]
    H --> I["Schema vẫn ở trạng thái mới"]
    I --> J["Phiên bản cũ tiếp tục lỗi nếu không tương thích"]
~~~

Các mối liên hệ cần đánh giá trước khi phát hành:

| Thay đổi hoặc điều kiện | Rủi ro có thể phát sinh tiếp theo |
| --- | --- |
| Cấu hình sai endpoint hoặc credential | Khởi động thất bại, lỗi kết nối, retry và gián đoạn |
| Migration khóa bảng hoặc backfill quá nhanh | Độ trễ tăng, cạn kết nối, giảm thông lượng |
| Hai phiên bản không tương thích về schema hoặc thông điệp | Lỗi xử lý, dữ liệu sai lệch, rollback khó khăn |
| Quyền truy cập của workload quá rộng | Truy cập trái phép, rò rỉ hoặc sửa dữ liệu |
| Cache lạnh và năng lực dự phòng thấp | Tải dồn vào dịch vụ phụ thuộc, hiệu năng suy giảm |

Do đó, đánh giá rủi ro cần xem xét cả nguyên nhân trực tiếp, hệ quả dây chuyền và khả năng phát hiện sự cố trước khi người dùng bị ảnh hưởng.

## 3. Đánh giá mức độ rủi ro trước khi triển khai

Một cách thực hành là ghi nhận từng rủi ro theo **khả năng xảy ra** và **mức độ tác động**. Có thể dùng ma trận thấp, trung bình, cao để ưu tiên xử lý. Đây là công cụ hỗ trợ thảo luận; điểm số không thay thế hiểu biết về kiến trúc, dữ liệu và nghiệp vụ.

| Nhóm rủi ro | Câu hỏi đánh giá | Tác động cần xem xét | Tín hiệu phát hiện |
| --- | --- | --- | --- |
| Gián đoạn | Nếu instance mới không sẵn sàng, còn đủ instance phục vụ không? | Người dùng không truy cập được chức năng hoặc giao dịch bị gián đoạn | Readiness thất bại, tỷ lệ lỗi tăng, probe thất bại, lưu lượng không đến được instance |
| Dữ liệu | Migration có thể mất, ghi đè hoặc làm sai dữ liệu nào? Có thể khôi phục đến thời điểm nào? | Mất giao dịch, dữ liệu không nhất quán, sai báo cáo hoặc không thể phục hồi | Sai lệch số lượng bản ghi, lỗi constraint, bản ghi trùng, chênh lệch đối soát |
| Bảo mật | Artifact, secret, quyền và endpoint mới có được kiểm soát không? | Rò rỉ thông tin, truy cập trái phép, sửa hoặc xóa dữ liệu | Cảnh báo quét, quyền bất thường, truy cập bị từ chối hoặc log truy cập đáng ngờ |
| Hiệu năng | Phiên bản mới có tiêu thụ tài nguyên hoặc tạo tải phụ thuộc cao hơn không? | Tăng độ trễ, giảm thông lượng, chi phí tăng hoặc quá tải | p95/p99 tăng, CPU/bộ nhớ cao, pool cạn, queue backlog tăng |

Khi xếp hạng, cần cân nhắc thêm phạm vi ảnh hưởng, thời gian phát hiện, khả năng đảo ngược và mức độ phụ thuộc vào hệ thống khác. Một thay đổi ít có khả năng lỗi nhưng có thể gây mất dữ liệu không thể phục hồi vẫn cần được xử lý ưu tiên.

Mỗi rủi ro quan trọng nên có:

1. Mô tả nguyên nhân và thành phần bị ảnh hưởng.
2. Tác động đến người dùng, dữ liệu và hoạt động kinh doanh.
3. Biện pháp phòng ngừa và tín hiệu giám sát.
4. Ngưỡng dừng rollout hoặc điều kiện kích hoạt xử lý sự cố.
5. Người chịu trách nhiệm và phương án khôi phục đã được kiểm chứng.

## 4. Giảm thiểu rủi ro theo vòng đời phát hành

### Trước khi triển khai

- **Xác định phạm vi thay đổi:** liệt kê service, database, queue, storage, network rule, secret và dịch vụ phụ thuộc chịu tác động. Xác định chức năng quan trọng và nhóm người dùng bị ảnh hưởng nếu có sự cố.
- **Kiểm tra tương thích:** bảo đảm phiên bản cũ và mới có thể cùng tồn tại trong thời gian rollout. Kiểm tra tương thích API, schema, định dạng message, cấu hình và giao thức giữa các thành phần.
- **Chuẩn bị dữ liệu:** xem xét kế hoạch migration, dung lượng, thời gian khóa, khả năng chạy lại an toàn và cách đối soát kết quả. Tạo bản sao lưu phù hợp và thực hiện thử nghiệm khôi phục.
- **Kiểm tra bảo mật:** quét artifact và dependency, quản lý secret qua cơ chế phù hợp, giới hạn quyền theo nguyên tắc đặc quyền tối thiểu, rà soát endpoint và quy tắc mạng.
- **Kiểm tra năng lực:** chạy kiểm thử phù hợp với tải dự kiến; đặt giới hạn tài nguyên, connection pool và ngưỡng autoscaling. Ghi lại baseline về độ trễ, tỷ lệ lỗi và mức sử dụng tài nguyên.
- **Chuẩn bị quan sát và khôi phục:** xác định dashboard, cảnh báo, người trực, tiêu chí dừng rollout, phương án rollback hoặc roll-forward và cách thông báo khi có sự cố.

### Trong khi triển khai

- Triển khai theo từng nhóm nhỏ hoặc một phần lưu lượng trước để giới hạn phạm vi ảnh hưởng.
- Chỉ đưa instance mới vào phục vụ khi kiểm tra readiness và các kiểm tra chức năng cần thiết đạt yêu cầu.
- Theo dõi đồng thời chỉ số của ứng dụng, hạ tầng, database, queue và các dịch vụ phụ thuộc.
- So sánh lỗi, độ trễ p95/p99, thông lượng và mức sử dụng tài nguyên với baseline; chú ý xu hướng tăng liên tục thay vì chỉ một mẫu đo.
- Dừng mở rộng rollout khi chạm ngưỡng đã định, khi dữ liệu có dấu hiệu sai lệch hoặc khi phát hiện vấn đề bảo mật.
- Đảm bảo instance cũ được drain đúng cách để yêu cầu đang xử lý có thời gian hoàn tất và kết nối được đóng an toàn.

Các chiến lược rolling, canary và blue-green có thể giảm rủi ro, nhưng không tự động bảo đảm triển khai không gián đoạn. Kết quả còn phụ thuộc vào dung lượng dự phòng, cách kiểm tra sức khỏe, khả năng tương thích giữa các phiên bản và cách chuyển lưu lượng.

### Sau khi triển khai

- Thực hiện smoke test và kiểm tra các luồng nghiệp vụ quan trọng bằng dữ liệu hoặc giao dịch thử phù hợp.
- Đối soát dữ liệu trước và sau migration; kiểm tra bản ghi thiếu, trùng, sai trạng thái và tác vụ còn tồn đọng.
- Xác nhận secret, quyền truy cập, chứng thư, endpoint và chính sách mạng đang ở trạng thái mong muốn.
- Theo dõi SLO, p95/p99, tỷ lệ lỗi, thông lượng, tài nguyên và backlog trong khoảng thời gian đủ để quan sát tải thực tế.
- Kiểm tra log và cảnh báo để phát hiện lỗi chỉ xuất hiện khi có lưu lượng hoặc tác vụ nền.
- Chỉ loại bỏ phiên bản cũ, cột cũ, cấu hình tương thích hoặc tài nguyên tạm sau khi đã xác nhận không còn thành phần nào phụ thuộc.

## 5. Chọn phương án khôi phục phù hợp

**Rollback** đưa ứng dụng hoặc cấu hình về phiên bản trước. Cách này hữu ích khi phiên bản mới gây lỗi và phiên bản cũ vẫn tương thích với trạng thái hiện tại của dữ liệu và hạ tầng.

**Roll-forward** sửa lỗi bằng một phiên bản hoặc thay đổi mới hơn. Phương án này thường phù hợp khi thay đổi dữ liệu đã được áp dụng và không thể đảo ngược an toàn, hoặc khi phiên bản cũ không còn tương thích.

Không nên mặc định rollback ứng dụng sẽ khôi phục toàn bộ hệ thống. Việc triển khai có thể đã thay đổi schema, ghi dữ liệu theo định dạng mới, phát thông điệp vào queue hoặc cập nhật tài nguyên bên ngoài. Trước khi rollback, cần xác định:

- Phiên bản cũ có đọc và ghi được trạng thái dữ liệu hiện tại không?
- Migration có thao tác phá hủy hoặc chuyển đổi dữ liệu không thể đảo ngược không?
- Có cần tạm dừng ghi, xử lý queue hoặc đối soát giao dịch không?
- Nếu phải phục hồi từ backup, dữ liệu phát sinh sau thời điểm backup sẽ được xử lý thế nào?
- Ai quyết định rollback, ai xác minh kết quả và điều kiện nào cho phép mở lại lưu lượng?

Với thay đổi database, một mẫu triển khai an toàn hơn là **expand–migrate–contract**:

1. **Expand:** bổ sung cấu trúc mới theo cách vẫn tương thích với ứng dụng cũ, chẳng hạn thêm cột hoặc bảng mới mà chưa xóa cấu trúc đang dùng.
2. **Migrate:** triển khai ứng dụng có thể làm việc với cả cấu trúc cũ và mới; chuyển đổi dữ liệu theo từng đợt, có thể tiếp tục an toàn và có bước đối soát.
3. **Contract:** sau khi xác nhận mọi instance và tác vụ đã chuyển sang cấu trúc mới, mới loại bỏ cấu trúc cũ trong một lần phát hành riêng.

Cách này tạo khoảng thời gian để các phiên bản cùng tồn tại và giúp việc rollback ứng dụng dễ dự đoán hơn. Tuy vậy, nó vẫn cần kế hoạch xử lý dữ liệu, kiểm tra tải migration và xác nhận tương thích thực tế.

## 6. Ví dụ: thay đổi schema cho dịch vụ đặt hàng

Giả sử dịch vụ đặt hàng chuyển thông tin trạng thái từ cột **status** sang cột **order_state**. Trong lúc rolling deployment, một số instance mới đã chạy nhưng instance cũ vẫn nhận yêu cầu.

Nếu migration xóa **status** ngay khi thêm **order_state**, instance cũ có thể lỗi khi đọc hoặc ghi đơn hàng. Việc rollback image về phiên bản trước cũng không giải quyết được vì cột mà phiên bản cũ cần đã bị xóa. Nếu ứng dụng mới đồng thời ghi dữ liệu theo quy tắc khác, hệ thống còn có thể xuất hiện đơn hàng có trạng thái không nhất quán.

Một trình tự thận trọng hơn:

1. Thêm **order_state** nhưng giữ nguyên **status**, bảo đảm schema mới vẫn hỗ trợ phiên bản ứng dụng cũ.
2. Triển khai phiên bản ứng dụng tương thích với cả hai cột. Quy định rõ cột nào là nguồn dữ liệu chính trong từng giai đoạn và cách đồng bộ.
3. Chuyển đổi các bản ghi cũ theo từng lô nhỏ; ghi nhận tiến độ, lỗi và khả năng chạy lại tác vụ.
4. Đối soát số lượng và trạng thái đơn hàng, kiểm tra luồng tạo, cập nhật, hủy và hoàn tiền.
5. Sau khi mọi instance cũ đã được loại bỏ và dữ liệu đã ổn định, triển khai bước ngừng sử dụng **status**.
6. Chỉ xóa **status** trong một lần phát hành sau, khi đã xác nhận không còn truy vấn, tác vụ hoặc báo cáo phụ thuộc.

Ví dụ này cho thấy kế hoạch phát hành cần bao gồm cả thứ tự thay đổi ứng dụng và dữ liệu. Kiểm tra image mới khởi động thành công là chưa đủ để kết luận lần triển khai an toàn.

## 7. Danh sách kiểm tra trước khi kết thúc phát hành

- [ ] Các chức năng quan trọng hoạt động qua kiểm tra sức khỏe và kiểm tra nghiệp vụ.
- [ ] Lưu lượng đã được chuyển đúng; instance cũ được drain và dừng theo kế hoạch.
- [ ] Không có dấu hiệu mất dữ liệu, dữ liệu trùng hoặc sai lệch sau migration.
- [ ] Bản sao lưu và phương án khôi phục đáp ứng RPO, RTO đã xác định.
- [ ] Secret, quyền truy cập, endpoint và cấu hình mạng đã được xác minh.
- [ ] Độ trễ p95/p99, tỷ lệ lỗi, thông lượng, CPU, bộ nhớ và backlog nằm trong ngưỡng chấp nhận.
- [ ] Cảnh báo, log và dashboard không cho thấy xu hướng bất thường chưa được giải thích.
- [ ] Quyết định tiếp tục, rollback hoặc roll-forward đã được ghi nhận cùng người chịu trách nhiệm.

## Kết luận

Một lần phát hành an toàn cần bảo vệ đồng thời khả năng phục vụ, tính toàn vẹn của dữ liệu, an ninh hệ thống và hiệu năng. Đội triển khai cần dự đoán cách thay đổi ảnh hưởng đến các thành phần đang chạy cùng lúc, đặt tín hiệu quan sát và ngưỡng dừng rõ ràng, rồi xác minh kết quả sau khi chuyển lưu lượng. Khi kế hoạch dữ liệu và phương án khôi phục được chuẩn bị cùng với artifact và cấu hình, sự cố có thể được phát hiện sớm và giới hạn trong phạm vi kiểm soát.
