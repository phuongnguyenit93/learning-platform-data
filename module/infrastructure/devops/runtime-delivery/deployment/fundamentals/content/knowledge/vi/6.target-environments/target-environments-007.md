# Dữ liệu thử nghiệm, dữ liệu nhạy cảm và giới hạn sao chép

Các môi trường development, testing, staging và production thường cần dữ liệu để kiểm tra ứng dụng. Dữ liệu production phản ánh hoạt động thật nên có thể chứa thông tin cá nhân, thông tin thanh toán, dữ liệu kinh doanh hoặc bí mật vận hành. Sao chép nguyên dữ liệu production sang môi trường thử nghiệm có thể làm tăng số người và hệ thống có khả năng truy cập dữ liệu nhạy cảm, đồng thời tạo thêm bản sao khó kiểm soát.

Khi chuẩn bị môi trường đích, nhóm cần xác định dữ liệu nào được phép sử dụng, dữ liệu nào phải được biến đổi, ai được phép sao chép, nơi lưu bản sao và thời hạn phải xóa. **Dữ liệu thử nghiệm** là dữ liệu dùng để kiểm tra hành vi của ứng dụng. **Dữ liệu nhạy cảm** là dữ liệu có thể gây hại cho cá nhân hoặc tổ chức nếu bị truy cập, tiết lộ hoặc sử dụng sai mục đích. **Giới hạn sao chép** là các quy tắc kiểm soát việc tạo, chuyển, lưu, sử dụng và xóa bản sao dữ liệu giữa các môi trường.

## 1. Phân loại dữ liệu trước khi chọn cách sử dụng

Không phải mọi dữ liệu production đều có cùng mức độ nhạy cảm. Trước khi đưa dữ liệu vào một môi trường khác, cần phân loại theo nội dung, mục đích sử dụng và tác động nếu dữ liệu bị lộ hoặc bị thay đổi.

Những nhóm thường gặp gồm:

| Nhóm dữ liệu | Ví dụ | Rủi ro khi sao chép thiếu kiểm soát |
|---|---|---|
| Dữ liệu công khai | Danh mục sản phẩm công khai, tài liệu đã phát hành | Có thể bị dùng sai phiên bản hoặc sai ngữ cảnh, nhưng thường ít rủi ro riêng tư |
| Dữ liệu nội bộ | Quy trình vận hành, báo cáo nội bộ, danh sách tài nguyên | Có thể tiết lộ hoạt động hoặc cấu trúc nội bộ |
| Dữ liệu cá nhân | Họ tên, email, số điện thoại, địa chỉ, mã định danh | Xâm phạm quyền riêng tư, tạo rủi ro lạm dụng hoặc truy cập trái phép |
| Dữ liệu tài chính/nghiệp vụ nhạy cảm | Giao dịch, hóa đơn, số dư, hồ sơ khách hàng | Có thể gây thiệt hại tài chính hoặc lộ bí mật kinh doanh |
| Dữ liệu xác thực và bảo mật | Password hash, token, API key, private key, session cookie | Có thể cho phép truy cập hệ thống hoặc giả mạo danh tính |
| Dữ liệu vận hành | Log, trace, dump bộ nhớ, backup, snapshot | Có thể chứa dữ liệu nhạy cảm gián tiếp hoặc thông tin giúp tấn công hệ thống |

Phân loại cần xét cả dữ liệu trực tiếp và dữ liệu có thể liên kết. Một bảng chứa mã khách hàng có thể không hiển thị tên, nhưng nếu mã đó có thể nối với bảng khác thì vẫn có thể nhận diện cá nhân. Log tưởng như chỉ chứa thông tin kỹ thuật cũng có thể ghi URL, request body, email, token hoặc nội dung lỗi có dữ liệu thật.

Mỗi môi trường nên có nhãn phân loại dữ liệu được phép xử lý và mục đích cụ thể. Ví dụ, môi trường unit test chỉ cần dữ liệu tổng hợp nhỏ; staging có thể cần dữ liệu gần thực tế để kiểm tra tích hợp; production mới được xử lý dữ liệu nghiệp vụ thật theo quyền đã cấp.

## 2. Ưu tiên dữ liệu tổng hợp và dữ liệu giả lập

Dữ liệu tổng hợp (synthetic data) được tạo ra cho kiểm thử mà không sao chép bản ghi thật. Nó có thể được tạo theo schema, quy tắc nghiệp vụ và phân phối thống kê gần với dữ liệu thực tế. Ví dụ, nhóm có thể tạo khách hàng giả, đơn hàng với nhiều trạng thái, giao dịch thành công/thất bại và ngày tháng nằm trong các khoảng cần kiểm thử.

