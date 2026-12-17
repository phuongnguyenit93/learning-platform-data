# Quản lý môi trường staging và duy trì tương đồng với production

> **Trọng tâm bài học:** Đánh giá mức tương đồng staging bằng cách đối chiếu đúng ứng viên với đường cơ sở đích và bằng chứng có phạm vi. **Nguyên tắc cốt lõi:** Giữ tương đồng ở hành vi cần chứng minh nhưng tách biệt dữ liệu, danh tính và tác dụng phụ; ngoại lệ đã duyệt không được dùng để che sai lệch khác hoặc thay cho quyết định phát hành.

## Mục tiêu học tập

Staging là môi trường tiền sản xuất dùng để đánh giá một ứng viên phát hành trước khi xem xét sử dụng cho người dùng thật. Giá trị của staging không nằm ở việc trang chủ mở được, mà ở khả năng trả lời: **bằng chứng thu được ở đây dự báo được điều gì về ứng viên trong môi trường đích?**

Trong phát triển ứng dụng Python, câu hỏi này liên quan đồng thời đến interpreter, phụ thuộc, cơ sở dữ liệu, API, tiến trình WSGI hoặc ASGI, tác vụ nền, kiểm thử và gói phát hành. Một môi trường có cùng mã nguồn nhưng khác trình điều khiển cơ sở dữ liệu, cách chạy worker hoặc cấu hình bảo mật vẫn có thể cho kết quả gây hiểu nhầm.

Sau bài học, người học có thể:

- Phân biệt tương đồng hành vi với việc dùng chung tài nguyên.
- Lập đường cơ sở cho môi trường đích và phân loại sai lệch có chủ đích, ngoài ý muốn, hoặc chưa đủ bằng chứng.
- Đọc hồ sơ môi trường Python và đánh giá giới hạn của kết quả kiểm thử.
- Viết biên bản ngoại lệ có chủ sở hữu, thời hạn và điều kiện xem xét lại.
- Đưa ra quyết định rà soát dựa trên hồ sơ, không suy diễn rằng một lần kiểm thử thành công là sự cho phép phát hành.

**Phạm vi thực hành:** toàn bộ tình huống trong bài là hồ sơ tổng hợp do nhóm học tập giả định tự sở hữu. Bài chỉ phân tích tài liệu ngoại tuyến, không yêu cầu tạo môi trường, chạy mã, gọi API, gửi thông báo, kết nối dịch vụ hoặc thực hiện triển khai. Không sử dụng bản sao production, dữ liệu người thật hay giá trị bí mật. Các mã như `ART-A`, `PY-A`, `DATA-S1` chỉ là nhãn của hồ sơ giả lập, không phải định danh có thể sử dụng trong hệ thống thật.

## 1. Hai yêu cầu phải tồn tại cùng nhau

### 1.1. Tương đồng để kết quả kiểm thử có ý nghĩa

Tương đồng môi trường, hay *environment parity*, là duy trì những đặc tính có ảnh hưởng đến hành vi của ứng dụng đủ gần với môi trường đích. Không nên hiểu là mọi byte, mọi tài nguyên hoặc mọi thông số đều giống nhau.

