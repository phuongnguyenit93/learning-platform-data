# Giám sát lỗi xác thực, độ trễ bắt tay và sự kiện vòng đời chứng chỉ

Trong hệ thống sử dụng chứng chỉ số, kết nối có thể thất bại vì nhiều nguyên nhân: chứng chỉ hết hạn, đường dẫn không xây dựng được, tên không khớp, CA không được tin cậy, trạng thái thu hồi không hợp lệ, lỗi chứng minh quyền sở hữu khóa hoặc lỗi thương lượng TLS. Ngay cả khi xác thực thành công, thời gian bắt tay tăng cao cũng có thể làm giảm khả năng đáp ứng của dịch vụ. Các sự kiện cấp phát, gia hạn, xoay vòng, thu hồi và thay đổi trust bundle còn ảnh hưởng đến nhiều kết nối trong tương lai.

Vận hành an toàn cần quan sát đồng thời ba nhóm tín hiệu:

- **Lỗi xác thực:** cho biết peer nào không vượt qua kiểm tra và bước nào thất bại.
- **Độ trễ bắt tay:** cho biết việc thiết lập kênh bảo mật có chậm bất thường hay không và thời gian bị tiêu tốn ở đâu.
- **Sự kiện vòng đời chứng chỉ:** cho biết thông tin xác thực và miền tin cậy đang thay đổi ra sao, có nguy cơ hết hạn hoặc gián đoạn hay không.

Các tín hiệu cần được liên kết với nhau. Một đợt gia hạn thất bại có thể dẫn đến chứng chỉ hết hạn; sau đó tỷ lệ bắt tay thất bại tăng. Một trust bundle được cập nhật không đồng bộ có thể làm một nhóm dịch vụ đột ngột từ chối chứng chỉ hợp lệ. Nếu chỉ nhìn số lỗi TLS tổng thể, người vận hành khó xác định nguyên nhân gốc.

Bài học này trình bày cách thiết kế telemetry, phân loại lỗi xác thực, đo độ trễ bắt tay, giám sát vòng đời chứng chỉ, đặt cảnh báo và xử lý sự cố. Nội dung thuộc phạm vi bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Mục tiêu giám sát

Giám sát không chỉ nhằm đếm số kết nối thành công hoặc thất bại. Một hệ thống tốt cần trả lời được:

1. Tỷ lệ xác thực thành công có ổn định không?
2. Lỗi tập trung ở một dịch vụ, một CA, một nhóm chứng chỉ hay một khu vực không?
3. Bước nào trong quá trình bắt tay gây ra độ trễ?
4. Chứng chỉ nào sắp hết hạn, gia hạn thất bại hoặc đã bị thu hồi?
5. Trust bundle và cấu hình xác minh có được phân phối nhất quán không?
6. Sự kiện nào có thể giải thích thay đổi trong tỷ lệ lỗi hoặc độ trễ?
7. Có dấu hiệu bất thường như nhiều lần thử bằng chứng chỉ không hợp lệ, thay đổi CA ngoài kế hoạch hoặc lỗi xác minh tăng đột biến không?

Giám sát cần phục vụ cả độ tin cậy và bảo mật. Một cảnh báo quá rộng có thể gây nhiễu; một cảnh báo chỉ nhìn vào tính sẵn sàng có thể bỏ qua dấu hiệu tấn công. Cần phân biệt lỗi vận hành, lỗi cấu hình, hết hạn theo vòng đời và hành vi đáng ngờ.

### Các chỉ số kết quả

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Tính sẵn sàng | Tỷ lệ bắt tay thành công | Đo khả năng thiết lập kết nối được xác thực |
| Độ tin cậy | Số lỗi xác thực theo nguyên nhân | Phát hiện nhóm kiểm tra đang thất bại |
| Hiệu năng | p50, p95, p99 handshake duration | Theo dõi phân phối thời gian bắt tay |
| Vòng đời | Số chứng chỉ sắp hết hạn | Phát hiện nguy cơ gián đoạn sắp tới |
| Gia hạn | Tỷ lệ renew thành công và số lần retry | Phát hiện vấn đề ở hệ thống cấp phát |
| Thu hồi | Độ trễ phân phối trạng thái thu hồi | Đánh giá thời gian áp dụng thay đổi bảo mật |
| Trust | Phiên bản trust bundle trên từng điểm xác minh | Phát hiện cấu hình không đồng nhất |
| Điều tra | Tỷ lệ sự kiện có correlation ID và nguyên nhân | Đánh giá khả năng truy vết |

Không nên chỉ dùng một chỉ số tổng hợp. Tỷ lệ thành công có thể vẫn cao trong khi một nhóm khách hàng hoặc một trust domain bị lỗi hoàn toàn.

## 2. Xác định ranh giới các bước cần quan sát

Quá trình xác thực bằng chứng chỉ thường đi qua nhiều bước. Mỗi bước nên có sự kiện hoặc kết quả quan sát riêng để có thể khoanh vùng.

~~~text
Yêu cầu kết nối
      |
      v
Thương lượng TLS và tham số
      |
      v
Nhận chứng chỉ peer
      |
      v
Phân tích chứng chỉ
      |
      v
Xây dựng và xác minh đường dẫn
      |
      v
Kiểm tra thời hạn, trạng thái,
Key Usage / EKU và chính sách
      |
      v
Xác minh danh tính và tên đích
      |
      v
Xác minh bằng chứng sở hữu khóa
      |
      v
Hoàn tất bắt tay
      |
      v
Ánh xạ principal và phân quyền
~~~

