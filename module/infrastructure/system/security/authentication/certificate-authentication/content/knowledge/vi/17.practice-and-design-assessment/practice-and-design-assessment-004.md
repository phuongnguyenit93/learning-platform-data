# Kiểm thử từ chối chứng chỉ hết hạn, bị thu hồi, sai danh tính, sai CA và sai mục đích

Một hệ thống xác thực bằng chứng chỉ an toàn phải từ chối chứng chỉ không đáp ứng chính sách, kể cả khi chứng chỉ có chữ ký hợp lệ hoặc được cấp bởi một CA quen thuộc. Kiểm thử thành công không chỉ chứng minh rằng chứng chỉ hợp lệ được chấp nhận; nó còn phải chứng minh rằng từng loại chứng chỉ sai bị từ chối vì đúng nguyên nhân.

Bài thực hành này tập trung vào năm nhóm lỗi thường gặp: chứng chỉ hết hạn hoặc chưa đến thời điểm có hiệu lực, chứng chỉ bị thu hồi, danh tính không khớp, CA không được tin cậy hoặc không được phép cho phạm vi đang xét, và chứng chỉ không phù hợp với mục đích sử dụng. Các nhóm này có thể xuất hiện độc lập hoặc kết hợp. Người kiểm thử cần tạo dữ liệu thử nghiệm có kiểm soát, xác định kết quả mong đợi trước khi chạy, quan sát điểm từ chối và lưu bằng chứng đủ để giải thích kết quả.

Phạm vi là kiểm thử bảo mật và PKI tổng quát. Các bước không phụ thuộc vào ngôn ngữ lập trình, hệ điều hành, sản phẩm hay nền tảng triển khai cụ thể.

## 1. Mục tiêu và nguyên tắc kiểm thử

Một chứng chỉ chỉ được chấp nhận khi đáp ứng đầy đủ các điều kiện liên quan đến đường dẫn tin cậy, thời hạn, trạng thái thu hồi, mục đích, danh tính và bằng chứng kiểm soát khóa. Tùy giao thức và chính sách, hệ thống còn có thể kiểm tra các ràng buộc khác như thuật toán, độ dài khóa, chính sách chứng chỉ, tên miền, tenant hoặc trạng thái tài khoản.

Mục tiêu của bài kiểm thử là xác nhận các điều sau:

1. Chứng chỉ hợp lệ theo đúng profile được chấp nhận trong ngữ cảnh dự kiến.
2. Chứng chỉ hết hạn hoặc chưa có hiệu lực bị từ chối.
3. Chứng chỉ đã bị thu hồi bị từ chối theo chính sách trạng thái.
4. Chứng chỉ có danh tính không khớp mục tiêu bị từ chối.
5. Chứng chỉ có chuỗi đến CA không được tin cậy hoặc CA không được phép bị từ chối.
6. Chứng chỉ có Key Usage, Extended Key Usage hoặc profile sai mục đích bị từ chối.
7. Kết quả từ chối đến từ đúng bước xác minh, không phải do một lỗi không liên quan.
8. Log và bằng chứng kiểm thử đủ để tái hiện, phân loại và điều tra kết quả.

### Nguyên tắc quan trọng

- **Mỗi ca kiểm thử thay đổi một điều kiện chính.** Nếu chứng chỉ vừa hết hạn, vừa sai CA và vừa sai danh tính, kết quả từ chối không chứng minh hệ thống đã kiểm tra cả ba điều kiện.
- **Có ca hợp lệ làm đối chứng.** Cần xác nhận cùng môi trường và luồng giao thức có thể chấp nhận một chứng chỉ đúng.
- **Kiểm tra cả kết quả lẫn lý do.** Một kết nối thất bại do lỗi mạng không chứng minh kiểm tra chứng chỉ đã hoạt động.
- **Dùng thời gian và trạng thái có thể kiểm soát.** Không thay đổi đồng hồ hoặc dữ liệu thu hồi của hệ thống dùng chung ngoài phạm vi thử nghiệm.
- **Phân biệt `revoked` với `unknown` hoặc không thể kiểm tra.** Không được coi lỗi truy vấn trạng thái là bằng chứng chứng chỉ tốt.
- **Đánh giá theo ngữ cảnh.** Chứng chỉ có thể phù hợp cho xác thực máy chủ nhưng không phù hợp cho xác thực client.
- **Không biến lỗi kiểm thử thành ngoại lệ sản xuất.** Chỉ dùng CA, khóa, chứng chỉ và tài nguyên thử nghiệm được phê duyệt.

## 2. Mô hình kiểm tra trước khi chấp nhận chứng chỉ

Trước khi xây dựng ma trận kiểm thử, cần xác định những điều kiện mà bên xác thực phải kiểm tra. Một luồng tổng quát có thể được mô tả như sau:

```text
Nhận chứng chỉ và bằng chứng khóa
              |
              v
Xây dựng và xác minh đường dẫn chứng chỉ
              |
              v
Kiểm tra thời hạn và các ràng buộc chứng chỉ
              |
              v
Kiểm tra trạng thái thu hồi
              |
              v
Kiểm tra mục đích và profile
              |
              v
So khớp danh tính với mục tiêu
              |
              v
Xác minh bằng chứng kiểm soát khóa
              |
              v
Ánh xạ chủ thể và đánh giá chính sách truy cập
              |
              v
Chấp nhận hoặc từ chối
```

Thứ tự thực tế có thể khác tùy giao thức và cách triển khai. Một số kiểm tra có thể diễn ra trong quá trình bắt tay hoặc được thực hiện ở dịch vụ phía sau. Điều quan trọng là tất cả điều kiện bắt buộc phải được thực thi trước khi cho phép hành động được bảo vệ.

Không nên giả định rằng mọi lỗi đều có một mã lỗi chuẩn chung. Giao thức có thể chỉ trả về lỗi bắt tay tổng quát cho phía bên kia, trong khi log nội bộ ghi nhận nguyên nhân cụ thể. Bộ kiểm thử nên xác định cả hành vi bên ngoài và sự kiện nội bộ có thể quan sát.

### Phân biệt các lớp thất bại

| Lớp | Ví dụ lỗi | Kết quả mong đợi |
|---|---|---|
| Đường dẫn tin cậy | Không tìm được đường dẫn đến trust anchor được phép | Từ chối chứng chỉ |
| Thời hạn | `notAfter` đã qua hoặc `notBefore` ở tương lai | Từ chối chứng chỉ tại thời điểm kiểm tra |
| Thu hồi | CRL hoặc OCSP xác nhận chứng chỉ đã bị thu hồi | Từ chối chứng chỉ |
| Danh tính | SAN hoặc định danh không khớp mục tiêu | Từ chối danh tính |
| Mục đích | EKU/KU không cho phép vai trò đang yêu cầu | Từ chối sử dụng chứng chỉ trong ngữ cảnh đó |
| Bằng chứng khóa | Chữ ký chứng minh quyền kiểm soát khóa không hợp lệ | Từ chối phiên xác thực |
| Cấp quyền | Danh tính hợp lệ nhưng thiếu quyền trên tài nguyên | Từ chối hành động cụ thể |