Ưu điểm của dữ liệu tổng hợp:

- Có thể tạo theo đúng trường hợp biên, dữ liệu thiếu, dữ liệu sai định dạng hoặc khối lượng lớn.
- Không cần mang thông tin nhận diện hoặc bí mật production vào môi trường test.
- Dễ tái tạo để kiểm thử lặp lại và so sánh kết quả giữa các lần build.
- Có thể chia sẻ với nhóm phát triển hoặc dùng trong pipeline tự động nếu được thiết kế an toàn.

Tuy nhiên, dữ liệu tổng hợp phải phù hợp với ràng buộc ứng dụng. Ví dụ, mã đơn hàng cần duy nhất; tổng tiền phải khớp với chi tiết dòng hàng; khóa ngoại phải tham chiếu bản ghi tồn tại; ngày thanh toán không thể trước ngày tạo đơn nếu nghiệp vụ không cho phép. Bộ sinh dữ liệu nên kiểm tra schema và các invariant quan trọng, thay vì chỉ tạo chuỗi ngẫu nhiên.

Khi kiểm tra tích hợp với nhà cung cấp, hãy dùng sandbox và bộ dữ liệu thử nghiệm được nhà cung cấp cho phép. Không sử dụng credential live hoặc gửi giao dịch thật chỉ để tạo dữ liệu cho một bài test thông thường.

## 3. Khi cần dữ liệu gần production: giảm thiểu và biến đổi

Một số kiểm thử cần cấu trúc, phân phối hoặc quan hệ dữ liệu gần với production để phát hiện vấn đề về hiệu năng, migration, báo cáo hoặc tương thích. Khi dữ liệu tổng hợp chưa đáp ứng, có thể tạo một bản sao đã được giảm thiểu và biến đổi theo quy trình được phê duyệt.

Các kỹ thuật thường dùng:

- **Data minimization:** chỉ lấy những bảng, cột, bản ghi và khoảng thời gian thực sự cần cho mục tiêu kiểm thử.
- **Masking:** thay giá trị nhạy cảm bằng giá trị khác theo quy tắc, ví dụ thay email bằng địa chỉ thuộc domain dành cho test.
- **Pseudonymization:** thay định danh trực tiếp bằng mã giả, giữ bảng ánh xạ riêng nếu nghiệp vụ cần liên kết nhất quán giữa các bảng.
- **Tokenization:** thay dữ liệu nhạy cảm bằng token không mang ý nghĩa trực tiếp; hệ thống ánh xạ token về giá trị gốc được giữ trong vùng kiểm soát riêng.
- **Generalization:** giảm độ chi tiết, ví dụ thay ngày sinh chính xác bằng nhóm tuổi hoặc thay địa chỉ cụ thể bằng vùng địa lý rộng hơn.
- **Sampling:** chỉ chọn một phần bản ghi phù hợp, có kiểm soát để vẫn giữ các trường hợp cần kiểm tra.
- **Synthetic replacement:** thay toàn bộ hoặc một số trường nhạy cảm bằng dữ liệu tổng hợp nhưng giữ quan hệ và quy tắc nghiệp vụ cần thiết.

Ví dụ, bộ dữ liệu staging có thể giữ cấu trúc đơn hàng, trạng thái thanh toán và quan hệ giữa khách hàng với giao dịch, nhưng thay tên, email, số điện thoại và địa chỉ bằng dữ liệu giả. Nếu kiểm thử hiệu năng, nhóm có thể giữ phân phối số lượng đơn hàng theo ngày nhưng thay nội dung nhận diện.

Masking không tự động đồng nghĩa với ẩn danh hoàn toàn. Nếu một người vẫn có thể được nhận diện bằng cách kết hợp ngày sinh, mã vùng, lịch sử giao dịch hoặc nguồn dữ liệu khác, bản dữ liệu vẫn có thể mang rủi ro riêng tư. Cần đánh giá khả năng tái nhận diện theo bối cảnh sử dụng và hạn chế truy cập phù hợp.

## 4. Bảo vệ dữ liệu nhạy cảm khi tạo và chuyển bản sao

Việc kiểm soát phải bao phủ toàn bộ đường đi của dữ liệu, từ nguồn production đến nơi lưu tạm, công cụ biến đổi và môi trường đích. Nếu chỉ mask sau khi đã tải dump thô về laptop hoặc bucket trung gian, bản sao nhạy cảm vẫn tồn tại ở các điểm trung chuyển.