Thứ tự chi tiết có thể khác nhau theo phiên bản TLS và cách triển khai. Một số kiểm tra diễn ra trong thư viện TLS; một số khác do ứng dụng hoặc proxy thực hiện. Khi thiết kế telemetry, hãy ghi rõ thành phần chịu trách nhiệm và ranh giới đo của từng bước.

Ví dụ, TLS handshake có thể hoàn tất nhưng bước ánh xạ principal hoặc phân quyền ở tầng ứng dụng thất bại. Nếu hệ thống gộp cả hai thành một metric `tls_handshake_failure`, người vận hành có thể chẩn đoán sai.

### Tách kết quả TLS khỏi quyết định ứng dụng

| Kết quả | Phân loại |
|---|---|
| Không xây dựng được certification path | Xác minh chứng chỉ |
| SAN không khớp hostname đích | Xác minh danh tính peer |
| Chữ ký CertificateVerify không hợp lệ | Xác thực bằng chứng sở hữu khóa |
| TLS Finished không hợp lệ | Toàn vẹn bắt tay hoặc bí mật phiên |
| Chứng chỉ hợp lệ nhưng không ánh xạ được principal | Ánh xạ danh tính |
| Principal hợp lệ nhưng bị policy từ chối | Phân quyền |
| TLS thành công nhưng ứng dụng không phản hồi | Tầng ứng dụng hoặc mạng sau bắt tay |

Tách các nhóm này giúp cảnh báo đến đúng nhóm vận hành và tránh thay đổi trust policy để khắc phục lỗi thuộc phân quyền.

## 3. Phân loại lỗi xác thực chứng chỉ

Không nên chỉ ghi nhận một kết quả chung như `authentication_failed`. Hãy chuẩn hóa nguyên nhân theo các nhóm ổn định, đồng thời giữ mã lỗi gốc của thư viện hoặc giao thức khi có thể.

| Nhóm lỗi | Ví dụ | Nguyên nhân thường gặp |
|---|---|---|
| Không tin cậy CA | unknown CA, untrusted issuer | Thiếu trust anchor, CA không được phép hoặc bundle sai |
| Đường dẫn không hợp lệ | path building failed, invalid CA constraints | Thiếu intermediate, chữ ký sai, Basic Constraints hoặc Name Constraints không đạt |
| Chứng chỉ hết hạn | expired, not yet valid | Gia hạn trễ hoặc đồng hồ sai |
| Bị thu hồi | revoked | Chứng chỉ hoặc CA bị thu hồi |
| Sai danh tính | hostname mismatch, SAN mismatch | Chứng chỉ không đại diện cho tên hoặc principal dự kiến |
| Sai mục đích | EKU/Key Usage mismatch | Dùng chứng chỉ sai vai trò |
| Thuật toán không phù hợp | unsupported signature/key algorithm | Chính sách thuật toán hoặc khả năng tương thích |
| Bằng chứng sở hữu khóa thất bại | CertificateVerify/signature failure | Sai khóa, lỗi ký, dữ liệu transcript không khớp hoặc can thiệp |
| Lỗi định dạng | malformed certificate | Dữ liệu hỏng hoặc không tuân thủ định dạng |
| Trạng thái không xác định | revocation status unavailable | Không truy cập được nguồn trạng thái hoặc cache không đủ |
| Ánh xạ danh tính | principal not found, ambiguous identity | Registry thiếu, namespace sai hoặc nhiều SAN xung đột |
| Phân quyền | authorization denied | Principal không có quyền thực hiện hành động |

Mã alert TLS hoặc thông báo từ thư viện có thể khác nhau theo phiên bản và triển khai. Nên ánh xạ chúng vào taxonomy nội bộ nhưng vẫn lưu trường mã gốc để điều tra sâu.

### Phân biệt lỗi cấu hình và lỗi đáng ngờ

Một lỗi đơn lẻ do chứng chỉ hết hạn có thể là lỗi vận hành. Một đợt tăng đột biến kết nối sử dụng chứng chỉ không thuộc CA được tin cậy, nhiều tên máy chủ giả mạo hoặc nhiều lần thử bằng chứng chỉ bị thu hồi có thể cần điều tra bảo mật.

Không kết luận tấn công chỉ từ một mã lỗi. Hãy kết hợp tần suất, nguồn kết nối, principal dự kiến, lịch thay đổi và các sự kiện liên quan.

## 4. Thiết kế sự kiện xác thực

Một sự kiện xác thực hữu ích cần đủ thông tin để truy vết, nhưng không được làm lộ bí mật hoặc thu thập dữ liệu nhận diện quá mức.

Các trường gợi ý:

| Trường | Mục đích |
|---|---|
| Timestamp có múi giờ hoặc chuẩn UTC | Sắp xếp sự kiện giữa nhiều hệ thống |
| Event ID | Nhận diện duy nhất một sự kiện |
| Correlation/trace ID | Liên kết các bước trong cùng kết nối |
| Service/source/destination | Xác định hai đầu và thành phần xử lý |
| Trust domain hoặc trust store ID | Xác định phạm vi tin cậy |
| Certificate fingerprint hoặc serial reference | Nhận diện bản chứng chỉ cụ thể |
| Issuer/CA reference | Xác định nguồn cấp đã xác minh |
| SAN type hoặc principal reference | Biết loại danh tính được kiểm tra |
| TLS version và cipher suite | Hỗ trợ phân tích tương thích |
| Validation stage | Xác định bước thất bại |
| Result và normalized reason | Phân loại kết quả |
| Raw error code | Giữ bằng chứng kỹ thuật gốc |
| Trust bundle version | Liên kết lỗi với cấu hình tin cậy |
| Duration | Đo thời gian của bước hoặc toàn bộ bắt tay |