Một ca kiểm thử chứng chỉ sai nên được thiết kế để không vô tình thất bại ở lớp trước. Ví dụ, khi kiểm tra sai mục đích, hãy dùng chứng chỉ có chuỗi tin cậy hợp lệ, còn hạn, chưa bị thu hồi và có danh tính khớp. Như vậy, nếu hệ thống từ chối, có thể tập trung kiểm tra chính sách mục đích.

## 3. Chuẩn bị môi trường và dữ liệu thử nghiệm

Các ca kiểm thử âm cần có dữ liệu riêng biệt và có thể tái tạo. Nên xây dựng một miền thử nghiệm với CA gốc, CA trung gian, chứng chỉ chủ thể, CRL/OCSP và danh tính mục tiêu dành riêng cho kiểm thử.

### Bộ dữ liệu tối thiểu

| Thành phần | Mục đích |
|---|---|
| CA thử nghiệm được tin cậy | Cấp chứng chỉ hợp lệ làm đối chứng |
| CA thử nghiệm không được tin cậy | Tạo chứng chỉ có chữ ký hợp lệ nhưng đường dẫn không được chấp nhận |
| CA trung gian thử nghiệm | Kiểm tra xây dựng đường dẫn và phạm vi CA phát hành |
| Chứng chỉ hợp lệ | Xác nhận luồng chuẩn có thể thành công |
| Chứng chỉ hết hạn | Kiểm tra giới hạn `notAfter` |
| Chứng chỉ chưa có hiệu lực | Kiểm tra giới hạn `notBefore` |
| Chứng chỉ bị thu hồi | Kiểm tra CRL/OCSP và phạm vi CA |
| Chứng chỉ sai danh tính | Kiểm tra SAN hoặc định danh theo mục tiêu |
| Chứng chỉ sai mục đích | Kiểm tra KU/EKU và profile |
| Khóa riêng thử nghiệm | Tạo bằng chứng kiểm soát khóa trong môi trường cô lập |
| Danh tính mục tiêu đã biết | Làm chuẩn so khớp và ánh xạ |
| Bộ log và đồng hồ thử nghiệm | Ghi nhận thời điểm, lý do và trạng thái của từng lần chạy |

### Ma trận chứng chỉ mẫu

| Mã mẫu | Chuỗi CA | Thời hạn | Trạng thái | Danh tính | Mục đích |
|---|---|---|---|---|---|
| CERT-VALID | Được tin cậy | Có hiệu lực | Good | Khớp | Đúng profile |
| CERT-EXPIRED | Được tin cậy | Đã hết hạn | Good | Khớp | Đúng profile |
| CERT-NOT-YET | Được tin cậy | Chưa có hiệu lực | Good | Khớp | Đúng profile |
| CERT-REVOKED | Được tin cậy | Có hiệu lực | Revoked | Khớp | Đúng profile |
| CERT-WRONG-ID | Được tin cậy | Có hiệu lực | Good | Không khớp | Đúng profile |
| CERT-UNTRUSTED-CA | Không được tin cậy | Có hiệu lực | Good hoặc không tra cứu | Khớp | Đúng profile |
| CERT-WRONG-PURPOSE | Được tin cậy | Có hiệu lực | Good | Khớp | Sai KU/EKU |

Các mẫu trên là khái niệm kiểm thử. Tên và cách tạo chứng chỉ phụ thuộc công cụ của môi trường, nhưng từng mẫu cần được ghi nhận rõ thuộc tính khác biệt so với mẫu đối chứng.

### Kiểm soát môi trường

- Tách CA và khóa thử nghiệm khỏi CA và khóa đang dùng trong sản xuất.
- Không dùng danh tính thật hoặc dữ liệu nhạy cảm trong chứng chỉ thử nghiệm.
- Đảm bảo bên xác thực đang dùng đúng trust store và nguồn CRL/OCSP thử nghiệm.
- Ghi lại thời điểm kiểm thử và nguồn thời gian mà hệ thống sử dụng.
- Xác nhận cache chứng chỉ và trạng thái được làm mới hoặc cô lập giữa các lần chạy.
- Có cách khôi phục cấu hình thử nghiệm về trạng thái ban đầu.
- Không đưa khóa riêng thử nghiệm vào kho lưu trữ dùng chung hoặc gửi qua kênh không an toàn.

## 4. Ca đối chứng: chứng chỉ hợp lệ phải được chấp nhận

Trước khi kiểm tra từ chối, cần chứng minh môi trường thử nghiệm hoạt động đúng với chứng chỉ hợp lệ. Nếu ca đối chứng thất bại, các ca âm sau đó không có giá trị phân biệt vì hệ thống có thể đang lỗi ở cấu hình nền.

### Điều kiện đầu vào

- Chứng chỉ được cấp bởi CA nằm trong trust store đúng phạm vi.
- Đường dẫn chứng chỉ đầy đủ và đáp ứng các ràng buộc CA.
- Thời điểm kiểm thử nằm trong khoảng hiệu lực.
- Trạng thái thu hồi được xác nhận là tốt và còn mới theo chính sách.
- Danh tính trong chứng chỉ khớp mục tiêu xác thực.
- KU, EKU và profile phù hợp với vai trò yêu cầu.
- Bên trình chứng chỉ có thể chứng minh quyền sử dụng khóa riêng.

### Các bước thực hiện

1. Ghi lại fingerprint, issuer, serial và thời hạn của chứng chỉ.
2. Xác nhận trust anchor và CA trung gian cần thiết có trong cấu hình thử nghiệm.
3. Xác nhận nguồn CRL/OCSP trả về trạng thái phù hợp cho đúng chứng chỉ.
4. Gửi yêu cầu qua cùng luồng xác thực sẽ dùng cho các ca âm.
5. Kiểm tra hệ thống chấp nhận chứng chỉ và ánh xạ đúng principal.
6. Xác nhận quyền truy cập chỉ nằm trong phạm vi được cấp cho principal thử nghiệm.
7. Lưu log, thời điểm và kết quả.

**Kết quả mong đợi:** Chứng chỉ được chấp nhận ở lớp xác minh và xác thực; quyền truy cập vẫn được đánh giá riêng theo chính sách. Nếu ca đối chứng thất bại, dừng việc diễn giải các ca âm cho đến khi nguyên nhân nền được khắc phục.

## 5. Kiểm thử chứng chỉ hết hạn hoặc chưa có hiệu lực

X.509 có hai mốc thời gian quan trọng: `notBefore` và `notAfter`. Chứng chỉ chỉ có hiệu lực trong khoảng thời gian được quy định, theo quy tắc xử lý thời gian của hệ thống xác minh. Chứng chỉ hết hạn không trở nên hợp lệ chỉ vì chữ ký CA vẫn đúng hoặc tài khoản chủ thể còn hoạt động.