Một quy trình an toàn nên xem xét:

1. **Phê duyệt nguồn và mục đích:** xác định hệ thống nguồn, người chịu trách nhiệm, mục đích kiểm thử, phạm vi dữ liệu và môi trường nhận.
2. **Giảm thiểu tại nguồn:** lọc cột và bản ghi trước khi xuất nếu có thể, tránh tạo dump toàn bộ rồi mới loại bỏ dữ liệu.
3. **Kênh truyền được bảo vệ:** dùng kết nối mã hóa và danh tính dịch vụ có quyền tối thiểu; không gửi dump qua email, chat hoặc kho lưu trữ công khai.
4. **Vùng trung gian kiểm soát:** giới hạn quyền truy cập, mã hóa dữ liệu lưu trữ và đặt thời hạn xóa cho file tạm.
5. **Biến đổi trước khi mở quyền sử dụng:** thực hiện masking/tokenization trong vùng tin cậy; xác minh không còn trường nhạy cảm ngoài danh sách được phép.
6. **Cấp quyền môi trường đích:** chỉ nhóm và workload cần thiết mới truy cập được dữ liệu đã xử lý.
7. **Ghi nhận và dọn dẹp:** lưu metadata về nguồn, thời điểm, phiên bản quy tắc biến đổi và người phê duyệt; xóa bản thô và bản tạm theo chính sách.

Mã hóa khi truyền và khi lưu giúp giảm nguy cơ đọc trộm, nhưng không thay thế việc giảm thiểu dữ liệu và kiểm soát quyền. Người hoặc workload có quyền giải mã vẫn có thể đọc dữ liệu, vì vậy cần giới hạn quyền và ghi audit.

## 5. Đặt giới hạn sao chép theo môi trường

Mỗi môi trường cần có chính sách rõ về loại dữ liệu được nhận, nguồn nào được phép sao chép, tần suất và thời hạn lưu. Chính sách nên được thể hiện thành rule có thể kiểm tra trong quy trình vận hành hoặc pipeline.

Ví dụ về ranh giới:

| Môi trường | Dữ liệu phù hợp | Giới hạn cần áp dụng |
|---|---|---|
| Development cá nhân | Synthetic data, fixture nhỏ, dữ liệu công khai | Không tải dump production về máy cá nhân; dữ liệu cục bộ có thể được xóa và tạo lại |
| CI/automated test | Fixture có version, synthetic dataset | Dùng dữ liệu xác định để test lặp lại; xóa workspace và artifact tạm sau job |
| Integration test | Synthetic data hoặc sandbox dataset | Cô lập tenant, credential và endpoint; tránh dùng chung dữ liệu giữa các job |
| Staging | Synthetic hoặc bản sao đã giảm thiểu/mask được phê duyệt | Giới hạn tập dữ liệu, người truy cập, thời hạn lưu và mục đích sử dụng |
| Production | Dữ liệu nghiệp vụ thật theo chức năng được cấp quyền | Truy cập theo nhiệm vụ, audit, retention và kiểm soát xuất dữ liệu |

Một chính sách có thể giới hạn:

- Danh sách môi trường được phép nhận bản sao.
- Danh sách bảng, cột và loại bản ghi được phép xuất.
- Số lượng bản ghi hoặc khoảng thời gian tối đa.
- Tần suất refresh và thời điểm được phép thực hiện.
- Nhóm người dùng hoặc workload có quyền truy cập.
- Vị trí lưu trữ, vùng địa lý và yêu cầu mã hóa.
- Thời hạn lưu, điều kiện xóa và cách xác minh xóa.
- Cấm sao chép một số loại dữ liệu như password, token, private key hoặc dữ liệu thanh toán nhạy cảm.

Không nên để quy tắc chỉ tồn tại trong tài liệu hướng dẫn. Có thể mã hóa chúng thành allowlist, schema validation, policy-as-code hoặc quyền ở hệ thống nguồn và đích để thao tác ngoài phạm vi bị từ chối.

## 6. Kiểm soát bản sao của backup, snapshot và log

Bản sao dữ liệu không chỉ đến từ thao tác export database. Backup, snapshot volume, dump bộ nhớ, log, trace, file đính kèm, cache và bản sao phục vụ phân tích đều có thể chứa dữ liệu nhạy cảm.

Những điểm cần kiểm soát:

- **Backup và snapshot:** xác định ai có thể tạo, restore, tải xuống và xóa; không restore backup production nguyên trạng vào staging nếu chưa qua đánh giá và biến đổi.
- **Log và trace:** loại bỏ hoặc mask token, cookie, password, thông tin thanh toán và trường nhận diện không cần thiết; tránh ghi request body toàn phần mặc định.
- **Dump và crash report:** kiểm soát quyền truy cập, mã hóa, retention và quy trình chia sẻ; dump bộ nhớ có thể chứa secret đang nằm trong RAM.
- **File upload và object storage:** kiểm tra bucket/container có public access hay không, quyền chia sẻ và thời hạn của URL ký.
- **Replica và data warehouse:** xác định mục đích, phạm vi người dùng và mức phân loại dữ liệu của từng bản sao; bản sao phân tích vẫn có thể chứa dữ liệu cá nhân.
- **Cache và search index:** xóa hoặc làm mới dữ liệu theo chính sách khi bản ghi nguồn bị xóa hoặc thay đổi quyền truy cập.

Một bản backup được mã hóa vẫn cần quy trình restore an toàn. Sau khi restore, hệ thống có thể tái tạo user, credential, endpoint hoặc token từ thời điểm backup. Vì vậy, cần chạy bước hậu xử lý để vô hiệu hóa credential không phù hợp, đổi endpoint sang sandbox, chặn gửi email/SMS thật và xác nhận quyền truy cập trước khi mở môi trường.

## 7. Quyền truy cập, audit và thời hạn lưu

Quyền truy cập dữ liệu thử nghiệm cần được cấp theo nguyên tắc ít quyền nhất. Không phải mọi lập trình viên đều cần truy cập staging dataset có dữ liệu đã mask; không phải mọi job CI đều cần quyền đọc kho chứa bản sao. Tách danh tính người dùng, service account và workload giúp giới hạn phạm vi ảnh hưởng khi credential bị lộ.

Một chính sách truy cập tốt cần:

- Nhóm hoặc vai trò được phê duyệt cho từng môi trường.
- Quyền đọc, ghi, export, restore và xóa được tách riêng khi phù hợp.
- Quyền truy cập tạm thời có thời hạn và tự hết hiệu lực.
- Audit ghi nhận danh tính, hành động, thời điểm, nguồn và đích của thao tác sao chép.
- Cảnh báo khi có export lớn, truy cập bất thường hoặc tạo bản sao ngoài lịch.
- Quy trình thu hồi quyền khi nhiệm vụ kết thúc hoặc người dùng thay đổi vai trò.

Retention phải được xác định theo mục đích. Một bộ fixture CI có thể chỉ cần tồn tại trong thời gian job; staging snapshot có thể cần giữ qua một chu kỳ kiểm thử; dữ liệu phân tích có thể có lịch lưu riêng. Không nên giữ bản sao vô thời hạn chỉ vì chi phí lưu trữ thấp.

Khi hết thời hạn, cần xóa bản sao ở cả vùng chính và các vị trí tạm hoặc bản sao phụ theo khả năng của nền tảng. Nếu không thể xóa ngay khỏi backup immutable, phải ghi nhận thời điểm hết hạn và bảo đảm dữ liệu không được restore hoặc sử dụng ngoài chính sách; khi restore backup, quy trình cần áp dụng lại yêu cầu xóa đã có hiệu lực.

## 8. Kiểm tra chất lượng sau masking hoặc tạo dữ liệu tổng hợp

Biến đổi dữ liệu có thể làm hỏng quan hệ hoặc khiến bộ dữ liệu không còn đại diện cho trường hợp kiểm thử. Vì vậy, sau khi tạo dataset mới, cần kiểm tra cả tính an toàn và tính hữu ích.

Các kiểm tra nên có:

1. **Schema:** kiểu dữ liệu, trường bắt buộc, độ dài và định dạng vẫn hợp lệ.
2. **Referential integrity:** khóa ngoại và quan hệ giữa các bảng còn nhất quán.
3. **Business invariants:** tổng tiền, trạng thái đơn hàng, ngày tháng và quy tắc nghiệp vụ không mâu thuẫn.
4. **Uniqueness:** email giả, mã khách hàng và ID vẫn đáp ứng ràng buộc duy nhất.
5. **Mask coverage:** các cột nhạy cảm nằm trong danh sách phải biến đổi đã được xử lý hết.
6. **Residual secret scan:** không còn token, private key, password hoặc chuỗi nhận diện nhạy cảm trong file xuất, log và metadata.
7. **Re-identification review:** đánh giá các trường còn lại có thể kết hợp để nhận diện người hoặc tổ chức hay không.
8. **Utility:** bộ dữ liệu vẫn đủ kích thước và phân phối để chạy các bài test dự kiến.