Không nhất thiết ghi toàn bộ Subject, SAN, chứng chỉ DER hoặc địa chỉ người dùng vào mọi log. Có thể dùng fingerprint, mã tham chiếu principal hoặc giá trị đã che bớt để giảm dữ liệu nhạy cảm. Quyền tra cứu chi tiết nên được giới hạn cho người có nhiệm vụ.

### Trường nên tránh ghi

- Private key hoặc dữ liệu bí mật được dùng để truy cập khóa.
- Session secret, traffic key hoặc nội dung Finished key.
- Mã xác thực, token hoặc thông tin đăng nhập không cần thiết.
- Toàn bộ dữ liệu handshake thô trong log phổ thông.
- Dữ liệu cá nhân đầy đủ khi mã tham chiếu đủ cho vận hành.

Nếu cần thu thập packet capture hoặc handshake trace để điều tra, hãy dùng quy trình có phê duyệt, giới hạn thời gian và vùng lưu trữ bảo vệ riêng.

## 5. Đo độ trễ bắt tay TLS

Độ trễ bắt tay là thời gian từ lúc bắt đầu một kết nối TLS đến lúc phiên sẵn sàng cho dữ liệu ứng dụng, theo ranh giới đo đã xác định. Cần ghi rõ phép đo bao gồm thời gian thiết lập TCP/QUIC hay chỉ riêng TLS handshake.

Một số thành phần thời gian có thể bao gồm:

- Độ trễ mạng và round trip time.
- Thương lượng phiên bản TLS, cipher suite và key exchange.
- Trao đổi chứng chỉ và kích thước chuỗi chứng chỉ.
- Xây dựng certification path và xác minh chữ ký.
- Truy vấn trạng thái thu hồi nếu triển khai thực hiện trực tuyến.
- Thao tác khóa trong HSM hoặc dịch vụ ký từ xa.
- Xử lý CertificateVerify và Finished.
- Chi phí proxy, gateway hoặc policy hook nằm trong ranh giới đo.

Không phải mọi triển khai đều thực hiện các bước trên theo cùng cách. Ví dụ, trạng thái thu hồi có thể được lấy từ cache hoặc nguồn trực tuyến; TLS resumption có thể rút ngắn quá trình và không gửi lại đầy đủ chuỗi chứng chỉ như một full handshake.

### Đặt mốc thời gian

Một mô hình đo có thể ghi:

~~~text
t0: bắt đầu yêu cầu kết nối
t1: hoàn tất kết nối mạng nền (nếu đo riêng)
t2: bắt đầu TLS handshake
t3: nhận đủ dữ liệu chứng chỉ cần thiết
t4: hoàn tất xác minh chứng chỉ
t5: hoàn tất TLS handshake
t6: ứng dụng sẵn sàng xử lý yêu cầu

TLS duration       = t5 - t2
Validation duration= t4 - t3  (nếu đo được)
End-to-ready       = t6 - t0
~~~

Đây là ví dụ về ranh giới đo, không phải thứ tự bắt buộc của mọi triển khai. Nếu thư viện TLS không cung cấp mốc bên trong, chỉ đo được thời gian tổng; đừng suy diễn thời gian từng bước từ một số tổng duy nhất.

### Đo full handshake và resumed handshake riêng

Full handshake và resumed handshake có đặc điểm khác nhau. Gộp chúng vào một histogram có thể làm thay đổi phân phối khi tỷ lệ session resumption biến động.

Nên gắn loại bắt tay:

- Full handshake.
- Resumed handshake hoặc PSK-based resumption nếu có.
- Handshake có xác thực client certificate.
- Handshake không yêu cầu client certificate.

Khi so sánh hiệu năng, hãy phân tầng theo loại kết nối, phiên bản TLS, khu vực, dịch vụ và nhóm peer. Điều này giúp tránh kết luận sai khi lưu lượng thay đổi thành phần.

## 6. Histogram, percentile và baseline

Trung bình (mean) có thể che giấu một nhóm kết nối rất chậm. Với độ trễ bắt tay, nên theo dõi histogram và các percentile:

- **p50:** trải nghiệm điển hình ở giữa phân phối.
- **p95:** thời gian mà phần lớn kết nối hoàn thành trong ngưỡng này.
- **p99:** giúp phát hiện đuôi phân phối chậm và sự cố ảnh hưởng một nhóm nhỏ.

Theo dõi thêm:

- Số lần bắt tay mỗi giây.
- Tỷ lệ full/resumed handshake.
- Tỷ lệ timeout và retry.
- Số lần xác minh chứng chỉ thất bại.
- Thời gian xác minh đường dẫn nếu có instrument.
- Thời gian gọi nguồn trạng thái thu hồi nếu có.
- Tỷ lệ lỗi theo phiên bản TLS, cipher suite và loại chứng chỉ.

### Baseline cần tính theo tải và bối cảnh

Một ngưỡng cố định có thể không phù hợp cho mọi dịch vụ. Kết nối nội bộ cùng vùng thường có đặc điểm khác kết nối qua mạng diện rộng hoặc qua gateway đối tác.

Hãy xây dựng baseline theo:

- Dịch vụ và loại workload.
- Khu vực hoặc vùng mạng.
- Full handshake/resumption.
- Có hoặc không có client authentication.
- Thời điểm tải cao và thấp.
- Phiên bản TLS và nhóm thuật toán.

So sánh với baseline lịch sử và SLO. Khi thay đổi CA, trust bundle hoặc chính sách xác minh, cần ghi lại thời điểm triển khai để giải thích biến động.

## 7. Theo dõi sự kiện vòng đời chứng chỉ

Vòng đời chứng chỉ tạo ra chuỗi sự kiện có liên hệ. Hệ thống nên quan sát từ yêu cầu cấp phát đến khi chứng chỉ hết hạn hoặc bị thu hồi.