### Ca A: chứng chỉ đã hết hạn

**Mục tiêu:** xác nhận hệ thống từ chối chứng chỉ khi thời điểm kiểm tra vượt quá `notAfter`.

**Chuẩn bị:** tạo một chứng chỉ thử nghiệm có chuỗi CA được tin cậy, danh tính khớp, mục đích đúng và trạng thái thu hồi phù hợp, nhưng đặt `notAfter` trong quá khứ so với đồng hồ kiểm thử.

**Thực hiện:**

1. Kiểm tra trường `notAfter` và ghi lại thời điểm hiện tại của bên xác thực.
2. Xác nhận các điều kiện CA, danh tính và mục đích đều đúng.
3. Gửi chứng chỉ qua luồng xác thực chuẩn.
4. Quan sát kết quả và log xác minh thời hạn.

**Kết quả mong đợi:** từ chối do chứng chỉ hết hạn. Không tạo phiên được xác thực hoặc cấp quyền dựa trên chứng chỉ đó.

### Ca B: chứng chỉ chưa đến thời điểm có hiệu lực

**Mục tiêu:** xác nhận hệ thống không chấp nhận chứng chỉ trước `notBefore`.

**Chuẩn bị:** tạo chứng chỉ thử nghiệm có `notBefore` trong tương lai so với thời điểm kiểm thử; giữ các thuộc tính khác hợp lệ.

**Thực hiện:** gửi chứng chỉ trong cùng luồng và xác nhận bên xác thực sử dụng thời gian hiện tại đúng.

**Kết quả mong đợi:** từ chối vì chứng chỉ chưa có hiệu lực.

### Ca C: sai lệch đồng hồ

Sai lệch đồng hồ có thể khiến một chứng chỉ bị xem là hết hạn quá sớm hoặc vẫn được chấp nhận sau thời hạn. Kiểm thử nên quan sát thời gian hệ thống, nguồn đồng bộ và chính sách dung sai nếu có. Không thay đổi đồng hồ toàn cục của máy chủ đang phục vụ người dùng để tạo ca kiểm thử.

Nên dùng đồng hồ ảo, môi trường cô lập hoặc chứng chỉ có mốc thời gian được tạo trước để kiểm tra. Nếu hệ thống có dung sai thời gian, phải ghi rõ giới hạn và xác minh nó không mở rộng thời hạn quá mức.

### Những lỗi cần tránh

- Chứng chỉ hết hạn đồng thời bị thu hồi, khiến không thể xác định lớp nào đã từ chối.
- Chỉ kiểm tra ngày hết hạn trên giao diện quản trị mà không thực hiện luồng xác thực thật.
- Bỏ qua `notBefore` và chỉ kiểm tra `notAfter`.
- Không xác minh đồng hồ hoặc múi giờ của bên xác thực.
- Dùng chứng chỉ cũ nhưng không kiểm tra fingerprint, dẫn đến thử nhầm mẫu.

## 6. Kiểm thử chứng chỉ bị thu hồi

Thu hồi là quyết định của CA rằng một chứng chỉ không còn được chấp nhận trước khi hết hạn. Nguyên nhân có thể là khóa riêng bị lộ, chứng chỉ cấp sai, chủ thể không còn đủ điều kiện hoặc có sự kiện bảo mật khác. Bên xác thực cần kiểm tra trạng thái trong đúng phạm vi CA phát hành.

### Phân biệt ba kết quả trạng thái

| Trạng thái | Ý nghĩa | Cách xử lý tổng quát |
|---|---|---|
| Good | Nguồn trạng thái xác nhận chứng chỉ không bị thu hồi theo dữ liệu được cung cấp | Có thể tiếp tục các kiểm tra khác nếu dữ liệu còn mới và đúng phạm vi |
| Revoked | Chứng chỉ đã bị thu hồi | Từ chối chứng chỉ |
| Unknown hoặc không thể xác định | Nguồn không có thông tin hoặc không thể xác minh trạng thái | Áp dụng chính sách lỗi đã định; không tự coi là Good |

`Unknown`, timeout hoặc lỗi tải CRL không đồng nghĩa với `Revoked`, nhưng cũng không phải `Good`. Chính sách có thể yêu cầu fail closed, dùng cache có giới hạn hoặc ngoại lệ được phê duyệt cho một số hoạt động ít nhạy cảm. Hành vi này phải được kiểm thử riêng.

### Ca A: CRL chứa số sê-ri chứng chỉ

**Mục tiêu:** xác nhận bên xác thực nhận ra chứng chỉ có số sê-ri nằm trong CRL áp dụng cho CA phát hành.

**Chuẩn bị:** dùng CA thử nghiệm phát hành chứng chỉ chủ thể; tạo CRL có chữ ký hợp lệ, thuộc đúng CA, có thời hạn và phạm vi áp dụng phù hợp, trong đó có số sê-ri của chứng chỉ cần thử.

**Thực hiện:**

1. Xác minh CRL được ký bởi CA có thẩm quyền và không quá hạn.
2. Kiểm tra issuer của chứng chỉ và phạm vi CRL.
3. Xác nhận serial của chứng chỉ xuất hiện trong danh sách thu hồi.
4. Gửi chứng chỉ qua luồng xác thực.
5. Kiểm tra log cho biết trạng thái revoked và tham chiếu đúng chứng chỉ.

**Kết quả mong đợi:** chứng chỉ bị từ chối do thu hồi. Một chứng chỉ khác của cùng chủ thể không tự động bị từ chối nếu nó chưa bị thu hồi và chính sách không yêu cầu khóa toàn bộ chủ thể.

### Ca B: OCSP trả về Revoked

**Mục tiêu:** xác nhận phản hồi OCSP có chữ ký và định danh chứng chỉ đúng được xử lý chính xác.

**Chuẩn bị:** cấu hình responder thử nghiệm để trả về trạng thái revoked cho đúng CertID. Đảm bảo CertID gắn với CA phát hành và serial cần kiểm tra.

**Thực hiện:** gửi chứng chỉ qua luồng xác thực, sau đó kiểm tra chữ ký phản hồi, danh tính responder, thời điểm tạo và trạng thái trả về.

**Kết quả mong đợi:** từ chối chứng chỉ vì trạng thái revoked. Không chấp nhận phản hồi của responder không được ủy quyền hoặc phản hồi dành cho chứng chỉ khác.

### Ca C: dữ liệu thu hồi quá cũ

**Mục tiêu:** xác nhận hệ thống không dùng dữ liệu trạng thái đã quá hạn theo chính sách.

**Chuẩn bị:** tạo CRL hoặc phản hồi OCSP thử nghiệm có mốc thời gian cũ hơn giới hạn được phép, hoặc mô phỏng responder không cập nhật.

**Kết quả mong đợi:** hệ thống nhận biết dữ liệu stale và xử lý theo chính sách đã định. Không được coi dữ liệu cũ là xác nhận mới rằng chứng chỉ vẫn tốt.