Không nên chỉ xác minh bằng cách tìm một vài chuỗi email hoặc số điện thoại đã biết. Cần kiểm tra theo schema và quy tắc phân loại để phát hiện trường nhạy cảm khác, dữ liệu trong cột tự do hoặc giá trị được nhúng trong log.

## 9. Ví dụ: refresh dữ liệu staging từ production

Giả sử nhóm cần làm mới staging để kiểm thử migration và báo cáo. Quy trình có thể gồm:

```mermaid
flowchart TD
    A[Phê duyệt mục đích và phạm vi] --> B[Chọn bảng/cột cần thiết]
    B --> C[Export trong vùng tin cậy]
    C --> D[Mask hoặc synthetic replacement]
    D --> E[Validate schema và quan hệ]
    E --> F{Kiểm tra an toàn đạt?}
    F -->|Không| G[Chặn import và xử lý dữ liệu]
    F -->|Có| H[Import vào staging cô lập]
    H --> I[Đổi endpoint và vô hiệu hóa credential]
    I --> J[Kiểm tra quyền, log và smoke test]
    J --> K[Audit và đặt thời hạn xóa]
```

Một lần refresh có thể ghi metadata như sau:

| Trường theo dõi | Giá trị minh họa |
|---|---|
| Mục đích | Kiểm thử migration phiên bản schema mới |
| Nguồn | Production database, tập bảng được phê duyệt |
| Đích | Staging isolated environment |
| Phương pháp | Giảm thiểu cột, mask định danh, thay credential |
| Quy tắc biến đổi | `staging-mask-v4` |
| Người/phê duyệt | Data owner và người vận hành được ủy quyền |
| Kiểm tra | Schema, quan hệ, mask coverage, secret scan |
| Hạn sử dụng | Theo thời hạn của đợt kiểm thử đã duyệt |

Sau import, staging phải dùng endpoint sandbox hoặc dependency phù hợp, tắt các tác động bên ngoài không được phép và chỉ cấp quyền cho nhóm kiểm thử. Bản dump thô và file trung gian cần được xóa theo quy trình, còn metadata audit lưu thông tin cần thiết mà không chứa giá trị dữ liệu nhạy cảm.

## 10. Những sai lầm thường gặp

- **Sao chép toàn bộ production vì tiện:** tạo nhiều bản dữ liệu nhạy cảm và mở rộng số người có thể truy cập.
- **Chỉ xóa tên và email:** các tổ hợp ngày sinh, địa chỉ, mã giao dịch hoặc trường tự do vẫn có thể nhận diện cá nhân.
- **Mask sau khi tải dump về máy cá nhân:** bản thô đã tồn tại ở thiết bị và có thể được đồng bộ hoặc backup ngoài kiểm soát.
- **Coi staging là môi trường không nhạy cảm:** staging có thể chứa dữ liệu gần thực tế, credential tích hợp và log có thông tin nội bộ.
- **Restore backup rồi mở ngay cho người dùng:** backup có thể chứa credential, endpoint, user và cấu hình cũ cần được xử lý trước.
- **Bỏ qua log, trace và file tạm:** dữ liệu nhạy cảm có thể tồn tại ngoài database chính.
- **Giữ bản sao không có thời hạn:** dataset cũ tiếp tục tạo rủi ro dù mục đích kiểm thử đã kết thúc.
- **Không kiểm tra dữ liệu sau biến đổi:** masking có thể phá khóa ngoại, tính duy nhất hoặc quy tắc nghiệp vụ.
- **Dùng chung quyền truy cập cho mọi môi trường:** sự cố ở một môi trường có thể mở đường tới dữ liệu của môi trường khác.

Trước khi sao chép dữ liệu, hãy xác định mục đích, phân loại, phạm vi tối thiểu, phương pháp biến đổi, người có quyền, vị trí lưu và thời hạn xóa. Chỉ mở môi trường sau khi đã xác minh dữ liệu đáp ứng cả yêu cầu an toàn lẫn chất lượng kiểm thử. Cách tiếp cận này giúp staging và các môi trường thử nghiệm đủ hữu ích cho việc xác minh phát hành mà không tạo thêm bản sao dữ liệu production ngoài tầm kiểm soát.