~~~text
Đăng ký / Enrollment
        |
        v
Yêu cầu cấp chứng chỉ
        |
        v
Phê duyệt và phát hành
        |
        v
Phân phối / cài đặt
        |
        v
Đang hoạt động
   |       |        |
   |       |        +----> Thu hồi
   |       |
   |       +-------------> Gia hạn / cấp lại
   |
   +---------------------> Hết hạn
                              |
                              v
                         Ngừng sử dụng
~~~

Các sự kiện nên được ghi nhận:

| Sự kiện | Trường thông tin cần có |
|---|---|
| Enrollment requested | Chủ thể yêu cầu, profile, thời điểm |
| Enrollment approved/denied | Người hoặc quy trình phê duyệt, lý do |
| Certificate issued | Serial, fingerprint, issuer, principal reference, validity |
| Certificate delivered/installed | Đích phân phối, phiên bản, kết quả |
| Renewal started/succeeded/failed | Chứng chỉ cũ/mới, số lần thử, lỗi |
| Key rotated | Tham chiếu khóa cũ/mới, kết quả thay thế |
| Certificate revoked | Lý do, thời điểm hiệu lực, người phê duyệt |
| Trust bundle updated | Phiên bản cũ/mới, CA thêm/xóa, phạm vi triển khai |
| Certificate expired | Serial/fingerprint, chủ sở hữu, dịch vụ liên quan |
| Certificate retired | Lý do ngừng sử dụng và trạng thái dọn dẹp |

Sự kiện cần có cùng một định danh tham chiếu cho chứng chỉ cụ thể, để có thể nối lần phát hành, cài đặt, sử dụng, gia hạn và thu hồi.

## 8. Giám sát chứng chỉ sắp hết hạn

Một chứng chỉ hết hạn có thể làm kết nối thất bại hàng loạt nếu nhiều workload dùng chung một đợt cấp phát. Chỉ cảnh báo đúng ngày hết hạn là quá muộn cho vận hành.

Nên theo dõi thời gian còn lại theo nhiều cửa sổ:

- Cửa sổ sớm để chủ sở hữu lên kế hoạch.
- Cửa sổ hành động để kiểm tra quy trình gia hạn.
- Cửa sổ khẩn cấp khi chứng chỉ sắp hết hạn nhưng chưa có bản thay thế.

Không nên dùng một số ngày cố định cho mọi loại chứng chỉ. Chứng chỉ ngắn hạn của workload cần cảnh báo theo tỷ lệ vòng đời và khả năng gia hạn; chứng chỉ CA hoặc trust anchor có vòng đời dài hơn nhưng thay đổi có phạm vi ảnh hưởng rộng.

### Chỉ số vòng đời

| Chỉ số | Cách hiểu |
|---|---|
| Certificates expiring soon | Số chứng chỉ sắp hết hạn trong cửa sổ đã chọn |
| Earliest expiry | Thời điểm hết hạn gần nhất theo dịch vụ hoặc trust domain |
| Renewal success rate | Tỷ lệ yêu cầu gia hạn thành công |
| Renewal lead time | Thời gian từ lúc bắt đầu gia hạn đến khi chứng chỉ mới sẵn sàng |
| Renewal retry count | Số lần thử lại trước khi thành công hoặc thất bại |
| Expired certificates in use | Số trường hợp dịch vụ vẫn tham chiếu chứng chỉ hết hạn |
| Unused issued certificates | Chứng chỉ đã cấp nhưng chưa được cài hoặc sử dụng |

Một chứng chỉ đã hết hạn nhưng không còn được dùng khác với chứng chỉ đang phục vụ lưu lượng. Cần kết hợp inventory với telemetry kết nối để ưu tiên xử lý.

## 9. Giám sát gia hạn và xoay vòng khóa

Gia hạn thành công ở CA chưa chắc đồng nghĩa chứng chỉ mới đã được phân phối và sử dụng. Cần theo dõi toàn bộ chuỗi:

1. Workload bắt đầu yêu cầu gia hạn.
2. Dịch vụ cấp phát xác minh quyền yêu cầu.
3. CA phát hành chứng chỉ mới.
4. Chứng chỉ và trust chain được phân phối.
5. Workload nạp cấu hình mới.
6. Kết nối mới sử dụng chứng chỉ mới.
7. Chứng chỉ cũ được ngừng sử dụng hoặc thu hồi theo chính sách.

Nếu chỉ đo số lượng chứng chỉ được phát hành, có thể bỏ sót lỗi ở bước phân phối hoặc nạp lại cấu hình.

### Phát hiện gia hạn bất thường

Cảnh báo khi:

- Tỷ lệ gia hạn thành công giảm so với baseline.
- Một nhóm lớn workload cùng retry.
- Chứng chỉ mới được phát hành nhưng không xuất hiện trong telemetry sử dụng.
- Chứng chỉ cũ sắp hết hạn trong khi chưa có chứng chỉ thay thế hoạt động.
- Khóa mới được tạo nhưng thao tác ký hoặc nạp khóa thất bại.
- Một workload liên tục yêu cầu danh tính hoặc SAN ngoài profile.

Khi xoay vòng khóa, cần phân biệt thay chứng chỉ với thay cặp khóa. Gia hạn có thể giữ nguyên public key trong một số quy trình; xoay vòng khóa tạo key pair mới. Telemetry nên ghi rõ loại thay đổi để đánh giá việc bảo vệ khóa.

## 10. Theo dõi thu hồi và trạng thái chứng chỉ

Thu hồi là thay đổi bảo mật có thể cần áp dụng trước thời điểm hết hạn. Tùy hệ thống, trạng thái có thể được kiểm tra qua CRL, OCSP, danh sách thu hồi riêng hoặc một cơ chế phân phối trạng thái khác.