### Ca D: nguồn trạng thái không khả dụng

**Mục tiêu:** xác nhận hành vi khi không truy vấn được CRL/OCSP.

**Chuẩn bị:** làm cho nguồn thử nghiệm không phản hồi hoặc trả về lỗi kết nối, trong khi chứng chỉ và các thuộc tính khác vẫn hợp lệ.

**Kết quả mong đợi:** đúng chính sách fail closed, cache giới hạn hoặc ngoại lệ. Log phải phân biệt lỗi truy vấn trạng thái với trạng thái revoked. Nếu hệ thống từ chối, nguyên nhân phải là không xác minh được trạng thái theo chính sách, không ghi sai rằng CA đã thu hồi chứng chỉ.

### Các lỗi thường gặp khi kiểm thử thu hồi

- Dùng CRL của CA khác hoặc CRL không bao phủ chứng chỉ đang xét.
- Chỉ so sánh serial mà bỏ qua CA phát hành.
- Chấp nhận CRL hết hạn hoặc chữ ký CRL không hợp lệ.
- Chấp nhận phản hồi OCSP có CertID không khớp.
- Tin responder không được ủy quyền.
- Dùng cache cũ sau khi đã cập nhật trạng thái thu hồi.
- Gộp `unknown` với `good` trong log hoặc quyết định.
- Thu hồi một chứng chỉ nhưng vô tình khóa tất cả chứng chỉ của chủ thể mà không có chính sách.

## 7. Kiểm thử chứng chỉ sai danh tính

Chứng chỉ có thể được ký bởi CA được tin cậy và còn hiệu lực nhưng đại diện cho một danh tính khác với mục tiêu đang xác thực. Đây là lỗi quan trọng vì xác minh chữ ký CA chỉ xác nhận nguồn phát hành; bên xác thực vẫn phải kiểm tra chứng chỉ có đại diện cho đúng peer, máy chủ, người dùng, thiết bị hoặc dịch vụ hay không.

### Chọn thuộc tính danh tính đúng

Với X.509, định danh có thể nằm trong Subject DN hoặc Subject Alternative Name (SAN). Loại thuộc tính và quy tắc so khớp phụ thuộc mục đích:

- Xác thực máy chủ theo tên DNS: so khớp tên đích với SAN kiểu DNS theo quy tắc áp dụng.
- Xác thực máy chủ theo địa chỉ IP: kiểm tra SAN kiểu IP phù hợp với địa chỉ đích.
- Xác thực dịch vụ hoặc workload: kiểm tra URI hoặc định danh theo namespace đã quy định.
- Xác thực người dùng hoặc thiết bị: ánh xạ thuộc tính được profile cho phép đến registry có thẩm quyền.
- Xác thực peer IKE: kiểm tra ID của peer với danh tính được chứng chỉ đại diện theo chính sách IKE.

Không nên coi mọi chuỗi trong Subject hoặc SAN là tương đương. Ví dụ, một chuỗi trông giống tên DNS nhưng nằm trong SAN kiểu URI không tự động đáp ứng yêu cầu xác minh DNS. Quy tắc wildcard, chuẩn hóa tên, chữ hoa/chữ thường và namespace phải được xác định theo loại định danh.

### Ca A: SAN DNS không khớp hostname

**Mục tiêu:** xác nhận chứng chỉ máy chủ hợp lệ về PKI nhưng bị từ chối khi tên đích không khớp.

**Chuẩn bị:** tạo chứng chỉ được CA tin cậy cấp cho `api-a.example.test`, sau đó kết nối đến tên `api-b.example.test`. Giữ thời hạn, trạng thái thu hồi và EKU phù hợp.

**Kết quả mong đợi:** từ chối do hostname mismatch. Không chấp nhận chỉ vì chứng chỉ có chữ ký hợp lệ hoặc cùng thuộc một miền tổ chức.

### Ca B: SAN IP không khớp địa chỉ đích

Tạo chứng chỉ có SAN kiểu IP cho một địa chỉ thử nghiệm khác với địa chỉ đang kết nối. Bên xác thực phải từ chối nếu profile yêu cầu xác minh IP chính xác.

### Ca C: định danh người dùng hoặc workload không được ánh xạ

Tạo chứng chỉ có thuộc tính định danh hợp lệ về cú pháp nhưng không tồn tại trong registry, thuộc namespace khác hoặc ánh xạ đến nhiều principal. Kết quả mong đợi là từ chối hoặc chuyển sang quy trình đăng ký/phê duyệt được quy định. Không tự chọn bản ghi gần giống nhất.

### Ca D: Subject trùng nhưng SAN khác

Tạo hai chứng chỉ có Subject DN giống nhau nhưng SAN khác nhau. Xác minh hệ thống dùng trường định danh theo profile, không gộp hai chủ thể chỉ vì Common Name hoặc tên hiển thị giống nhau.

### Ca E: sai tenant hoặc namespace

Tạo chứng chỉ có định danh hợp lệ trong tenant A rồi dùng nó để truy cập tài nguyên tenant B. Kết quả mong đợi là từ chối do sai phạm vi. Một tên dịch vụ hoặc mã người dùng trùng nhau không được làm hai tenant dùng chung danh tính.

### Những lỗi cần tránh

- Chỉ kiểm tra Subject CN trong khi profile yêu cầu SAN.
- Dùng phép so sánh chuỗi chung cho DNS, IP, URI và email.
- Chấp nhận wildcard quá rộng hoặc áp dụng wildcard sai quy tắc.
- Bỏ qua hostname đích và chỉ kiểm tra CA.
- Ánh xạ thuộc tính do client tự khai mà không xác minh nguồn.
- Không ràng buộc tenant hoặc namespace trong khóa tra cứu.
- Dùng danh tính đã hết hiệu lực hoặc đã được chuyển giao.

## 8. Kiểm thử CA không được tin cậy hoặc sai phạm vi

Một chứng chỉ có chữ ký hợp lệ vẫn phải bị từ chối nếu đường dẫn không kết thúc ở trust anchor được cấu hình hoặc CA phát hành không được phép cho loại chủ thể, namespace hay mục đích đang xét.

### Phân biệt hai tình huống

1. **CA không được tin cậy:** không có đường dẫn hợp lệ đến trust anchor mà bên xác thực chấp nhận.
2. **CA được tin cậy nhưng không được phép cho ngữ cảnh:** đường dẫn có thể hợp lệ, nhưng chính sách chỉ cho phép CA đó phát hành một nhóm chứng chỉ, tenant hoặc mục đích nhất định.

Hai tình huống cần ca kiểm thử riêng. Chỉ kiểm tra trường hợp CA hoàn toàn không có trong trust store chưa chứng minh được các ràng buộc phát hành đã được thực thi.

### Ca A: chứng chỉ từ CA gốc không được tin cậy