The Twelve-Factor App nhấn mạnh việc thu hẹp khoảng cách giữa phát triển, staging và production, đặc biệt là loại và phiên bản của các dịch vụ phụ trợ. Một lớp ORM không xóa hết khác biệt giữa các hệ quản trị dữ liệu. [Nguồn: Dev/prod parity](https://12factor.net/dev-prod-parity).

Ví dụ về các đặc tính cần quan tâm:

- Cùng hợp đồng API nhưng khác cách tuần tự hóa thời gian có thể làm sai dữ liệu.
- Cùng hàm Python nhưng chạy trong tiến trình worker riêng có thể lộ lỗi giao dịch hoặc nhập module mà chế độ gọi trực tiếp che khuất.
- Cùng số phiên bản ứng dụng nhưng khác phụ thuộc nhị phân có thể làm thay đổi khả năng khởi động.
- Cùng cấu hình timeout nhưng tài nguyên và tải khác nhau có thể tạo ra độ trễ khác nhau.

### 1.2. Cô lập để thử nghiệm không tác động người thật

Tương đồng không phải là dùng chung cơ sở dữ liệu, hàng đợi hay thông tin xác thực. Staging cần ranh giới riêng cho dữ liệu, danh tính, quyền truy cập và tác dụng phụ.

Một cách diễn đạt dễ nhớ:

> Giữ tương đồng ở hợp đồng và hành vi cần chứng minh; giữ tách biệt ở dữ liệu, danh tính và phạm vi tác động.

| Thành phần | Nên tương đồng ở đâu? | Phải tách biệt ở đâu? |
| --- | --- | --- |
| Cơ sở dữ liệu | Hệ quản trị, khả năng cần dùng, schema mục tiêu, quy tắc giao dịch | Dữ liệu, tài khoản, quyền, bản lưu và vòng đời lưu trữ |
| Hàng đợi | Cơ chế xác nhận, thứ tự cần bảo đảm, retry và xử lý trùng | Tài nguyên hàng đợi, danh tính worker, tập thông điệp |
| Lưu trữ tệp | Quy tắc tên, kiểu nội dung, giới hạn kích thước | Tập tệp, vùng lưu, danh tính truy cập |
| Gửi thông báo | Hợp đồng yêu cầu, lỗi và retry | Không gửi đến người thật; hồ sơ bài học chỉ mô tả nơi ghi nhận giả lập |
| Quan sát hệ thống | Quy tắc ghi lỗi, phân loại sự kiện, cách liên kết yêu cầu | Nhãn môi trường, quyền xem và nơi tiếp nhận, tránh lẫn cảnh báo |
| Xác thực | Loại cơ chế và các tình huống từ chối cần đánh giá | Danh tính, khóa, phiên đăng nhập và phạm vi quyền |

Chỉ khác tên môi trường chưa chứng minh được sự cô lập. Cũng không thể kết luận “an toàn vì dùng venv”: venv tách tập gói Python, không tự tách dữ liệu, mạng hoặc quyền của tiến trình.

## 2. So sánh với production nào?

Một ứng viên có thay đổi schema hoặc nâng phiên bản thư viện sẽ khác production hiện tại một cách hợp lệ. Vì vậy, cần ba hồ sơ riêng:

1. **Hiện trạng đã ghi nhận:** mô tả phiên bản production đang được tài liệu hóa, không chứa dữ liệu hay bí mật.
2. **Đường cơ sở đích:** đặc tính dự kiến của ứng viên sau thay đổi đã được xem xét.
3. **Quan sát staging:** bằng chứng về ứng viên trong môi trường tiền sản xuất.

So sánh chính là **quan sát staging với đường cơ sở đích**. Chênh lệch giữa đường cơ sở đích và hiện trạng phải truy ngược được về thay đổi dự kiến. Nếu chỉ so staging với hiện trạng, nhóm có thể báo sai rằng nâng phiên bản đã được dự kiến là lỗi; nếu bỏ qua hiện trạng hoàn toàn, nhóm lại dễ quên tính tương thích trong giai đoạn chuyển tiếp.

Đường cơ sở cần có phiên bản, chủ sở hữu, thời điểm xem xét và phạm vi áp dụng. Không sửa đường cơ sở chỉ để làm báo cáo sai lệch chuyển sang màu xanh. Thay đổi đường cơ sở cũng là một quyết định cần ghi lý do và người chịu trách nhiệm.

Một mô hình quyết định đơn giản:

```text
Hồ sơ hiện trạng + thay đổi dự kiến
                 |
                 v
        Đường cơ sở đích có phiên bản
                 |
                 v
  Đối chiếu quan sát staging và bằng chứng
                 |
                 v
   Tương đồng / Khác biệt được duyệt / Sai lệch / Chưa biết
                 |
                 v
  Biên bản: kết luận trong phạm vi nào, còn thiếu điều gì
```

Đây là sơ đồ đọc hồ sơ, không phải luồng tự động triển khai.

Sơ đồ Mermaid sau làm rõ nhánh dừng khi chưa đủ bằng chứng hoặc có vấn đề về cô lập; tất cả các bước đều là đọc và ghi hồ sơ giả định ngoại tuyến.

```mermaid
flowchart TD
    A["Hiện trạng và thay đổi dự kiến"] --> B["Đường cơ sở đích có phiên bản"]
    B --> C["Đối chiếu hồ sơ staging của đúng ứng viên"]
    C --> D{"Bằng chứng cô lập có đầy đủ và nhất quán?"}
    D -->|Không| E["Dừng kết luận sẵn sàng, ghi điểm chưa biết hoặc vi phạm"]
    D -->|Có| F["Phân loại tương đồng, sai lệch và ngoại lệ"]
    F -->|Tương đồng có bằng chứng| I["Ghi phạm vi và giới hạn kết luận"]
    F -->|Sai lệch hoặc chưa biết| H["Ghi mục tồn đọng cùng vai trò phụ trách"]
    F -->|Viện dẫn ngoại lệ| G{"Ngoại lệ đúng phạm vi và còn hiệu lực?"}
    G -->|Không| H
    G -->|Có| I
    E --> J["Biên bản rà soát, không cấp phép triển khai"]
    H --> J
    I --> J
```

Nhánh “Có” ở bước xem ngoại lệ chỉ áp dụng cho thuộc tính được ngoại lệ bao phủ. Các sai lệch chưa được duyệt khác vẫn phải xuất hiện trong biên bản.

## 3. Lập ma trận tương đồng cho ứng dụng Python

Không phải mọi trường đều có cùng mức rủi ro. Ma trận dưới đây là khung đề xuất để nhóm lựa chọn tiêu chí cho ứng dụng của mình, không phải cấu hình triển khai.

| Nhóm | Điều cần ghi nhận | Vì sao có thể ảnh hưởng kết quả? | Cách đánh giá qua hồ sơ |
| --- | --- | --- | --- |
| Interpreter | Triển khai Python, phiên bản đầy đủ, chế độ biên dịch liên quan | Khác hành vi hoặc khả năng dùng thư viện | Đối chiếu hồ sơ runtime đã định danh |
| Hệ nền | Hệ điều hành, kiến trúc CPU, thư viện hệ thống liên quan | Wheel và phần mở rộng native có thể khác | Kiểm tra hồ sơ nền tảng và tập tạo tác tương ứng |
| Phụ thuộc | Tập phụ thuộc đã giải quyết, phụ thuộc bắc cầu, extras, dấu vết kiểm chứng tạo tác | Cùng mã ứng dụng chưa chắc cùng thư viện | So khớp manifest; không chỉ nhìn phụ thuộc trực tiếp |
| Tạo tác ứng dụng | Định danh nội dung, mã nguồn liên quan, hồ sơ build | Build lại có thể tạo ra đầu vào khác | Liên kết đúng tạo tác với bằng chứng đánh giá |
| Máy chủ web | Loại WSGI/ASGI, phiên bản, mô hình tiến trình, giới hạn liên quan | Vòng đời, đồng thời, timeout và tài nguyên khác nhau | Đối chiếu hồ sơ chế độ chạy, không chỉ tên framework |
| Dữ liệu | Schema, ràng buộc, collation, múi giờ, tập tình huống | Query, sắp xếp, giao dịch và chuyển đổi thời gian có thể khác | So schema và đặc tả tập dữ liệu tổng hợp |
| Dịch vụ phụ trợ | Loại, phiên bản, khả năng, cấu hình ảnh hưởng nghiệp vụ | Cache, broker và DB không thể hoán đổi chỉ nhờ adapter | Đánh dấu riêng tương đồng hợp đồng và tương đồng thực thi |
| Tác vụ nền | Phiên bản mã, payload, retry, xác nhận, lịch và quyền | Công việc có thể mất, trùng, chạy sai phiên bản hoặc sai nơi | Đọc hồ sơ web và worker như hai thành phần liên quan |
| Cấu hình ứng dụng | Schema cấu hình, giá trị không nhạy cảm quan trọng, cờ tính năng | Cờ bật tắt có thể thay đổi hoàn toàn đường đi mã | So cấu hình hiệu lực đã làm sạch, không chỉ tệp mẫu |
| Quan sát và an toàn | Hợp đồng log, giới hạn dữ liệu được ghi, nhãn môi trường, chính sách truy cập | Dễ bỏ sót lỗi hoặc trộn sự kiện giữa các môi trường | Đọc hồ sơ phân tách và mẫu sự kiện tổng hợp |

### 3.1. Tập phụ thuộc giống nhau vẫn chưa đủ

Cố định phiên bản gói là cần thiết, nhưng không tự chứng minh hai môi trường giống nhau. Cần biết tạo tác nào được chọn cho nền tảng nào, có extras nào, có phụ thuộc native nào và bản build nào thực sự là đối tượng được đánh giá.

Tài liệu Python 3.13 mô tả venv là môi trường có tập gói riêng, có thể tạo lại và không được coi là thư mục để di chuyển hay sao chép sang nơi khác. Vì vậy, mô hình quản lý phù hợp là ghi nhận đầu vào để tái tạo môi trường, không coi việc chép thư mục venv là bằng chứng parity. Đây là tham chiếu hành vi của Python 3.13, không phải yêu cầu chọn phiên bản đó cho mọi dự án. [Nguồn: Python 3.13, venv](https://docs.python.org/3.13/library/venv.html).

### 3.2. Cùng ứng viên, không chỉ cùng nhãn

Một tag hoặc tên phiên bản do nhóm đặt có thể không đủ để định danh nội dung. Với ứng dụng đóng gói bằng image, Docker phân biệt tag có thể thay đổi với digest gắn với nội dung; image đa nền tảng còn có lớp index và các manifest theo nền tảng. Do đó hồ sơ cần nêu rõ đối tượng và nền tảng đang được so sánh. Digest không tự chứng minh tạo tác an toàn, cấu hình đúng hoặc dữ liệu đã tách biệt. [Nguồn: Docker, Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/).

Với ứng dụng không dùng image, vẫn cần định danh nội dung gói phát hành và tập phụ thuộc tương ứng. Nguyên tắc đề xuất là đánh giá đúng ứng viên sẽ được xem xét tiếp, thay vì build lại một ứng viên khác rồi dựa vào kết quả cũ. Bất kỳ thay đổi nào ở mã, phụ thuộc hoặc cấu hình có ý nghĩa đều cần được đánh giá lại theo tác động.

## 4. Quản lý cấu hình mà không mang bí mật sang staging

Có thể chia cấu hình thành ba lớp:

- **Hợp đồng chung:** tên trường, kiểu, trường bắt buộc, ràng buộc hợp lệ, quy tắc xử lý khi thiếu cấu hình.
- **Hành vi mục tiêu:** cờ tính năng, timeout và giới hạn ảnh hưởng đường đi nghiệp vụ. Những khác biệt ở đây phải được giải thích.
- **Danh tính môi trường:** tài nguyên, thông tin xác thực và khóa riêng. Các giá trị này không được đồng nhất giữa staging và production.

Bài học không yêu cầu xem hay so sánh giá trị bí mật. Hồ sơ chỉ cần ghi nhận các phát biểu đã được kiểm chứng bởi người có trách nhiệm, chẳng hạn “danh tính thuộc staging”, “quyền giới hạn cho dữ liệu tổng hợp”, “không dùng chung với production”, cùng trạng thái và mã bằng chứng. Không đưa mật khẩu, token, khóa, chuỗi kết nối, bản chụp biến môi trường hoặc hash suy ra từ bí mật vào báo cáo parity.

Một tệp cấu hình mẫu có trường bắt buộc không có nghĩa cấu hình hiệu lực đã nhận đúng trường đó. Mặc định trong thư viện, giá trị kế thừa, cờ tính năng và cấu hình của worker có thể tạo ra khác biệt. Khi đọc hồ sơ, cần hỏi cấu hình nào có hiệu lực, cấu hình đó gắn với ứng viên nào và bằng chứng còn giá trị hay không.

Ví dụ riêng với Django 5.2: checklist chính thức yêu cầu không bật debug ở production, không dùng lại khóa bí mật production ở nơi khác và phân biệt máy chủ phát triển với máy chủ WSGI/ASGI phù hợp production. Trong thiết kế staging, nên đánh giá chế độ xử lý lỗi và máy chủ theo mục tiêu tương đồng, nhưng vẫn giữ khóa riêng. Không cần biết giá trị khóa để đánh giá nguyên tắc tách biệt đó. [Nguồn: Django 5.2, Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

Các chi tiết trên không thay thế việc đọc tài liệu đúng phiên bản của framework và công cụ mà dự án thực sự dùng.

## 5. Dữ liệu tổng hợp: giống tình huống, không giống danh tính

Tập dữ liệu staging phải có nguồn gốc rõ ràng và vòng đời riêng. Trong phạm vi bài này, chỉ dùng dữ liệu được sáng tạo từ đặc tả bài toán; không lấy mẫu, xuất, nhân bản hay biến đổi dữ liệu production.

Tính đại diện có thể được thiết kế bằng những ca như:

- Trường rỗng hợp lệ và trường bắt buộc bị thiếu.
- Chuỗi Unicode tiếng Việt, độ dài sát giới hạn và ký tự cần xử lý đúng.
- Thời điểm ở biên ngày theo các múi giờ được ứng dụng hỗ trợ.
- Quan hệ nhiều cấp, ràng buộc duy nhất và đối tượng không tồn tại.
- Payload cũ và mới trong hợp đồng chuyển tiếp của tác vụ nền.
- Thông điệp trùng, trạng thái chưa hoàn tất và lỗi giả lập có kiểm soát.

Số dòng giống nhau không đồng nghĩa phân bố giống nhau. Tập nhỏ có thể chứng minh tính đúng đắn của một số quy tắc, nhưng chưa chứng minh được hiệu năng ở quy mô lớn. Nếu hồ sơ chỉ có dữ liệu tổng hợp nhỏ, kết luận phải giới hạn ở phạm vi đó.

Tách biệt còn bao gồm tệp đính kèm, chỉ mục tìm kiếm, cache, phiên đăng nhập, thông điệp hàng đợi, bản lưu và nhật ký. Dùng hai tài khoản ứng dụng khác nhau nhưng cùng một tập dữ liệu không đạt mục tiêu cô lập. Một tên tiền tố riêng cũng không đủ nếu hồ sơ quyền vẫn cho phép truy cập chéo.

## 6. Tác vụ nền và tích hợp: những chỗ parity thường bị đánh giá quá cao

### 6.1. Web và worker phải được nhìn cùng nhau

Nếu yêu cầu web tạo payload mới nhưng worker trong hồ sơ vẫn thuộc ứng viên cũ, việc kiểm thử giao diện thành công không chứng minh toàn bộ tác vụ đúng. Hồ sơ cần liên kết phiên bản web, worker, hợp đồng payload và trạng thái schema.

Gọi hàm tác vụ trực tiếp trong tiến trình web cũng không đại diện đầy đủ cho cơ chế hàng đợi. Bằng chứng đó chưa nói gì về xác nhận thông điệp, giao lại khi lỗi, trùng lặp hay xử lý sau khi worker gián đoạn. Không nhất thiết phải chứng minh tất cả mọi đặc tính trong một bài kiểm thử, nhưng phải ghi rõ đặc tính nào chưa được đánh giá.

Lịch tác vụ và các nơi phát sinh tác dụng phụ cần ranh giới riêng. Đối với bài học ngoại tuyến, hồ sơ chỉ ghi nhận tác vụ dự định làm gì và sự kiện giả lập nào sẽ được tạo ra; không có công việc thật được lên lịch hoặc gửi ra ngoài.

### 6.2. Mô phỏng không phải là chứng nhận dịch vụ thật

Một mô hình tích hợp luôn thành công ngay lập tức sẽ bỏ sót timeout, lỗi tạm thời, giới hạn tốc độ và phản hồi không hợp lệ. Có thể bổ sung các tình huống đó vào đặc tả tổng hợp, nhưng kết quả vẫn chỉ chứng minh hành vi trước mô hình đã mô tả.

Cần phân biệt ba mức bằng chứng:

| Mức | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Đọc hợp đồng và biên bản ngoại tuyến | Các trường, trạng thái và quy tắc có nhất quán trên giấy hay không | Mã thực thi tuân thủ hợp đồng |
| Kết quả từ mô phỏng đã ghi nhận | Ứng viên được mô tả xử lý các ca mô phỏng trong hồ sơ | Tương thích đầy đủ với dịch vụ hoặc hạ tầng thật |
| Bằng chứng tích hợp trong môi trường được phê duyệt | Những hành vi và điều kiện cụ thể đã được quan sát ở đó | Mọi tải, mọi lỗi và mọi trạng thái tương lai |

Tình huống thực hành dưới đây chỉ dùng mức đọc hồ sơ. Bài không hướng dẫn tạo ra hai mức bằng chứng còn lại.

## 7. Ghi nhận và xử lý drift

*Drift* là sai lệch so với đường cơ sở đã chọn. Không phải mọi khác biệt đều là drift ngoài ý muốn, và không phải khác biệt nào đã có lý do cũng được chấp thuận.

### 7.1. Bốn kết quả đối chiếu

1. **Tương đồng đã có bằng chứng:** thuộc tính nằm trong tiêu chí và có bằng chứng phù hợp với ứng viên.
2. **Khác biệt có chủ đích đã được duyệt:** phạm vi, rủi ro còn lại, chủ sở hữu và thời hạn đều rõ.
3. **Sai lệch chưa được duyệt:** quan sát không khớp đường cơ sở, chưa có ngoại lệ hợp lệ.
4. **Chưa biết:** thiếu, cũ hoặc mâu thuẫn bằng chứng. Không biến “chưa biết” thành “không có sai lệch”.

Một hồ sơ sai lệch tốt có tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| Mã và phạm vi | Sai lệch thuộc môi trường, thành phần và ứng viên nào |
| Thuộc tính | Đang so sánh đặc tính nào, không gom mọi thứ thành “cấu hình” |
| Kỳ vọng và quan sát | Giá trị hoặc nhãn không nhạy cảm của hai phía |
| Bằng chứng | Phiên bản hồ sơ nguồn, thời điểm, người chịu trách nhiệm |
| Tác động | Kết luận nào bị suy yếu; có ảnh hưởng cô lập hay không |
| Phân loại | Hành vi, độ trung thực tải, an toàn hoặc thiếu bằng chứng |
| Hành động tiếp theo | Cần làm rõ hoặc điều chỉnh hồ sơ nào; ai sở hữu |
| Ngoại lệ | Mã quyết định, giới hạn, thời hạn, điều kiện mất hiệu lực |

### 7.2. Đừng dùng điểm trung bình để che rủi ro

Một trăm mục khớp không bù được một mục dùng chung thông tin xác thực. Trong khung đề xuất của bài, sự cố ranh giới dữ liệu, danh tính hoặc tác dụng phụ là điều kiện dừng đánh giá mức sẵn sàng. Thiếu bằng chứng ở các ranh giới đó cũng chưa đủ cơ sở để thông qua.

Với khác biệt về quy mô, nhóm có thể chấp nhận phạm vi kết luận hẹp hơn. Ví dụ staging ít tiến trình hơn có thể đủ cho đánh giá chức năng, nhưng không đủ cho kết luận về công suất. Quyết định đó phải ghi rõ; không suy ra hiệu năng production bằng phép nhân tỷ lệ đơn giản.

Nếu cần ưu tiên, có thể dùng bảng mức ảnh hưởng và độ không chắc chắn. Tuy nhiên, không biến một con số tổng hợp thành quyền bỏ qua điều kiện an toàn bắt buộc.

## 8. Ngoại lệ có chủ đích phải có điểm kết thúc

Một ngoại lệ hợp lệ nên trả lời sáu câu hỏi:

1. Vì sao cần khác biệt này?
2. Khác biệt áp dụng cho đúng thuộc tính, ứng viên và mục tiêu đánh giá nào?
3. Bằng chứng nào vẫn sử dụng được, kết luận nào phải loại trừ?
4. Ai chịu trách nhiệm và ai có thẩm quyền xem xét?
5. Đến mốc nào phải xem xét lại, và thay đổi nào làm ngoại lệ hết hiệu lực sớm?
6. Cần điều kiện gì để đóng ngoại lệ?

Không chấp nhận diễn giải kiểu “staging vốn khác production” hoặc “đã chạy tốt lần trước”. Ngoại lệ về dung lượng không bao hàm ngoại lệ về phụ thuộc. Ngoại lệ cho một ứng viên không tự kéo dài sang ứng viên sau. Ngoại lệ hết hạn trở thành mục cần xử lý, không phải sự đồng ý mặc định.

Một thay đổi nâng phiên bản có chủ đích nên nằm trong đường cơ sở đích hoặc kế hoạch thay đổi tương ứng, không bị giấu dưới nhãn “drift tạm thời” vô thời hạn.

## 9. Sản phẩm mẫu: đọc một gói hồ sơ tổng hợp

Kịch bản đầu-cuối gồm đầu vào PACK-A, các nhiệm vụ rà soát ở mục 9.3 và sản phẩm đầu ra là bảng phân loại cùng biên bản ở mục 10. Người học có thể tự hoàn thành trước rồi mở phần đối chiếu; kết quả chỉ là tài liệu học tập, không phải cấu hình thực thi.

### 9.1. Bối cảnh và dữ kiện được cung cấp

Nhóm học tập giả định **Sổ Kho** sở hữu một ứng dụng Python quản lý phiếu kho giả lập, có web và tác vụ tạo báo cáo. Không có kho hàng, người dùng, tài khoản hoặc tài nguyên thật trong tình huống. Các bản ghi dưới đây do nhóm sáng tạo cho bài tập; mọi trạng thái “đã ghi nhận” chỉ thuộc thế giới giả định đó.

Gói hồ sơ `PACK-A` có mục tiêu **đánh giá tính nhất quán chức năng của ứng viên `ART-A`**, không đánh giá tải hay độ sẵn sàng production. Mốc rà soát hiện tại là `R2`; mốc kế tiếp là `R3`. Đây là mốc nội bộ giả lập, không phải thời điểm triển khai. Bộ đường cơ sở `BASE-A` đã được nhóm xác nhận trong tình huống.

Các nhãn hồ sơ chỉ biểu thị quan hệ trong bài. `PY-A` là một profile interpreter đã định danh đầy đủ trong đặc tả giả định; `DEP-A` là profile tập phụ thuộc. Không được suy ra nhãn này là số phiên bản sản phẩm thật.

| Thuộc tính | Hiện trạng giả định | Đích theo BASE-A | Staging trong PACK-A |
| --- | --- | --- | --- |
| Tạo tác web | ART-OLD | ART-A | ART-A, bằng chứng E-01 |
| Tạo tác worker | ART-OLD | ART-A | ART-A, E-01 |
| Interpreter | PY-A | PY-A | PY-A, E-02 |
| Phụ thuộc hiệu lực | DEP-OLD | DEP-A | DEP-B, E-03 |
| Loại và khả năng DB | DB-A | DB-A | DB-A, E-04 |
| Schema | SCHEMA-OLD | SCHEMA-A | SCHEMA-A, E-04 |
| Cơ chế tác vụ | Qua hàng đợi, QUEUE-A | Qua hàng đợi, QUEUE-A | Gọi trực tiếp, E-05 |
| Profile máy chủ web | SERVER-A | SERVER-A | Chưa có hồ sơ hiệu lực |
| Số tiến trình web | 4 | 4 | 1, E-06 |
| Dữ liệu | Tập giả định DATA-P1 | Tập đích riêng DATA-P1 | Tập tổng hợp riêng DATA-S1, E-07 |
| Danh tính truy cập | Profile ID-P | Profile riêng ID-P | Profile riêng ID-S, E-07 |
| Tác dụng phụ | Hợp đồng OUT-A | Hợp đồng OUT-A | Chỉ ghi sự kiện tổng hợp nội bộ trên giấy, E-08 |

Thông tin bổ sung cũng là dữ kiện tổng hợp:

- `E-01` đến `E-08` đều gắn với `ART-A` và mốc `R2`, trừ hồ sơ máy chủ web đang thiếu. Các nhãn không đại diện cho log hay phép đo thật.
- `DEP-B` khác `DEP-A` đúng một phụ thuộc bắc cầu liên quan xử lý dữ liệu. Chưa có quyết định đánh giá tương thích cho khác biệt đó.
- `E-04` mô tả schema đích, không chứng minh ứng viên cũ tương thích với schema mới.
- `DATA-S1` được sáng tạo từ đặc tả phiếu kho; không lấy từ `DATA-P1`. Các ca có chuỗi tiếng Việt, trường rỗng hợp lệ và quan hệ phiếu với nhiều dòng chi tiết. Chưa có ca tranh chấp đồng thời.
- `E-07` ghi các tài nguyên và profile danh tính thuộc hai phạm vi tách biệt, không dùng chung quyền hay thông tin xác thực. Hồ sơ không chứa giá trị bí mật. Những phát biểu này là giả thiết được cho của bài tập, không phải kết quả kiểm tra hệ thống thật.
- `E-08` chỉ đủ đối chiếu hình dạng sự kiện thành công; không có mô hình timeout, lỗi tạm thời hay gửi trùng. Không có thông điệp nào được gửi đi.

### 9.2. Hai biên bản xem xét được cung cấp

Các bản ghi là văn bản cho người đọc, không phải chính sách có thể nạp vào công cụ.

```text
Mã biên bản: EX-A
Gói hồ sơ: PACK-A
Ứng viên: ART-A
Thuộc tính: số tiến trình web
Khác biệt: staging có 1; đường cơ sở đích có 4
Lý do: giới hạn tài nguyên của mô hình học tập
Chủ sở hữu: vai trò Điều phối kỹ thuật của nhóm Sổ Kho
Người xem xét: vai trò Phụ trách chất lượng của nhóm Sổ Kho
Trạng thái giả định: đã chấp thuận trong tình huống
Phạm vi kết luận được giữ: chức năng không phụ thuộc đánh giá tải
Phạm vi bị loại trừ: công suất, độ trễ ở tải đích, cạnh tranh nhiều tiến trình
Điểm hết hiệu lực: kết thúc R2 hoặc thay đổi ứng viên, điều nào đến trước
Điều kiện đóng: có hồ sơ mới cho mục tiêu đánh giá cần quy mô tương ứng
```

```text
Mã biên bản: EX-B
Gói hồ sơ: PACK-A
Ứng viên: ART-A
Thuộc tính: chế độ thực hiện tác vụ
Đề nghị: coi gọi trực tiếp tương đương xử lý qua hàng đợi
Chủ sở hữu: vai trò Phụ trách tác vụ của nhóm Sổ Kho
Trạng thái giả định: đề nghị, chưa được chấp thuận
Lý do cần làm rõ: thiếu bằng chứng về xác nhận, giao lại và xử lý trùng
Điểm xem xét lại: R3
Giới hạn hiện tại: chỉ đọc được logic đồng bộ được mô tả trong hồ sơ
```

### 9.3. Nhiệm vụ của người học

Không chạy hoặc kết nối bất cứ thứ gì. Chỉ dùng dữ kiện ở trên để trả lời:

1. Những chênh lệch nào giữa hiện trạng và đích là thay đổi dự kiến, không phải lỗi staging?
2. Phân loại từng dòng staging thành tương đồng, khác biệt được duyệt trong phạm vi, sai lệch chưa được duyệt hoặc chưa biết. Dòng nào cần chú thích giới hạn dù đã có dữ kiện?
3. `EX-A` có cho phép bỏ qua `DEP-B` hay cơ chế gọi tác vụ trực tiếp không? Tại sao?
4. Kết luận gì về dữ liệu và danh tính có thể được ghi trong phạm vi giả định? Có cần xem bí mật để làm bài không?
5. Viết biên bản kết luận tại `R2` dài không quá một đoạn. Nêu rõ thiếu sót nào ngăn kết luận đầy đủ và những khẳng định nào không được đưa ra.
6. Nếu tại `R3` không có hồ sơ mới, `EX-A` còn hợp lệ không? Nếu chỉ thay tạo tác web mà không cập nhật worker, cần xem xét lại quan hệ nào?

Hãy viết câu trả lời trước khi đọc phần tự đối chiếu.

## 10. Tự đối chiếu và lập luận

<details>
<summary>Đáp án gợi ý sáu nhiệm vụ của sản phẩm mẫu PACK-A</summary>

### 10.1. Phân loại tham khảo

| Dòng hoặc nhóm | Kết quả tại R2 | Lập luận |
| --- | --- | --- |
| Web và worker ART-A | Tương đồng với đích trong hồ sơ | ART-OLD là hiện trạng, không phải ứng viên cần giữ nguyên |
| PY-A | Tương đồng trong hồ sơ | Có E-02 gắn đúng ứng viên; không suy ra từ nhãn về phiên bản thật |
| DEP-B | Sai lệch chưa được duyệt | Phụ thuộc bắc cầu khác vẫn là khác biệt; EX-A không bao phủ |
| DB-A và SCHEMA-A | Tương đồng với đích trong hồ sơ | Schema mới là thay đổi dự kiến; chưa chứng minh tương thích của mã cũ |
| Gọi tác vụ trực tiếp | Sai lệch chưa được duyệt | EX-B chỉ là đề nghị; không có bằng chứng ngữ nghĩa hàng đợi |
| Profile máy chủ web | Chưa biết | Thiếu hồ sơ hiệu lực; không được đoán từ framework hoặc tạo tác |
| Một tiến trình web | Khác biệt được duyệt có giới hạn | EX-A chỉ áp dụng ART-A trong R2 và loại trừ các kết luận về tải |
| DATA-S1 và ID-S | Tách biệt có chủ đích theo giả thiết | Khác DATA-P1 và ID-P là yêu cầu an toàn, không phải lỗi cần làm giống |
| Sự kiện tổng hợp thay tác dụng phụ | Cô lập có chủ đích, bằng chứng hợp đồng còn hẹp | Không có gửi thật; chưa bao phủ lỗi và retry, không chứng minh tích hợp đầy đủ |

`EX-A` không chuyển quyền sang thuộc tính khác. `EX-B` có người sở hữu và mốc xem xét lại nhưng chưa có sự chấp thuận, nên không thể được đọc như một ngoại lệ hợp lệ.

Dữ liệu và danh tính riêng là điểm đúng của thiết kế. Trong bài tập, người học được quyền dựa vào giả thiết `E-07`, nhưng không được gọi đó là bằng chứng mình đã kiểm tra hệ thống thật. Không cần và không nên xem giá trị bí mật.

### 10.2. Một biên bản kết luận phù hợp

> Tại R2, PACK-A chưa đủ căn cứ kết luận ART-A đạt đầy đủ mục tiêu tương đồng chức năng theo BASE-A: DEP-B khác đường cơ sở mà chưa được duyệt, chế độ tác vụ chưa đại diện hàng đợi và thiếu hồ sơ máy chủ web hiệu lực. EX-A chỉ giữ lại phạm vi chức năng không phụ thuộc đánh giá tải đến hết R2. Dữ liệu và danh tính riêng phù hợp giả thiết cô lập; sự kiện tổng hợp mới bao phủ ca thành công. Biên bản không kết luận về hiệu năng, tương thích chuyển tiếp với ART-OLD, tích hợp dịch vụ thật hay sự sẵn sàng phát hành, và không cấp phép triển khai.

Khi sang `R3` mà không có hồ sơ mới, `EX-A` đã hết hiệu lực theo điều kiện đã ghi. Thay web sang ứng viên khác đòi hỏi xem xét lại hợp đồng web–worker, payload, schema và bằng chứng gắn với ứng viên; không được tái sử dụng kết luận cũ chỉ vì giao diện vẫn giống nhau.

### 10.3. Phân tích thiết kế và trường hợp biên

- **Tách hiện trạng khỏi đích:** ART-OLD, DEP-OLD và SCHEMA-OLD mô tả trước thay đổi; lấy BASE-A làm chuẩn giúp không kết luận nhầm rằng mọi nâng phiên bản đều là drift. Tuy vậy, hồ sơ chuyển tiếp vẫn phải được xem riêng vì E-04 không chứng minh mã cũ tương thích schema mới.
- **Gắn bằng chứng với ứng viên và thuộc tính:** E-01 chứng minh quan hệ web–worker trong tình huống nhưng không thay cho E-03 hay hồ sơ máy chủ. Thiết kế này ngăn một dòng khớp được dùng để bù cho một dòng chưa biết.
- **Giới hạn ngoại lệ rõ ràng:** EX-A giữ lại đúng phạm vi chức năng không phụ thuộc tải, không hợp thức hóa DEP-B hoặc EX-B. Chủ sở hữu, mốc R2 và điều kiện đổi ứng viên làm biên bản có điểm kết thúc cụ thể.
- **Biên cần xử lý:** Tại R3 không có tài liệu mới, EX-A hết hiệu lực; kết quả cho một tiến trình chuyển thành khác biệt không còn ngoại lệ hợp lệ. Nếu E-07 bị thiếu hoặc mâu thuẫn, phải ghi cô lập là chưa biết và dừng kết luận sẵn sàng, không yêu cầu xem bí mật hay thử truy cập hệ thống.

### 10.4. Đối chiếu đánh số với nhiệm vụ 9.3

1. Thay đổi dự kiến là ART-OLD → ART-A ở web và worker, DEP-OLD → DEP-A và SCHEMA-OLD → SCHEMA-A. Chúng nằm trong BASE-A; DEP-B vẫn là sai lệch của staging so với đích, không phải chính thay đổi phụ thuộc đã dự kiến.
2. Bảng 10.1 phân loại đầy đủ các dòng. DATA-S1 và ID-S phải khác theo thiết kế cô lập; DB/schema, số tiến trình và sự kiện tổng hợp đều cần giới hạn vì chưa chứng minh lần lượt khả năng chuyển tiếp, tải và tích hợp đầy đủ.
3. Không. EX-A chỉ nói số tiến trình, còn DEP-B chưa được duyệt và EX-B mới là đề nghị; phạm vi ngoại lệ không lan sang thuộc tính khác.
4. Có thể ghi rằng dữ liệu và danh tính tách biệt theo giả thiết E-07 của bài. Không cần xem bí mật vì bài đánh giá phát biểu trong hồ sơ, không xác minh giá trị hay quyền truy cập thật.
5. Đoạn biên bản 10.2 là đầu ra mẫu: nêu các thiếu sót chặn kết luận, giữ giới hạn EX-A và không khẳng định hiệu năng, tích hợp thật hay quyền phát hành. Mỗi hạn chế gắn với một dữ kiện cụ thể thay vì chỉ ghi “chưa đạt”.
6. EX-A không còn hiệu lực ở R3. Đổi riêng web buộc xem lại web–worker, payload, schema và tính áp dụng của E-01 đến E-08, vì bằng chứng của ART-A không tự bao phủ ứng viên khác.

</details>

## 11. Giữ hồ sơ có giá trị qua vòng đời thay đổi

Một báo cáo parity là ảnh chụp có phạm vi, không phải giấy chứng nhận vĩnh viễn. Nên liên kết nó với:

- Ứng viên và các tạo tác thành phần cụ thể.
- Phiên bản đường cơ sở đích và cấu hình đã làm sạch.
- Tập dữ liệu tổng hợp và phạm vi tình huống.
- Danh sách sai lệch, ngoại lệ còn hiệu lực và điểm chưa biết.
- Vai trò chịu trách nhiệm xác nhận và điều kiện làm bằng chứng hết giá trị.

Có thể xem xét lại hồ sơ khi thay interpreter, phụ thuộc, nền tảng, schema, máy chủ, hợp đồng payload, cờ tính năng hoặc cơ chế tích hợp. Thay đổi quyền và ranh giới dữ liệu cũng phải được coi là thay đổi quan trọng, dù mã nguồn không đổi.

Việc quay lại mã cũ không tự khôi phục trạng thái dữ liệu cũ. Một thay đổi schema hoặc tác vụ đã ghi dữ liệu có thể làm ứng viên cũ không còn phù hợp. Vì vậy, phần hồ sơ về khả năng chuyển tiếp và phục hồi phải được đánh giá riêng; kết quả parity chức năng không thay thế phần đó. Bài học chỉ xác định câu hỏi và giới hạn bằng chứng, không đưa ra thao tác phục hồi hay phát hành.

Để staging không trở thành một môi trường bị lãng quên, cần một vai trò sở hữu tình trạng đường cơ sở, hạn ngoại lệ, dữ liệu tổng hợp và độ mới của bằng chứng. Vai trò phát triển, chất lượng và vận hành có thể phối hợp, nhưng mỗi mục tồn đọng nên có một người hoặc vai trò chịu trách nhiệm chính, thay vì ghi chung “cả nhóm”.

## 12. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Cùng commit là đủ” | Tạo tác, phụ thuộc, nền tảng và cấu hình hiệu lực cũng quyết định hành vi |
| “Cùng container là mọi thứ giống nhau” | Dữ liệu, cấu hình lúc chạy, quyền, tài nguyên và dịch vụ ngoài tạo tác vẫn có thể khác |
| “ORM làm các DB tương đương” | Abstraction không xóa mọi khác biệt về kiểu, giao dịch, truy vấn và ràng buộc |
| “Staging phải dùng dữ liệu production mới thật” | Thiết kế ca tổng hợp theo đặc tả; không cần sao chép danh tính hay dữ liệu thật |
| “Dùng chung credential giúp parity” | Điều đó phá vỡ ranh giới; cần cùng kiểu cơ chế nhưng danh tính và giá trị riêng |
| “Không thấy lỗi là không có drift” | Có thể thiếu bằng chứng, thiếu ca lỗi hoặc đang so sai đường cơ sở |
| “Mock thành công chứng minh tích hợp đúng” | Chỉ chứng minh phạm vi mô hình đã mô tả, chưa đại diện hành vi dịch vụ thật |
| “Ngoại lệ đã duyệt thì dùng mãi” | Ngoại lệ có phạm vi và điểm hết hiệu lực; thay ứng viên có thể làm mất hiệu lực |
| “Đã đạt staging tức được phát hành” | Bằng chứng staging chỉ là đầu vào cho quyết định có thẩm quyền, không phải sự cho phép tự động |

## Lỗi thường gặp và cách sửa

Bảng ngộ nhận phía trên nêu nguyên tắc; bảng dưới chuyển sáu lỗi điển hình thành cách sửa được ngay trên hồ sơ học tập, không tác động hệ thống.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trên tài liệu |
| --- | --- | --- |
| Đánh dấu SCHEMA-A là lỗi chỉ vì hiện trạng ghi SCHEMA-OLD | So với hiện trạng thay vì BASE-A, làm báo cáo lẫn thay đổi dự kiến với sai lệch staging | Ghi đủ ba cột hiện trạng, đích, quan sát; phân loại SCHEMA-A khớp đích và ghi riêng câu hỏi tương thích với mã cũ |
| Chỉ so phụ thuộc trực tiếp rồi kết luận DEP-A = DEP-B | Bỏ qua phụ thuộc bắc cầu có thể thay đổi xử lý dữ liệu; kết quả chức năng bị diễn giải quá mức | Giữ DEP-B là sai lệch chưa được duyệt, yêu cầu hồ sơ đánh giá tác động và chủ sở hữu; không sửa BASE-A để che khác biệt |
| Dùng EX-A để thông qua chế độ gọi tác vụ trực tiếp | Nhầm ngoại lệ số tiến trình với ngoại lệ về ngữ nghĩa hàng đợi; mất căn cứ cho xác nhận và xử lý trùng | Liên kết mỗi ngoại lệ với đúng thuộc tính; ghi EX-B là đề nghị, giữ kết luận tác vụ trong phạm vi logic đồng bộ được mô tả |
| Ghi “không có drift máy chủ” khi thiếu profile hiệu lực | Suy từ tên framework hoặc image; thiếu dữ kiện bị biến thành thành công | Ghi “chưa biết”, chỉ rõ hồ sơ cần bổ sung, ứng viên và vai trò sở hữu; không đoán tên máy chủ |
| Coi nhãn tài nguyên staging riêng là đủ chứng minh cô lập | Tên khác không nói lên quyền truy cập chéo; dữ liệu hoặc tác dụng phụ vẫn có thể dùng chung | Yêu cầu phát biểu có trách nhiệm về dữ liệu, danh tính, quyền và tác dụng phụ riêng trong gói hồ sơ; nếu thiếu thì dừng kết luận, không thu thập giá trị bí mật |
| Tái dùng EX-A ở R3 hoặc suy công suất bằng cách nhân bốn | Bỏ qua hạn ngoại lệ và độ trung thực tải; biên bản chức năng bị biến thành chứng nhận hiệu năng | Đánh dấu EX-A hết hiệu lực, yêu cầu xem xét tài liệu mới; loại công suất và độ trễ tải đích khỏi kết luận hiện tại |

## Bài thực hành

Bốn bài độc lập dưới đây chỉ yêu cầu đọc và soạn văn bản. Mọi nhãn là dữ kiện tổng hợp do nhóm giả định tự sở hữu; không tạo môi trường, chạy mã, kết nối, triển khai hay lấy dữ liệu thật.

1. **Cơ bản: phân loại bốn dòng.** BASE-C của ứng viên ART-C yêu cầu runtime PY-C, phụ thuộc DEP-C, schema SCH-C2 và worker ART-C. Hồ sơ C ghi PY-C, DEP-C, SCH-C1 và bỏ trống định danh worker; hai dòng đầu có bằng chứng đúng ứng viên, còn SCH-C1 là quan sát hiện tại đã xác nhận. Không có ngoại lệ. Lập bảng bốn dòng gồm phân loại, lý do và mục còn phải làm rõ; viết một câu kết luận về parity, không về phát hành.
2. **Biên thời hạn và phạm vi ngoại lệ.** Tại mốc R5, ứng viên ART-D có staging một tiến trình so với đích ba tiến trình. EX-D đã được duyệt cho đúng thuộc tính và ART-D đến hết R5, loại trừ tải và cạnh tranh nhiều tiến trình. Runtime và phụ thuộc khớp đích, nhưng chưa có profile máy chủ hiệu lực. Viết ba kết luận tại R5: điều được giữ, điều chưa biết, điều bị loại trừ. Sau đó cho biết điều gì thay đổi ở R6 nếu không có hồ sơ mới. Không suy ra thông số máy chủ từ số tiến trình.
3. **Đọc bằng chứng cô lập và dữ liệu.** Gói K có tài nguyên tên STAGE-K và danh tính tên ID-K, nhưng chưa có phát biểu về phạm vi quyền hoặc việc dùng chung dữ liệu. Tập DATA-K do nhóm sáng tạo từ đặc tả có Unicode và trường rỗng hợp lệ, thiếu ca biên múi giờ; mô hình sự kiện chỉ có thành công. Đặc tả K quy định ngày nghiệp vụ theo UTC+07:00 và mỗi mã sự kiện chỉ xuất hiện một lần trong sổ kết quả giả định, dù mô tả đầu vào bị lặp. Dùng hai thời điểm tổng hợp 2025-01-01T16:59:59Z và 2025-01-01T17:00:00Z cho ca biên ngày; dùng mã EV-K1 xuất hiện hai lần cho ca trùng. Hãy viết: một kết luận về cô lập, đầu vào–kỳ vọng của hai ca đó và hai giới hạn kết quả hiện có. Không yêu cầu bí mật, log thật, truy cập thử hoặc sao chép dữ liệu.
4. **Tổng hợp biên bản đầu-cuối.** BASE-Z tại T2 yêu cầu web và worker ART-Z, phụ thuộc DEP-Z, cơ chế hàng đợi QUEUE-Z, profile máy chủ SERVER-Z và ba tiến trình. Quan sát: web ART-Z nhưng worker ART-Y; DEP-Z; gọi tác vụ trực tiếp; thiếu profile máy chủ; một tiến trình. Các quan sát đã gắn đúng hồ sơ T2, không có bằng chứng bổ sung. EX-Z chỉ duyệt một tiến trình cho ART-Z đến hết T1; không có ngoại lệ khác. E-Z cho trước xác nhận dữ liệu tổng hợp và danh tính riêng, không chứa bí mật. Lập ma trận năm nhóm thuộc tính vừa nêu, rồi viết biên bản tối đa 80 từ và gán ba nhóm công việc tài liệu cho các vai trò web/worker, chất lượng và điều phối. Không nêu thao tác sửa hệ thống.

<details>
<summary>Đáp án gợi ý bốn bài thực hành</summary>

1. **Bài 1:** PY-C và DEP-C là tương đồng có bằng chứng; chưa có tồn đọng cho hai dòng này trong phạm vi đã cho. SCH-C1 là sai lệch chưa được duyệt so với SCH-C2, cần chủ sở hữu làm rõ hồ sơ schema. Worker là chưa biết vì thiếu định danh, cần bổ sung hồ sơ ứng viên worker. Kết luận: ART-C chưa đủ căn cứ đạt parity theo BASE-C, vì có cả sai lệch đã biết và thiếu bằng chứng; không gộp hai trạng thái đó thành “không phát hiện lỗi”.
2. **Bài 2:** Tại R5, khác biệt một so với ba tiến trình được duyệt trong phạm vi chức năng không cần tải hoặc cạnh tranh nhiều tiến trình; runtime và phụ thuộc khớp theo dữ kiện. Máy chủ vẫn chưa biết nên chưa đủ cơ sở kết luận toàn bộ parity chức năng. Công suất, độ trễ tải đích và cạnh tranh nhiều tiến trình bị loại trừ. Sang R6, khác biệt số tiến trình không còn ngoại lệ hợp lệ vì EX-D hết hạn, dù các giá trị quan sát chưa đổi; không tự suy đó là sai lệch đã được gia hạn.
3. **Bài 3:** Cô lập là chưa biết vì tên riêng không chứng minh dữ liệu và quyền riêng; cần tài liệu xác nhận phạm vi dữ liệu, danh tính và quyền từ vai trò có trách nhiệm, không cần biết giá trị bí mật. Ca thứ nhất: 2025-01-01T16:59:59Z tương ứng 23:59:59 ngày 2025-01-01 theo UTC+07:00, còn 2025-01-01T17:00:00Z tương ứng 00:00:00 ngày 2025-01-02; hai ngày nghiệp vụ phải khác nhau vì vừa qua biên nửa đêm của múi giờ đã quy định. Ca thứ hai: hai đầu vào cùng mã EV-K1 chỉ để lại một sự kiện trong sổ kết quả giả định theo quy tắc đã cho; đây là kỳ vọng trên giấy, không gửi sự kiện thật. Hai giới hạn hiện tại: chưa đủ căn cứ về cô lập; ca thành công không chứng minh xử lý lỗi, retry hay tích hợp thật. Việc mới đề xuất ca không được ghi như bằng chứng ca đó đã được thực hiện.
4. **Bài 4:** Ma trận đúng là:

   | Nhóm thuộc tính | Phân loại tại T2 | Lý do |
   | --- | --- | --- |
   | Web–worker | Sai lệch chưa được duyệt | Web ART-Z nhưng worker ART-Y, không khớp cặp ứng viên đích |
   | Phụ thuộc | Tương đồng trong hồ sơ | DEP-Z khớp BASE-Z theo quan sát được cho |
   | Cơ chế tác vụ | Sai lệch chưa được duyệt | Gọi trực tiếp không đại diện QUEUE-Z |
   | Máy chủ | Chưa biết | Thiếu profile hiệu lực, không suy ra SERVER-Z |
   | Số tiến trình | Khác biệt không còn ngoại lệ hợp lệ | Một so với ba, EX-Z đã hết hạn T1 |

   Biên bản mẫu dưới 80 từ: “Tại T2, hồ sơ Z chưa đủ căn cứ đạt BASE-Z: worker khác ứng viên, cơ chế tác vụ không khớp, thiếu profile máy chủ và ngoại lệ số tiến trình đã hết hạn. DEP-Z khớp; E-Z xác nhận cô lập trong giả thiết. Không kết luận tải, tích hợp thật hoặc quyền phát hành.” Vai trò web/worker phụ trách làm rõ tạo tác và hợp đồng hàng đợi; chất lượng phụ trách các bằng chứng máy chủ và giới hạn đánh giá; điều phối phụ trách hồ sơ ngoại lệ, người xem xét và mốc tiếp theo. Đây là phân công tài liệu, không phải lệnh thay đổi hệ thống.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đường cơ sở đích không nhất thiết trùng hiện trạng production đã ghi nhận?
2. Tương đồng môi trường khác dùng chung danh tính hoặc dữ liệu ở điểm nào?
3. Vì sao cùng commit và cùng nhãn phụ thuộc trực tiếp chưa đủ chứng minh cùng ứng viên hiệu lực?
4. “Chưa biết” khác “sai lệch chưa được duyệt” như thế nào, và vì sao không nên nhập hai trạng thái?
5. Điều gì khiến kết quả gọi hàm tác vụ trực tiếp không đại diện đầy đủ cho hàng đợi?
6. Một ngoại lệ có chủ sở hữu và ngày xem xét lại nhưng chưa được duyệt có giữ lại kết luận nào theo cơ chế ngoại lệ không?

<details>
<summary>Đáp án gợi ý sáu câu hỏi tự kiểm tra</summary>

1. Đường cơ sở đích có thể chứa thay đổi đã được xem xét như schema hoặc phụ thuộc mới. Dùng hiện trạng làm chuẩn duy nhất sẽ báo nhầm các thay đổi đó là lỗi; vẫn cần hiện trạng để đặt câu hỏi tương thích chuyển tiếp.
2. Tương đồng nhằm giữ hành vi và hợp đồng đủ gần cho mục tiêu đánh giá, còn dữ liệu, danh tính, quyền và tác dụng phụ phải được tách riêng. Dùng chung tài nguyên không tăng giá trị bằng chứng đủ để đánh đổi ranh giới cô lập.
3. Commit chưa bao phủ tạo tác build, phụ thuộc bắc cầu, extras, nền tảng hoặc cấu hình hiệu lực. Vì các đầu vào đó có thể đổi hành vi, hồ sơ phải gắn kết quả với đúng nội dung tạo tác và profile liên quan, không chỉ một tên giống nhau.
4. “Chưa biết” nghĩa là bằng chứng thiếu, cũ hoặc mâu thuẫn nên chưa kết luận được khớp hay lệch. “Sai lệch chưa được duyệt” đã có quan sát không khớp đích nhưng thiếu ngoại lệ hợp lệ; hai trạng thái cần cách làm rõ và trách nhiệm khác nhau.
5. Gọi trực tiếp bỏ qua các đặc tính như xác nhận, giao lại, xử lý trùng và vòng đời tiến trình riêng. Bằng chứng logic đồng bộ vì thế không tự chứng minh ngữ nghĩa hàng đợi hoặc quan hệ web–worker.
6. Không. Chủ sở hữu và mốc xem xét chỉ giúp quản lý đề nghị, không thay cho quyết định chấp thuận. Phạm vi bị ảnh hưởng vẫn phải được ghi là chưa được duyệt cho đến khi có quyết định hợp lệ trong hồ sơ.

</details>

## Checklist nghiệm thu

Dùng checklist để rà soát bản phân tích ngoại tuyến, không biến việc đánh dấu thành quyền phát hành.

- [ ] Nêu rõ ứng viên, mục tiêu đánh giá, phiên bản đường cơ sở và mốc rà soát trong biên bản.
- [ ] Phân biệt hiện trạng, đích và quan sát staging; mỗi thay đổi đích truy về lý do đã cho.
- [ ] Đối chiếu runtime, nền tảng và tập phụ thuộc hiệu lực, không chỉ commit hay gói trực tiếp.
- [ ] Liên kết đúng tạo tác web, worker, payload và schema với cùng phạm vi bằng chứng.
- [ ] Ghi “chưa biết” cho mọi profile hiệu lực còn thiếu thay vì tự suy từ tên framework.
- [ ] Có phát biểu trong hồ sơ về dữ liệu tổng hợp, danh tính, quyền và tác dụng phụ riêng; thiếu hoặc mâu thuẫn thì dừng kết luận sẵn sàng.
- [ ] Không chứa bí mật, bản chụp môi trường, hash bí mật, dữ liệu người thật hay yêu cầu truy cập hệ thống.
- [ ] Mỗi sai lệch có thuộc tính, kỳ vọng, quan sát, tác động và vai trò sở hữu cụ thể.
- [ ] Mỗi ngoại lệ được viện dẫn có quyết định duyệt, đúng ứng viên, đúng thuộc tính, còn hạn và nêu rõ phần bị loại trừ.
- [ ] Mô tả ca biên của dữ liệu tổng hợp và mô hình lỗi; không ghi ca đề xuất như ca đã thực hiện.
- [ ] Tách kết luận chức năng khỏi tải, tích hợp thật và tương thích chuyển tiếp khi bằng chứng chưa bao phủ.
- [ ] Biên bản cuối nêu tồn đọng và điều kiện xem xét lại, không cấp phép triển khai hay thực hiện thay đổi thật.

## Kết luận

Staging hữu ích khi mức tương đồng được định nghĩa theo rủi ro, các ranh giới an toàn được giữ riêng và mọi kết luận truy ngược được về đúng ứng viên cùng bằng chứng. Không cần làm mọi thứ giống production; cần biết **đặc tính nào phải giống, đặc tính nào phải khác, ai chấp nhận phần khác biệt và bằng chứng chưa nói được điều gì**.

Trong ứng dụng Python, hãy nhìn cả runtime, gói phát hành, phụ thuộc, dữ liệu, máy chủ web và worker. Một ma trận ngắn nhưng trung thực về giới hạn đáng tin cậy hơn một báo cáo toàn màu xanh được tạo bằng cách bỏ qua khác biệt.

## Tài liệu tham khảo

- [The Twelve-Factor App — Dev/prod parity](https://12factor.net/dev-prod-parity): Tra cứu nguyên tắc thu hẹp khoảng cách giữa môi trường và giữ loại, phiên bản dịch vụ phụ trợ tương đồng; không suy ra yêu cầu dùng chung tài nguyên.
- [Python 3.13 — venv](https://docs.python.org/3.13/library/venv.html): Tra cứu phạm vi tách tập gói, tính có thể tạo lại và giới hạn của việc sao chép môi trường; venv không chứng minh cô lập dữ liệu hoặc quyền.
- [Django 5.2 — Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/): Tra cứu cấu hình an toàn theo phiên bản, chế độ debug, khóa riêng và vai trò máy chủ WSGI/ASGI để xác định câu hỏi cần có trong hồ sơ staging.
- [Docker — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/): Tra cứu khác biệt giữa tag và định danh nội dung khi liên kết bằng chứng staging với tạo tác; định danh nội dung không thay cho đánh giá cấu hình và cô lập.