Các chỉ số quan trọng:

- Số chứng chỉ bị thu hồi theo CA, lý do và thời điểm.
- Độ trễ từ lúc phê duyệt thu hồi đến lúc trạng thái được công bố.
- Độ trễ từ lúc công bố đến lúc các điểm xác minh nhận được.
- Tỷ lệ truy vấn trạng thái thất bại.
- Số điểm xác minh đang dùng bản CRL hoặc trust data cũ.
- Số lần chứng chỉ đã thu hồi vẫn xuất hiện trong kết nối.

### Không đồng nhất “không kiểm tra được” với “hợp lệ”

Nếu không truy cập được OCSP responder hoặc nguồn trạng thái, hệ thống có thể không xác định được chứng chỉ còn hợp lệ hay không. Cách xử lý phụ thuộc chính sách rủi ro, loại dịch vụ và cơ chế dự phòng.

Chính sách cần xác định rõ:

- Có cho phép dùng trạng thái cache không và cache tối đa bao lâu?
- Khi nguồn trạng thái không sẵn sàng, dịch vụ fail-closed hay có ngoại lệ giới hạn?
- Ngoại lệ áp dụng cho nhóm kết nối nào và trong bao lâu?
- Cách ghi log, cảnh báo và phê duyệt ngoại lệ?
- Khi nguồn trạng thái phục hồi, có cần đánh giá lại các kết nối hoặc phiên đã được chấp nhận không?

Không nên tự động coi trạng thái không xác định là hợp lệ vô thời hạn. Cũng không nên bật chế độ fail-open rộng mà không hiểu tác động tới bảo mật và tính sẵn sàng.

## 11. Giám sát trust bundle và thay đổi CA

Trust bundle xác định các CA hoặc trust anchor được chấp nhận. Một thay đổi trust bundle có thể ảnh hưởng đồng thời nhiều dịch vụ, do đó cần được quản lý như một sự kiện triển khai quan trọng.

Telemetry nên ghi:

- ID hoặc phiên bản bundle.
- Thời điểm tạo, phê duyệt và phân phối.
- CA được thêm, thay thế hoặc loại bỏ.
- Lý do thay đổi và chủ sở hữu.
- Phạm vi dịch vụ/tenant nhận bundle.
- Tỷ lệ điểm xác minh đã cập nhật.
- Kết quả kiểm tra kết nối sau triển khai.

### Phát hiện phân phối không đồng bộ

Nếu một số máy chủ đã nhận CA mới còn một số máy chủ vẫn dùng bundle cũ, kết quả xác thực có thể khác nhau tùy điểm kết nối. Người dùng có thể thấy lỗi chập chờn hoặc chỉ một phần lưu lượng thất bại.

Nên có báo cáo coverage theo từng phiên bản bundle. Trước khi loại bỏ CA cũ, cần xác nhận các peer hợp lệ đã chuyển sang chuỗi mới và các điểm xác minh cần thiết đã nhận cấu hình.

Khi CA bị xâm phạm, ưu tiên loại bỏ trust anchor bị ảnh hưởng theo quy trình ứng phó sự cố. Việc này có thể gây gián đoạn, vì vậy cần phối hợp giữa nhóm PKI, vận hành dịch vụ và chủ sở hữu workload.

## 12. Tương quan lỗi, độ trễ và sự kiện vòng đời

Một sự cố thường thể hiện qua nhiều tín hiệu. Hãy liên kết các sự kiện theo thời gian, dịch vụ, CA, trust domain, chứng chỉ và phiên bản cấu hình.

Ví dụ:

| Quan sát | Sự kiện liên quan có thể giải thích |
|---|---|
| Lỗi unknown CA tăng sau triển khai | Một nhóm điểm xác minh chưa nhận trust bundle mới |
| Lỗi certificate expired tăng vào đầu giờ | Job gia hạn không chạy hoặc chứng chỉ thay thế chưa được nạp |
| p99 handshake tăng nhưng p50 ổn định | Một nhóm kết nối phải truy vấn trạng thái trực tuyến hoặc dùng đường dẫn dài |
| Lỗi SAN mismatch chỉ ở một dịch vụ | Tên đích thay đổi hoặc chứng chỉ được cấp sai SAN |
| Lỗi client authentication tăng sau đổi profile | EKU, Key Usage hoặc yêu cầu principal không còn khớp |
| Nhiều lỗi revoked từ một nguồn | Có thể là client dùng thông tin cũ hoặc hoạt động thử lại đáng ngờ |
| Lỗi tăng cùng lúc với CA rotation | Trust bundle hoặc chuỗi intermediate có thể chưa đồng bộ |

Không giả định sự kiện xảy ra trước là nguyên nhân. Hãy so sánh phạm vi ảnh hưởng, mốc triển khai và kết quả kiểm tra độc lập.

### Correlation theo nhiều chiều

Nên có khả năng lọc hoặc tổng hợp theo:

- Dịch vụ nguồn và đích.
- Trust domain, CA và phiên bản trust bundle.
- Serial/fingerprint tham chiếu.
- Loại chứng chỉ và mục đích xác thực.
- Phiên bản TLS và loại handshake.
- Khu vực hoặc vùng mạng.
- Validation stage và normalized error.
- Chủ sở hữu dịch vụ và môi trường.

Giữ cardinality của metric ở mức hợp lý. Không đưa fingerprint, serial, principal tùy ý hoặc địa chỉ IP làm label metric có số lượng giá trị không giới hạn; những dữ liệu đó phù hợp hơn trong log hoặc trace có kiểm soát.