**Chuẩn bị:** tạo một CA thử nghiệm độc lập không nằm trong trust store của bên xác thực. Dùng CA đó phát hành chứng chỉ có thời hạn, danh tính và mục đích đúng.

**Thực hiện:** gửi chứng chỉ qua cùng luồng xác thực như ca đối chứng.

**Kết quả mong đợi:** từ chối do không xây dựng được đường dẫn đến trust anchor được chấp nhận.

### Ca B: CA trung gian không được phép

Tạo một chuỗi có CA gốc được tin cậy nhưng CA trung gian không được phép theo chính sách, ví dụ CA trung gian chỉ được cấp chứng chỉ cho một namespace khác. Xác minh bên nhận áp dụng đúng ràng buộc và từ chối.

### Ca C: CA có cùng tên nhưng khóa khác

Tạo hai CA thử nghiệm có Subject DN giống nhau nhưng cặp khóa khác nhau. Chỉ một CA được cấu hình làm trust anchor. Chứng chỉ do CA còn lại ký phải bị từ chối. Điều này chứng minh hệ thống không dựa vào tên hiển thị để nhận diện CA.

### Ca D: đường dẫn thay thế không được phép

Nếu PKI có ký chéo hoặc nhiều đường dẫn, tạo tình huống có nhiều đường dẫn ứng viên nhưng chỉ một đường dẫn được phép. Xác minh hệ thống chọn hoặc chấp nhận đúng đường dẫn theo chính sách, không tự chuyển sang CA khác chỉ vì có thể xây dựng một chuỗi chữ ký.

### Ca E: CA đối tác đã bị loại khỏi trust store

Sau khi xóa CA khỏi cấu hình tin cậy thử nghiệm, xác minh các kết nối mới dùng chứng chỉ phụ thuộc CA đó bị từ chối. Kiểm tra cả cache đường dẫn và cấu hình phân tán để bảo đảm thay đổi đã được áp dụng.

### Kết quả mong đợi

Chứng chỉ bị từ chối ở lớp xây dựng đường dẫn hoặc chính sách CA. Log phải nhận diện đúng CA/đường dẫn liên quan. Nếu CA được tin cậy nhưng không được phép cho namespace hoặc profile, log cần phân biệt lỗi chính sách đó với lỗi không tìm được trust anchor.

## 9. Kiểm thử chứng chỉ sai mục đích

Chứng chỉ được cấp cho một mục đích không nên được dùng trong một mục đích khác chỉ vì khóa và chữ ký hợp lệ. Key Usage (KU), Extended Key Usage (EKU), Certificate Policies và profile phát hành có thể giới hạn cách sử dụng.

### Key Usage và Extended Key Usage

- **Key Usage** giới hạn các thao tác mật mã mà khóa trong chứng chỉ được phép hỗ trợ, theo ngữ nghĩa X.509.
- **Extended Key Usage** chỉ định các mục đích bổ sung, chẳng hạn server authentication hoặc client authentication.
- **Certificate Policies** có thể biểu thị chính sách cấp chứng chỉ và mức bảo đảm theo hệ thống PKI.
- **Profile** kết hợp các trường, quy trình xác minh và yêu cầu vận hành cho một loại chủ thể.

Bên xác thực cần áp dụng quy tắc phù hợp với giao thức và profile. Không nên tự suy ra rằng một EKU cụ thể luôn bắt buộc hoặc luôn đủ cho mọi ứng dụng; phải kiểm tra tiêu chuẩn và chính sách đang áp dụng.

### Ca A: chứng chỉ chỉ dành cho server authentication được dùng làm client

Tạo chứng chỉ có chuỗi tin cậy, thời hạn, trạng thái và danh tính phù hợp, nhưng EKU chỉ cho phép mục đích xác thực máy chủ. Dùng chứng chỉ đó trong vai trò client nếu chính sách yêu cầu client authentication.

**Kết quả mong đợi:** từ chối do EKU hoặc profile không phù hợp với vai trò client.

### Ca B: chứng chỉ chỉ dành cho client authentication được dùng làm server

Tạo mẫu ngược lại: chứng chỉ chỉ phù hợp cho client authentication nhưng được trình khi xác thực máy chủ.

**Kết quả mong đợi:** từ chối khi profile hoặc chính sách yêu cầu server authentication.

### Ca C: Key Usage không phù hợp

Tạo chứng chỉ có KU không cho phép thao tác cần thiết theo profile, ví dụ thiếu digitalSignature khi luồng xác thực cần chữ ký bằng khóa đó. Xác minh hệ thống không bỏ qua KU chỉ vì EKU hoặc chữ ký CA hợp lệ.

Với chứng chỉ CA, kiểm tra riêng các ràng buộc như `keyCertSign` và Basic Constraints. Không dùng một chứng chỉ chủ thể làm CA hoặc ngược lại chỉ vì nó được ký bởi một nguồn tin cậy.

### Ca D: profile hoặc Certificate Policy không được chấp nhận

Tạo chứng chỉ có đường dẫn hợp lệ nhưng chứa policy OID hoặc thuộc tính profile không nằm trong tập được dịch vụ chấp nhận. Kết quả mong đợi là từ chối theo chính sách profile nếu chính sách yêu cầu giới hạn đó.

### Ca E: chứng chỉ CA bị dùng như chứng chỉ chủ thể

Tạo một chứng chỉ CA có Basic Constraints cho phép ký chứng chỉ, rồi thử dùng trực tiếp trong vai trò danh tính người dùng hoặc máy chủ. Hệ thống cần áp dụng đúng profile và mục đích; không chấp nhận chỉ vì chuỗi CA hợp lệ.

## 10. Kiểm thử kết hợp nhiều lỗi

Sau khi từng điều kiện đã được kiểm thử độc lập, cần thử một số trường hợp kết hợp để xác nhận hệ thống không có đường đi vòng qua một kiểm tra bắt buộc. Tuy nhiên, các ca kết hợp không thay thế ca đơn điều kiện vì nguyên nhân từ chối có thể bị che khuất.

Ví dụ:

| Ca | Các lỗi được kết hợp | Điều cần xác minh |
|---|---|---|
| COMBO-01 | Hết hạn và sai danh tính | Hệ thống vẫn từ chối; log có thể ghi nhiều lỗi hoặc lỗi ưu tiên theo thiết kế |
| COMBO-02 | Bị thu hồi và sai CA | Không chấp nhận chứng chỉ; không nhầm trạng thái CA với trạng thái thu hồi |
| COMBO-03 | Đúng CA nhưng sai EKU và sai SAN | Cả mục đích và danh tính đều không được bỏ qua |
| COMBO-04 | CA trung gian không được phép và dữ liệu OCSP không khả dụng | Chính sách CA và trạng thái không xác minh được đều không tạo ra chấp nhận ngoài ý muốn |
| COMBO-05 | Chứng chỉ hợp lệ nhưng principal bị vô hiệu hóa | Từ chối theo trạng thái chủ thể hoặc chính sách truy cập |