## 13. Cảnh báo và mức độ ưu tiên

Cảnh báo nên gắn với tác động và hành động cụ thể. Một ngưỡng duy nhất cho toàn hệ thống thường tạo quá nhiều cảnh báo hoặc bỏ sót sự cố nhỏ nhưng nghiêm trọng.

| Mức độ | Ví dụ điều kiện | Hành động |
|---|---|---|
| Thông tin | Có chứng chỉ mới được phát hành hoặc trust bundle được cập nhật | Ghi nhận và kiểm tra triển khai |
| Cảnh báo sớm | Chứng chỉ quan trọng sắp hết hạn; gia hạn retry tăng | Liên hệ chủ sở hữu và kiểm tra quy trình |
| Cao | Tỷ lệ xác thực thất bại tăng rõ rệt ở một dịch vụ | Khoanh vùng theo nguyên nhân và phiên bản cấu hình |
| Nghiêm trọng | CA bị nghi ngờ xâm phạm, nhiều chứng chỉ bị thu hồi vẫn được chấp nhận | Kích hoạt quy trình ứng phó sự cố |
| Nghiêm trọng | Toàn bộ dịch vụ không thể thiết lập mTLS | Khôi phục dịch vụ và trust path theo runbook |

### Nguyên tắc đặt ngưỡng

- Dùng SLO và baseline thực tế thay vì chọn con số tùy ý.
- Xét cả tỷ lệ và số lượng tuyệt đối; một tỷ lệ cao trên lưu lượng rất thấp có thể gây nhiễu.
- Dùng cửa sổ thời gian và điều kiện duy trì để tránh cảnh báo do một đột biến ngắn.
- Phân tầng theo dịch vụ, môi trường và loại handshake.
- Cảnh báo theo thời gian còn lại của chứng chỉ và thời gian cần để khắc phục.
- Gắn cảnh báo với người hoặc nhóm chịu trách nhiệm.
- Có cơ chế đóng cảnh báo khi trạng thái được khôi phục và xác minh.

## 14. Dashboard vận hành

Một dashboard có thể chia thành các khu vực:

**Tổng quan xác thực**

- Số handshake thành công/thất bại.
- Tỷ lệ lỗi theo nguyên nhân.
- Top dịch vụ có lỗi tăng.
- Tỷ lệ full handshake và resumed handshake.

**Hiệu năng**

- p50/p95/p99 TLS handshake duration.
- Timeout và retry.
- Thời gian xác minh chứng chỉ nếu có instrument.
- So sánh theo vùng và loại peer.

**Vòng đời**

- Chứng chỉ sắp hết hạn theo chủ sở hữu.
- Gia hạn thành công/thất bại.
- Chứng chỉ mới chưa được cài hoặc sử dụng.
- Sự kiện thu hồi và trạng thái phân phối.

**Trust và thay đổi**

- Phiên bản trust bundle đang chạy.
- Coverage cập nhật CA.
- Lỗi xác minh theo issuer và trust domain.
- Sự kiện triển khai, thay đổi profile và chính sách.

Dashboard nên có đường dẫn từ chỉ số tổng hợp tới log/trace có kiểm soát. Người vận hành cần chuyển từ “tỷ lệ lỗi tăng” đến “bước xác minh nào, dịch vụ nào, bundle nào và chứng chỉ nào” mà không phải tìm thủ công trên nhiều hệ thống.

## 15. Runbook: lỗi xác thực tăng đột biến

Khi tỷ lệ lỗi xác thực tăng:

1. Xác định thời điểm bắt đầu và phạm vi dịch vụ bị ảnh hưởng.
2. Phân nhóm lỗi theo normalized reason và validation stage.
3. So sánh với sự kiện thay đổi gần thời điểm đó: cấp phát, gia hạn, thu hồi, CA rotation, trust bundle hoặc policy.
4. Kiểm tra lỗi tập trung theo issuer, trust domain, loại chứng chỉ hay khu vực.
5. Chọn một mẫu kết nối đại diện và kiểm tra đường dẫn, thời hạn, SAN, EKU, trạng thái và bằng chứng sở hữu khóa.
6. Xác minh phiên bản trust bundle và cấu hình trên điểm xác minh.
7. Nếu lỗi do phân phối, khôi phục hoặc đồng bộ cấu hình theo quy trình thay đổi.
8. Nếu lỗi do chứng chỉ, cấp lại hoặc thu hồi theo quy trình được phê duyệt.
9. Xác nhận tỷ lệ thành công trở lại baseline và kiểm tra không có nhóm peer hợp lệ bị từ chối.
10. Ghi nhận nguyên nhân gốc, tác động và hành động ngăn tái diễn.

Không tắt xác minh chứng chỉ hoặc chấp nhận mọi CA để làm giảm lỗi. Biện pháp tạm thời phải có phạm vi, thời hạn, phê duyệt và giám sát rõ.

## 16. Runbook: độ trễ bắt tay tăng

Khi p95 hoặc p99 handshake duration tăng:

1. Xác nhận ranh giới đo có bao gồm kết nối mạng nền hay không.
2. Tách full handshake và resumed handshake.
3. So sánh theo phiên bản TLS, cipher suite, dịch vụ và vùng mạng.
4. Kiểm tra số round trip, RTT và timeout mạng.
5. Kiểm tra kích thước chuỗi chứng chỉ và số intermediate.
6. Kiểm tra thời gian xây dựng đường dẫn và truy vấn trạng thái thu hồi nếu có instrument.
7. Kiểm tra tải CPU, HSM hoặc dịch vụ ký từ xa.
8. Kiểm tra proxy, gateway và policy hook trong đường đi.
9. So sánh thời điểm tăng độ trễ với thay đổi chứng chỉ, CA, bundle hoặc cấu hình.
10. Thử nghiệm thay đổi trên phạm vi nhỏ và xác minh cả hiệu năng lẫn mức bảo vệ.

Không nên bật session resumption hoặc nới lỏng kiểm tra chỉ để cải thiện số liệu mà không đánh giá ảnh hưởng đến chính sách xác thực, vòng đời session và yêu cầu bảo mật.

## 17. Runbook: chứng chỉ sắp hết hạn hoặc gia hạn thất bại

Khi phát hiện chứng chỉ quan trọng sắp hết hạn:

1. Xác định chủ sở hữu, dịch vụ sử dụng, issuer, serial và thời điểm hết hạn.
2. Kiểm tra có chứng chỉ thay thế đã được phát hành hay chưa.
3. Nếu chưa, xác định bước thất bại: enrollment, phê duyệt, ký, phân phối hay nạp cấu hình.
4. Kiểm tra quyền yêu cầu, profile, SAN, EKU và trạng thái CA.
5. Khắc phục nguyên nhân cấp phát hoặc phân phối.
6. Xác minh chứng chỉ mới bằng trust path và chính sách dự kiến.
7. Nạp chứng chỉ mới và thực hiện kết nối thử.
8. Theo dõi lưu lượng thực tế để xác nhận chứng chỉ mới đang được sử dụng.
9. Thu hồi hoặc loại bỏ chứng chỉ cũ khi an toàn.
10. Cập nhật inventory và đóng cảnh báo.

Nếu chứng chỉ đã hết hạn, xác định phạm vi ảnh hưởng và ưu tiên khôi phục thông tin xác thực hợp lệ. Không kéo dài thời hạn bằng cách bỏ qua kiểm tra hết hạn.

## 18. Runbook: CA hoặc trust bundle thay đổi

Khi có thay đổi CA:

1. Xác minh yêu cầu thay đổi và nguồn phê duyệt.
2. Kiểm tra fingerprint của CA mới qua kênh độc lập.
3. Xác định dịch vụ, trust domain và peer chịu ảnh hưởng.
4. Phân phối trust bundle mới theo giai đoạn nếu kế hoạch cho phép.
5. Theo dõi coverage của từng điểm xác minh.
6. Kiểm tra kết nối với chứng chỉ mới và cũ trong giai đoạn chuyển tiếp.
7. Xác nhận không còn phụ thuộc hợp lệ vào CA cũ trước khi loại bỏ.
8. Nếu CA bị xâm phạm, kích hoạt quy trình ứng phó khẩn cấp và đánh giá việc loại bỏ trust ngay.
9. Ghi nhận phiên bản bundle cuối cùng và kết quả xác minh.

Không thêm CA mới chỉ để xử lý lỗi unknown CA nếu chưa xác minh nguồn gốc và phạm vi phát hành của CA đó.

## 19. Điều tra dấu hiệu bất thường và lạm dụng

Telemetry xác thực cũng có thể phát hiện hành vi bất thường:

- Tăng đột biến chứng chỉ không thuộc trust domain được chấp nhận.
- Nhiều kết nối dùng chứng chỉ đã thu hồi.
- Một principal xuất hiện từ nhiều vùng hoặc thiết bị không phù hợp với hành vi bình thường.
- Nhiều yêu cầu cấp chứng chỉ cho SAN hoặc principal ngoài phạm vi.
- CA phát hành số lượng chứng chỉ bất thường hoặc thay đổi profile đột ngột.
- Nhiều lỗi chữ ký hoặc bằng chứng sở hữu khóa từ cùng nguồn.
- Thay đổi trust bundle ngoài cửa sổ thay đổi được phê duyệt.

Quy trình điều tra:

1. Bảo toàn log, trace và sự kiện vòng đời liên quan.
2. Xác minh đồng bộ thời gian và correlation ID.
3. Xác định nguồn kết nối, chứng chỉ, CA và principal tham chiếu.
4. Đối chiếu sự kiện enrollment, cấp phát, gia hạn và thu hồi.
5. Kiểm tra thay đổi trust bundle, profile và quyền ký CA.
6. Xác định có hoạt động hợp lệ hoặc thay đổi được phê duyệt giải thích sự kiện không.
7. Nếu nghi ngờ xâm phạm, giới hạn principal, thu hồi chứng chỉ hoặc CA theo quy trình.
8. Xác minh các điểm xác thực đã nhận trạng thái mới.
9. Rà soát quyền và phiên hiện tại của các principal chịu ảnh hưởng.
10. Ghi nhận phạm vi tác động và biện pháp khắc phục.

Một lỗi xác thực không tự chứng minh có tấn công. Cần kết hợp telemetry, bằng chứng và bối cảnh thay đổi trước khi kết luận.

## 20. Kiểm thử khả năng quan sát

Giám sát cần được kiểm thử giống các cơ chế bảo mật khác. Không nên chờ sự cố thật mới phát hiện metric thiếu hoặc cảnh báo không gửi được.

Các tình huống kiểm thử có kiểm soát:

- Chứng chỉ thử nghiệm hết hạn để xác nhận phân loại lỗi và cảnh báo.
- Chứng chỉ do CA thử nghiệm không được tin cậy để kiểm tra lỗi trust.
- SAN không khớp tên đích để kiểm tra nhóm lỗi identity mismatch.
- Gia hạn thành công nhưng mô phỏng phân phối thất bại để kiểm tra lifecycle telemetry.
- Cập nhật trust bundle ở một nhóm điểm xác minh để kiểm tra coverage.
- Tạo tải bắt tay có kiểm soát để xác minh histogram và percentile.
- Thu hồi chứng chỉ thử nghiệm để kiểm tra độ trễ phân phối trạng thái.