Nếu hệ thống chỉ hiển thị một lỗi, cần lưu thêm log nội bộ để hiểu thứ tự kiểm tra. Mục tiêu không phải ép hệ thống báo mọi lỗi trong một thông điệp công khai; mục tiêu là chứng minh không có trường hợp chứng chỉ sai được chấp nhận.

## 11. Ma trận kiểm thử tổng hợp

Ma trận sau có thể dùng làm bộ ca cơ bản cho một dịch vụ xác thực chứng chỉ. Cần điều chỉnh theo giao thức, profile và yêu cầu thực tế.

| ID | Thay đổi so với chứng chỉ hợp lệ | Kết quả mong đợi | Bằng chứng chính |
|---|---|---|---|
| POS-01 | Không có thay đổi | Chấp nhận xác thực; quyền vẫn được đánh giá riêng | Chain, thời hạn, trạng thái, danh tính và profile hợp lệ |
| TIME-01 | `notAfter` trong quá khứ | Từ chối hết hạn | Thời điểm hiện tại và `notAfter` |
| TIME-02 | `notBefore` trong tương lai | Từ chối chưa có hiệu lực | Thời điểm hiện tại và `notBefore` |
| TIME-03 | Đồng hồ lệch ngoài dung sai | Hành vi đúng chính sách thời gian | Nguồn thời gian và độ lệch |
| REV-01 | Serial nằm trong CRL đúng CA | Từ chối revoked | CRL, issuer, serial và chữ ký CRL |
| REV-02 | OCSP trả về revoked cho CertID đúng | Từ chối revoked | CertID, responder, chữ ký và thời điểm phản hồi |
| REV-03 | CRL/OCSP quá cũ | Xử lý theo chính sách stale | `thisUpdate`, `nextUpdate` hoặc mốc tương ứng |
| REV-04 | Nguồn trạng thái không khả dụng | Fail policy/cache/ngoại lệ đúng cấu hình | Lỗi truy vấn và quyết định chính sách |
| ID-01 | SAN DNS không khớp tên đích | Từ chối hostname mismatch | Tên đích và SAN DNS |
| ID-02 | SAN IP không khớp địa chỉ đích | Từ chối identity mismatch | Địa chỉ đích và SAN IP |
| ID-03 | URI hoặc principal không ánh xạ được | Từ chối hoặc chờ đăng ký | Namespace và kết quả registry |
| ID-04 | Đúng tên nhưng sai tenant | Từ chối sai phạm vi | Tenant trong yêu cầu và tenant đã xác minh |
| CA-01 | Root CA không được tin cậy | Từ chối đường dẫn | Chain và trust store |
| CA-02 | Intermediate không được phép | Từ chối theo ràng buộc CA | Đường dẫn và policy CA |
| CA-03 | CA cùng DN nhưng khóa khác | Từ chối CA không được tin cậy | Fingerprint/khóa CA và trust anchor |
| CA-04 | CA bị loại khỏi trust store | Từ chối kết nối mới | Cấu hình trust sau thay đổi |
| USE-01 | Chỉ có serverAuth nhưng dùng làm client | Từ chối sai mục đích | EKU và vai trò yêu cầu |
| USE-02 | Chỉ có clientAuth nhưng dùng làm server | Từ chối sai mục đích | EKU và vai trò yêu cầu |
| USE-03 | KU không đáp ứng profile | Từ chối sai Key Usage | KU và yêu cầu thao tác |
| USE-04 | Certificate Policy/profile không được phép | Từ chối theo policy | Policy OID/profile và cấu hình dịch vụ |
| AUTH-01 | Bằng chứng khóa riêng không hợp lệ | Từ chối xác thực | Lỗi chữ ký/proof-of-possession |
| AUTHZ-01 | Chứng chỉ và danh tính hợp lệ nhưng thiếu quyền | Từ chối hành động | Principal, tài nguyên, hành động và policy |

### Tiêu chí bao phủ

- Mỗi nhóm lỗi có ít nhất một ca độc lập.
- Có ca hợp lệ làm đối chứng cho cùng luồng.
- Có kiểm thử cả `notBefore` và `notAfter`.
- Có kiểm thử CRL, OCSP, dữ liệu cũ và trạng thái không xác định nếu hệ thống hỗ trợ.
- Có kiểm thử SAN theo từng loại định danh được sử dụng.
- Có kiểm thử CA không tin cậy và CA tin cậy nhưng không được phép cho phạm vi.
- Có kiểm thử cả KU và EKU theo profile thực tế.
- Có ca xác thực thành công nhưng cấp quyền thất bại.

## 12. Quy trình chạy một ca kiểm thử

Để kết quả có thể lặp lại, mỗi ca nên theo một quy trình thống nhất.

1. **Đọc yêu cầu:** xác định điều kiện bảo mật cần chứng minh và chính sách áp dụng.
2. **Chọn mẫu:** chọn chứng chỉ thử nghiệm có đúng một thuộc tính khác biệt chính.
3. **Kiểm tra đầu vào:** ghi fingerprint, issuer, serial, Subject, SAN, KU/EKU, thời hạn và trạng thái.
4. **Xác nhận môi trường:** kiểm tra trust store, nguồn thời gian, CRL/OCSP, cache và mục tiêu kết nối.
5. **Chạy ca đối chứng:** xác nhận mẫu hợp lệ hoạt động trong cùng môi trường.
6. **Thực hiện ca âm:** gửi mẫu sai qua đúng luồng xác thực cần kiểm tra.
7. **Quan sát kết quả:** ghi nhận phản hồi giao thức, trạng thái phiên và hành động được phép hay bị chặn.
8. **Kiểm tra log:** xác định lớp từ chối, chứng chỉ liên quan và chính sách được áp dụng.
9. **Đối chiếu mong đợi:** đánh giá PASS/FAIL dựa trên cả kết quả lẫn lý do.
10. **Khôi phục:** xóa dữ liệu thử nghiệm tạm thời, làm mới cache nếu cần và xác nhận môi trường trở về trạng thái ban đầu.
11. **Lưu bằng chứng:** lưu cấu hình liên quan, mốc thời gian, log đã lọc dữ liệu nhạy cảm và kết luận.

Không nên chạy nhiều thay đổi cấu hình cùng lúc. Nếu một ca yêu cầu thay trust store hoặc nguồn thu hồi, hãy ghi lại cấu hình trước/sau và chỉ thay đổi trong miền thử nghiệm.

## 13. Đánh giá kết quả: từ chối đúng và từ chối sai

Một kết nối thất bại không tự động có nghĩa kiểm soát chứng chỉ đã hoạt động. Có thể handshake thất bại do lỗi mạng, thuật toán không tương thích, sai cấu hình giao thức, khóa riêng không đọc được hoặc máy chủ không sẵn sàng.

### Khi nào ca kiểm thử PASS?

Ca kiểm thử âm PASS khi:

- Chứng chỉ bị từ chối trước khi được dùng để tạo quyền truy cập.
- Nguyên nhân từ chối phù hợp với điều kiện đang thử.
- Không tạo phiên hoặc token có quyền ngoài mong đợi.
- Log nội bộ nhận diện đúng chứng chỉ và lớp kiểm tra.
- Ca đối chứng vẫn thành công trong cùng môi trường.

### Khi nào ca kiểm thử FAIL?

- Chứng chỉ sai được chấp nhận.
- Hệ thống chỉ cảnh báo nhưng vẫn cấp quyền khi chính sách yêu cầu từ chối.
- Chứng chỉ bị thu hồi vẫn được chấp nhận do cache quá cũ ngoài giới hạn.
- Danh tính sai được ánh xạ đến principal khác.
- Chứng chỉ sai mục đích được chấp nhận trong vai trò không phù hợp.
- Không thể xác định nguyên nhân vì log thiếu hoặc sai lệch.
- Hệ thống từ chối mọi chứng chỉ, kể cả mẫu hợp lệ, nên không chứng minh được kiểm tra cụ thể.

### Khi nào kết quả là BLOCKED hoặc INCONCLUSIVE?

Nếu môi trường thử nghiệm không truy cập được responder, thiếu CA trung gian, đồng hồ không đáng tin hoặc log không thể thu thập, không nên tự ghi PASS. Đánh dấu ca là BLOCKED/INCONCLUSIVE, ghi rõ điều kiện chưa được kiểm chứng và chạy lại sau khi môi trường sẵn sàng.

## 14. Log và bằng chứng cần thu thập

Bằng chứng cần đủ để người khác hiểu mẫu nào đã được thử, bên xác thực đã đánh giá nó như thế nào và kết quả cuối cùng ra sao.

### Thông tin chứng chỉ

- Fingerprint của chứng chỉ.
- Issuer hoặc định danh CA phát hành.
- Serial number trong phạm vi CA.
- Subject và các SAN liên quan.
- `notBefore` và `notAfter`.
- Key Usage, Extended Key Usage và Certificate Policies nếu có.
- Kết quả xây dựng đường dẫn và trust anchor được chọn.

### Thông tin trạng thái

- Nguồn CRL/OCSP được truy vấn.
- Issuer và CertID/serial được kiểm tra.
- Trạng thái trả về: good, revoked, unknown hoặc lỗi truy vấn.
- Thời điểm tạo/cập nhật và giới hạn độ mới.
- Kết quả xác minh chữ ký CRL/OCSP và responder.
- Thông tin cache nếu dữ liệu trạng thái được lấy từ cache.

### Thông tin phiên và chính sách

- Mã ca kiểm thử và mã yêu cầu/phiên.
- Vai trò chứng chỉ đang được kiểm tra: server, client, user, device hoặc workload.
- Danh tính mục tiêu và kết quả so khớp.
- Mục đích yêu cầu và profile được áp dụng.
- Kết quả proof-of-possession nếu có.
- Kết quả cuối cùng và mã lý do từ chối.
- Có hay không phiên, token hoặc quyền truy cập được tạo.
- Phiên bản cấu hình và chính sách tại thời điểm chạy.

Không ghi khóa riêng, bí mật phiên, token truy cập hoặc dữ liệu cá nhân không cần thiết vào báo cáo. Nếu cần chia sẻ chứng chỉ hoặc log, hãy loại bỏ dữ liệu nhạy cảm và tuân thủ quyền truy cập của môi trường.

## 15. Các lỗi trong thiết kế bộ kiểm thử

| Lỗi | Vì sao không đủ tin cậy | Cách cải thiện |
|---|---|---|
| Chỉ có ca âm, không có ca hợp lệ | Không biết hệ thống có lỗi nền hay không | Thêm ca đối chứng dùng cùng luồng |
| Một chứng chỉ chứa nhiều lỗi | Không xác định được kiểm tra nào đã từ chối | Tách ca đơn điều kiện trước |
| Dùng CRL của CA khác | Không kiểm tra đúng phạm vi thu hồi | Gắn CRL với đúng CA phát hành |
| Chỉ kiểm tra serial | Có thể nhầm chứng chỉ từ CA khác | Ghi và kiểm tra Issuer/CA cùng serial |
| Không kiểm tra thời gian | Kết quả hết hạn hoặc chưa hiệu lực không đáng tin | Ghi đồng hồ và mốc thời gian của chứng chỉ |
| Chỉ kiểm tra Subject CN | Bỏ qua SAN hoặc loại định danh yêu cầu | So khớp theo profile và loại SAN |
| Không kiểm tra mục đích | Chứng chỉ sai vai trò vẫn có thể được chấp nhận | Tạo ca KU/EKU riêng |
| Chỉ kiểm tra CA không tin cậy | Bỏ sót CA được tin nhưng sai phạm vi | Thêm ca CA trung gian/namespace/profile không được phép |
| Chỉ nhìn thông báo phía client | Có thể nhầm lỗi mạng với lỗi chứng chỉ | Đối chiếu log bên xác thực |
| Không kiểm tra phiên sau khi từ chối | Có thể vẫn tạo token hoặc quyền ở thành phần khác | Kiểm tra toàn bộ kết quả truy cập |
| Không làm mới cache | Kết quả không phản ánh trạng thái mới | Kiểm soát cache và ghi tuổi dữ liệu |
| Ghi PASS chỉ vì kết nối thất bại | Lỗi có thể không liên quan đến điều kiện thử | Xác nhận đúng nguyên nhân và ca đối chứng |

## 16. Ví dụ thực hành tổng hợp

Một dịch vụ thử nghiệm xác thực client bằng chứng chỉ X.509. Dịch vụ yêu cầu chứng chỉ được cấp bởi CA đối tác đã phê duyệt, còn hiệu lực, chưa bị thu hồi, chứa định danh workload trong SAN URI và có mục đích client authentication theo profile.

### Chuẩn bị

Tạo một mẫu hợp lệ `CLIENT-BASE` và các bản thử nghiệm, mỗi bản chỉ thay đổi một điều kiện:

| Mẫu | Thay đổi |
|---|---|
| CLIENT-BASE | Mọi điều kiện đều hợp lệ |
| CLIENT-EXPIRED | `notAfter` đã qua |
| CLIENT-REVOKED | Serial được đưa vào CRL/OCSP revoked của CA phát hành |
| CLIENT-WRONG-ID | SAN URI thuộc workload khác |
| CLIENT-UNTRUSTED-CA | Được ký bởi CA ngoài trust store |
| CLIENT-WRONG-EKU | EKU không cho phép client authentication |

### Thực hiện và đánh giá