Chỉ dùng chứng chỉ, CA và môi trường thử nghiệm được phê duyệt. Không gây lỗi xác thực diện rộng trong môi trường sản xuất chỉ để kiểm tra cảnh báo.

### Tiêu chí kiểm thử

- Sự kiện có timestamp và correlation ID hợp lệ.
- Lỗi được phân loại đúng bước và nguyên nhân.
- Metric tăng đúng nhãn có cardinality được kiểm soát.
- Dashboard hiển thị thay đổi theo thời gian.
- Cảnh báo gửi tới đúng nhóm chịu trách nhiệm.
- Runbook chỉ ra được bước kiểm tra tiếp theo.
- Dữ liệu log không chứa private key hoặc bí mật phiên.
- Sau kiểm thử, cấu hình và trust state trở về trạng thái mong muốn.

## 21. Anti-pattern trong giám sát và xử lý sự cố

| Anti-pattern | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đếm tổng lỗi TLS | Không biết bước nào thất bại | Phân loại theo validation stage và reason |
| Gộp lỗi TLS với lỗi phân quyền | Sửa nhầm trust configuration | Tách xác thực, mapping và authorization |
| Chỉ theo dõi trung bình độ trễ | Bỏ sót đuôi phân phối chậm | Theo dõi p50/p95/p99 và histogram |
| Gộp full/resumed handshake | Baseline bị sai khi tỷ lệ resumption đổi | Phân tầng theo loại handshake |
| Không ghi phiên bản trust bundle | Không liên kết được lỗi với cấu hình | Gắn bundle version vào log và trace |
| Cảnh báo chỉ vào ngày hết hạn | Không đủ thời gian gia hạn | Cảnh báo theo cửa sổ và lead time |
| Chỉ theo dõi CA issuance | Bỏ sót lỗi phân phối và nạp chứng chỉ | Theo dõi toàn bộ lifecycle |
| Coi trạng thái thu hồi không xác định là hợp lệ | Có thể chấp nhận chứng chỉ đã bị thu hồi | Chính sách cache/fail-open rõ ràng và có giới hạn |
| Dùng fingerprint làm metric label | Cardinality tăng không kiểm soát | Đưa định danh chi tiết vào log/trace |
| Ghi toàn bộ chứng chỉ và dữ liệu nhạy cảm | Tăng rủi ro lộ thông tin | Dùng tham chiếu, che dữ liệu và phân quyền |
| Tắt kiểm tra chứng chỉ khi có lỗi | Mở rộng rủi ro xác thực | Khắc phục trust path theo nguyên nhân |
| Không kiểm thử cảnh báo | Chỉ phát hiện khi sự cố xảy ra | Diễn tập bằng CA và chứng chỉ thử nghiệm |

## 22. Checklist vận hành

**Xác thực và lỗi**

- [ ] Có taxonomy lỗi thống nhất và giữ mã lỗi gốc.
- [ ] Tách trust validation, identity mapping và authorization.
- [ ] Có log/trace với timestamp, correlation ID và validation stage.
- [ ] Có thể lọc lỗi theo dịch vụ, CA, trust domain và phiên bản bundle.
- [ ] Không ghi private key, session secret hoặc token nhạy cảm.

**Độ trễ**

- [ ] Ranh giới đo handshake được định nghĩa rõ.
- [ ] Phân biệt full handshake và resumed handshake.
- [ ] Theo dõi histogram, p50, p95 và p99.
- [ ] Có phân tầng theo dịch vụ, vùng, phiên bản TLS và loại peer.
- [ ] Có baseline và SLO phù hợp với từng loại lưu lượng.

**Vòng đời chứng chỉ**

- [ ] Theo dõi phát hành, phân phối, gia hạn, xoay vòng, thu hồi và hết hạn.
- [ ] Cảnh báo sớm theo thời gian còn lại và lead time gia hạn.
- [ ] Xác minh chứng chỉ mới đã được cài và sử dụng.
- [ ] Theo dõi độ trễ phân phối trạng thái thu hồi.
- [ ] Có inventory gắn chứng chỉ với chủ sở hữu và dịch vụ.

**Trust và ứng phó**

- [ ] Ghi phiên bản trust bundle và coverage cập nhật.
- [ ] Có quy trình thay CA và xử lý CA bị xâm phạm.
- [ ] Có runbook cho lỗi xác thực, độ trễ và gia hạn.
- [ ] Cảnh báo có chủ sở hữu và hành động cụ thể.
- [ ] Diễn tập các tình huống bằng môi trường thử nghiệm.
- [ ] Sau khắc phục, xác minh cả bảo mật và tính sẵn sàng.

## 23. Nguyên tắc cần nhớ

Giám sát xác thực chứng chỉ cần nối được kết quả bắt tay với nguyên nhân, thời gian và sự kiện vòng đời. Hãy phân loại lỗi theo bước xác minh, đo độ trễ theo ranh giới rõ ràng, tách full handshake khỏi resumed handshake và theo dõi các percentile thay vì chỉ nhìn trung bình.

Đối với vòng đời, hãy theo dõi từ enrollment và phát hành đến phân phối, gia hạn, xoay vòng, thu hồi và hết hạn. Gắn phiên bản trust bundle cùng chủ sở hữu và dịch vụ vào sự kiện để giải thích thay đổi trong lỗi hoặc độ trễ. Cảnh báo cần dựa trên baseline, SLO và thời gian khắc phục thực tế. Khi xảy ra sự cố, khoanh vùng theo nguyên nhân và khôi phục cấu hình tin cậy đúng quy trình; không nới lỏng xác minh chỉ để làm giảm số lỗi.