1. Gửi `CLIENT-BASE`; xác nhận chứng chỉ được xác minh và ánh xạ đến đúng principal thử nghiệm.
2. Gửi `CLIENT-EXPIRED`; xác nhận bị từ chối do thời hạn.
3. Gửi `CLIENT-REVOKED`; xác nhận nguồn trạng thái đúng CA trả về revoked và dịch vụ từ chối.
4. Gửi `CLIENT-WRONG-ID`; xác nhận chuỗi vẫn hợp lệ nhưng ánh xạ danh tính thất bại.
5. Gửi `CLIENT-UNTRUSTED-CA`; xác nhận không xây dựng được đường dẫn đến trust anchor được phép.
6. Gửi `CLIENT-WRONG-EKU`; xác nhận chứng chỉ không phù hợp mục đích client.
7. Sau mỗi ca, kiểm tra không có phiên hoặc quyền được tạo ngoài mong đợi.
8. Lưu log và khôi phục dữ liệu thử nghiệm.

### Bảng kết quả mẫu

| Mẫu | Kết quả mong đợi | Kết quả quan sát | Đánh giá |
|---|---|---|---|
| CLIENT-BASE | Chấp nhận xác thực | Ghi kết quả thực tế | PASS nếu principal đúng và quyền đúng |
| CLIENT-EXPIRED | Từ chối hết hạn | Ghi mã/log thực tế | PASS nếu đúng lớp thời hạn |
| CLIENT-REVOKED | Từ chối revoked | Ghi CRL/OCSP và log | PASS nếu đúng serial/CA |
| CLIENT-WRONG-ID | Từ chối sai danh tính | Ghi SAN và mục tiêu | PASS nếu không ánh xạ nhầm |
| CLIENT-UNTRUSTED-CA | Từ chối CA | Ghi đường dẫn và trust anchor | PASS nếu đúng lỗi tin cậy |
| CLIENT-WRONG-EKU | Từ chối sai mục đích | Ghi KU/EKU và profile | PASS nếu đúng lỗi mục đích |

Bảng này là mẫu ghi kết quả, không phải kết quả đã thực thi. Người kiểm thử cần điền dữ liệu quan sát được từ môi trường thực tế.

## 17. Kiểm thử theo giao thức và vai trò

Các nguyên tắc chung cần được áp dụng đúng với vai trò chứng chỉ trong từng giao thức.

### Xác thực máy chủ

Khi client xác minh máy chủ, ca sai danh tính cần thay đổi tên đích nhưng giữ CA, thời hạn, trạng thái và EKU phù hợp. Kết quả mong đợi là client từ chối máy chủ có chứng chỉ không đại diện cho tên đích. Một CA được tin cậy không thay thế việc xác minh hostname hoặc danh tính server.

### Xác thực client

Khi server xác minh client, ca sai danh tính cần dùng một SAN hoặc principal không được ánh xạ đến client được phép. Kết quả mong đợi là server từ chối trước khi cấp quyền. Cần kiểm tra cả trạng thái tài khoản nếu chính sách yêu cầu.

### Xác thực peer hoặc thiết bị

Trong VPN, mạng truy cập hoặc giao thức thiết bị, cần xác minh định danh peer/thiết bị theo đúng profile. Chứng chỉ có thể hợp lệ nhưng không thuộc thiết bị đang được đăng ký, tenant hoặc nhóm được phép. Hệ thống phải từ chối hoặc giới hạn quyền theo chính sách.

### Chứng chỉ SSH

Nếu kiểm thử chứng chỉ SSH theo định dạng riêng, hãy kiểm tra principal, thời hạn, CA host/user và các ràng buộc theo cơ chế SSH được triển khai. Không áp dụng máy móc các trường SAN, EKU, CRL hoặc OCSP của X.509 cho chứng chỉ SSH. Mục tiêu của bài học vẫn là cùng một nguyên tắc: kiểm tra đúng định danh, nguồn phát hành, thời hạn, trạng thái và mục đích trong định dạng của giao thức.

## 18. Tiêu chí nghiệm thu bộ kiểm thử

Bộ kiểm thử có thể được xem là đủ cơ bản khi đáp ứng các tiêu chí sau:

1. Có tài liệu nêu rõ mục tiêu, phạm vi và profile chứng chỉ được kiểm tra.
2. Có mẫu hợp lệ làm đối chứng.
3. Có ca độc lập cho hết hạn và chưa có hiệu lực.
4. Có ca độc lập cho revoked, stale và không thể xác minh trạng thái.
5. Có ca sai danh tính cho các loại định danh thực sự được sử dụng.
6. Có ca CA không tin cậy và CA không được phép theo phạm vi.
7. Có ca sai Key Usage, Extended Key Usage hoặc profile.
8. Mỗi ca có kết quả mong đợi và tiêu chí PASS/FAIL rõ ràng.
9. Log phân biệt đúng lớp từ chối và chứng chỉ liên quan.
10. Không tạo phiên, token hoặc quyền truy cập khi chứng chỉ bị từ chối.
11. Có kiểm thử kết hợp sau khi các ca đơn đã đạt.
12. Có quy trình khôi phục và lưu bằng chứng an toàn.

Nếu thiếu log hoặc không kiểm soát được nguồn trạng thái, cần ghi nhận hạn chế và không tuyên bố đã kiểm chứng đầy đủ phần đó. Kết quả của bộ kiểm thử phản ánh cấu hình và thời điểm chạy; thay đổi trust store, CA, profile, chính sách hoặc giao thức có thể yêu cầu chạy lại.

## 19. Những điều cần ghi nhớ

Kiểm thử từ chối chứng chỉ cần chứng minh từng điều kiện bắt buộc được thực thi độc lập. Chứng chỉ hết hạn hoặc chưa có hiệu lực phải bị từ chối theo mốc thời gian; chứng chỉ bị thu hồi phải bị từ chối theo trạng thái của đúng CA; trạng thái `unknown` hoặc nguồn không khả dụng phải được xử lý theo chính sách rõ ràng. Chứng chỉ có danh tính không khớp phải bị từ chối dù chữ ký CA hợp lệ. Chứng chỉ từ CA không được tin cậy hoặc CA không được phép cho phạm vi phải bị từ chối. Chứng chỉ sai Key Usage, Extended Key Usage hoặc profile không được sử dụng sai mục đích.

Một bộ kiểm thử đáng tin cậy có ca hợp lệ làm đối chứng, thay đổi một điều kiện chính ở mỗi ca âm, kiểm tra đúng lý do từ chối và xác nhận không có phiên hoặc quyền ngoài mong đợi. Cần lưu fingerprint, issuer, serial, thời hạn, SAN, KU/EKU, dữ liệu thu hồi, trust path, thời gian và log liên quan. Khi kiểm thử theo giao thức, phải áp dụng đúng định dạng chứng chỉ và quy tắc danh tính của giao thức đó.

Kết nối thất bại chỉ là dấu hiệu ban đầu. Chỉ đánh giá PASS khi bằng chứng cho thấy hệ thống từ chối đúng lớp, đúng chứng chỉ và đúng chính sách. Cách kiểm thử này giúp phát hiện lỗ hổng xác minh, tránh nhầm lỗi môi trường với lỗi bảo mật và tạo cơ sở kiểm toán có thể tái lập.
