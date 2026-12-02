# Bí mật khác với cấu hình thông thường như thế nào

Một ứng dụng cần nhiều thông tin để hoạt động: cổng mạng, tên dịch vụ, chế độ ghi log, địa chỉ cơ sở dữ liệu, khóa API và mật khẩu kết nối. Những giá trị này thường được gọi chung là cấu hình, nhưng chúng không có cùng mức độ nhạy cảm. Cổng HTTP hoặc mức log có thể được công khai trong tệp cấu hình; mật khẩu cơ sở dữ liệu hay khóa riêng dùng để ký dữ liệu cần được bảo vệ nghiêm ngặt.

Trong vòng đời triển khai của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, phân biệt cấu hình thông thường và bí mật là bước quan trọng để đưa đúng dữ liệu vào đúng môi trường. Artifact nên chứa chương trình và các tài nguyên không bí mật cần thiết. Giá trị thay đổi theo môi trường được cung cấp khi chạy. Bí mật được quản lý bằng cơ chế chuyên biệt, có phân quyền, ghi nhận truy cập và hỗ trợ thu hồi hoặc luân chuyển.

## 1. Cấu hình và bí mật trả lời hai nhu cầu khác nhau

**Cấu hình thông thường (configuration)** mô tả ứng dụng nên hoạt động như thế nào trong một môi trường. Ví dụ:

- Cổng mà dịch vụ lắng nghe.
- Mức ghi log và định dạng log.
- Tên hàng đợi hoặc tên database.
- Giới hạn số kết nối, timeout và kích thước batch.
- Feature flag hoặc chế độ xử lý.
- Địa chỉ endpoint của dịch vụ phụ trợ.

**Bí mật (secret)** là thông tin cần kiểm soát chặt chẽ vì người không được phép biết hoặc sử dụng nó có thể truy cập tài nguyên, giả mạo danh tính, giải mã dữ liệu hoặc thực hiện hành động được cấp quyền. Ví dụ:

- Mật khẩu và chuỗi kết nối có chứa thông tin xác thực.
- API token, access token và refresh token.
- Khóa riêng của cặp khóa bất đối xứng.
- Khóa mã hóa hoặc khóa ký.
- Credential của tài khoản dịch vụ, tài khoản cơ sở dữ liệu hay tài khoản cloud.
- Mã khôi phục hoặc thông tin xác thực dùng một lần.

Điểm phân biệt cốt lõi là yêu cầu bảo mật. Cấu hình thông thường thường cần tính đúng đắn, tính toàn vẹn và khả năng thay đổi có kiểm soát. Bí mật cần thêm tính bảo mật: chỉ danh tính được phép mới có thể đọc hoặc sử dụng giá trị đó. Bí mật cũng cần toàn vẹn; nếu bị thay bằng giá trị của kẻ tấn công, ứng dụng có thể kết nối đến hệ thống giả hoặc ký dữ liệu bằng khóa sai.

Không phải mọi giá trị cấu hình đều vô hại. Tên máy chủ nội bộ, topology mạng, tên bucket hoặc địa chỉ dịch vụ quản trị có thể tiết lộ cấu trúc hệ thống. Một số giá trị không phải credential nhưng vẫn cần giới hạn phạm vi công bố. Vì vậy, tổ chức nên phân loại theo tác động nếu dữ liệu bị lộ, bị sửa hoặc bị mất, thay vì chỉ dựa vào tên trường.

| Loại dữ liệu | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Cấu hình ít nhạy cảm | Cổng HTTP, mức log, giới hạn timeout | Quản lý phiên bản, review thay đổi, kiểm tra theo môi trường |
| Cấu hình nội bộ | Tên host nội bộ, endpoint quản trị, topology | Giới hạn người xem theo nhu cầu công việc |
| Bí mật xác thực | Mật khẩu, API token, credential | Secret manager, phân quyền tối thiểu, audit và rotation |
| Khóa mật mã | Khóa riêng, khóa mã hóa, khóa ký | KMS hoặc HSM khi phù hợp, hạn chế quyền sử dụng, quản lý vòng đời khóa |

## 2. Vì sao không nên đặt bí mật cùng cấu hình thông thường?

Một tệp cấu hình có thể được lưu trong repository, review qua pull request và phân phối rộng đến nhiều môi trường. Đây là cách phù hợp cho các giá trị cần kiểm soát thay đổi và xem lại lịch sử. Nếu đặt mật khẩu hoặc token trong cùng tệp, mọi người và hệ thống có quyền đọc repository có thể tiếp cận bí mật đó.

Khi bí mật đã được commit, xóa dòng chứa mật khẩu trong commit mới không làm bí mật biến mất khỏi lịch sử Git, bản clone, cache, log hoặc artifact được tạo trước đó. Việc xóa nội dung khỏi nhánh hiện tại chỉ sửa trạng thái hiện hành; credential đã lộ cần được thu hồi hoặc thay mới.

Đưa bí mật vào artifact cũng tạo ra rủi ro lâu dài. Image có thể được sao chép qua registry, cache, máy triển khai và bản sao lưu. Nếu mật khẩu được ghi vào một layer của image, xóa file ở layer sau không nhất thiết loại bỏ dữ liệu khỏi layer trước. Người có quyền tải image có thể phân tích các layer và tìm lại giá trị.

Một số vị trí thường vô tình làm lộ bí mật:

- Mã nguồn, file cấu hình mẫu bị điền giá trị thật và lịch sử commit.
- Dockerfile, build argument, script build hoặc lệnh shell.
- Log của CI/CD, output kiểm thử và báo cáo lỗi.
- URL có chứa user/password hoặc token trong query string.
- Thông báo lỗi, exception, trace và crash dump.
- Shell history, terminal transcript và file tạm.
- Biến môi trường hoặc thông tin tiến trình có thể bị người dùng khác trên máy đọc.
- Tệp backup, bản export cấu hình hoặc bản ghi hỗ trợ khách hàng.

Do đó, quy trình cần ngăn bí mật xuất hiện trong những nơi có phạm vi truy cập rộng hoặc thời gian lưu trữ dài. Khi phải truyền bí mật qua một kênh, cần giới hạn người nhận, thời gian tồn tại và khả năng ghi lại nội dung.

## 3. Lưu bí mật ở đâu?

Một **secret manager** là dịch vụ chuyên quản lý giá trị nhạy cảm. Nó thường cung cấp API đọc bí mật, phân quyền theo danh tính, mã hóa khi lưu và truyền, audit log, phiên bản bí mật và cơ chế rotation. Một số hệ thống còn hỗ trợ tạo credential tạm thời thay vì lưu mật khẩu dài hạn.

Các lựa chọn phổ biến gồm:

- Secret manager do nhà cung cấp cloud cung cấp.
- Vault hoặc dịch vụ quản lý bí mật tự vận hành.
- Key Management Service (KMS) để quản lý khóa mã hóa và các thao tác mật mã.
- Hardware Security Module (HSM) khi cần bảo vệ khóa trong phần cứng chuyên dụng.
- Kho credential được tích hợp với nền tảng triển khai hoặc hệ thống CI/CD.

Nên chọn nơi lưu trữ dựa trên mô hình danh tính, môi trường triển khai, yêu cầu kiểm toán, khả năng phục hồi và cách tích hợp với ứng dụng. Không nên tạo nhiều kho bí mật rời rạc nếu tổ chức đã có nền tảng được quản trị tập trung.

Một kho bí mật phù hợp cần đáp ứng các nguyên tắc:

1. **Mã hóa khi lưu và khi truyền:** dùng cơ chế mã hóa được nền tảng hỗ trợ; bảo vệ khóa mã hóa bằng KMS hoặc cơ chế tương đương khi cần.
2. **Phân quyền tối thiểu:** mỗi workload chỉ được đọc đúng bí mật cần dùng, trong đúng môi trường và khoảng thời gian cần thiết.
3. **Xác thực bằng danh tính workload:** ưu tiên danh tính dịch vụ hoặc cơ chế liên kết danh tính thay vì nhúng một credential dài hạn để đọc các credential khác.
4. **Audit:** ghi lại danh tính, thời điểm và thao tác đọc, sửa, xóa hoặc rotation; tránh ghi giá trị bí mật vào audit log.
5. **Vòng đời:** hỗ trợ tạo, cập nhật, phiên bản hóa, luân chuyển, thu hồi và xóa theo chính sách.
6. **Khả năng phục hồi:** có quy trình backup, phục hồi và kiểm thử quyền truy cập trong tình huống sự cố.

Mã hóa dữ liệu không thay thế phân quyền. Nếu mọi workload đều dùng chung một khóa hoặc một tài khoản có quyền đọc toàn bộ bí mật, phạm vi thiệt hại khi credential bị lộ vẫn rất lớn.

## 4. Đưa cấu hình vào ứng dụng khi chạy

Cấu hình ít nhạy cảm có thể được quản lý trong repository theo từng môi trường hoặc được cung cấp từ hệ thống quản lý cấu hình. Ứng dụng nhận các giá trị này khi khởi động hoặc qua cơ chế cập nhật cấu hình được hỗ trợ.

Ví dụ một tệp cấu hình có thể chứa các giá trị thông thường và chỉ tham chiếu đến bí mật:

~~~yaml
service:
  name: order-api
  port: 8080
  log_level: INFO

database:
  host: db.internal.example
  name: orders
  username_secret_ref: production/orders/db-username
  password_secret_ref: production/orders/db-password
~~~

Các trường có hậu tố **secret_ref** là định danh để ứng dụng hoặc runtime tìm giá trị trong kho bí mật. Chúng không phải username hay password thật. Tên tham chiếu cũng cần được kiểm soát nếu nó tiết lộ thông tin nội bộ.

Tách tham chiếu khỏi giá trị giúp nhóm có thể review cấu hình mà không phải mở quyền đọc bí mật cho tất cả người tham gia review. Thay đổi tên tham chiếu vẫn cần kiểm thử vì một tham chiếu sai có thể làm ứng dụng không khởi động.

## 5. Cung cấp bí mật cho workload

Ứng dụng chỉ có thể sử dụng bí mật khi runtime cung cấp giá trị đó qua một cơ chế được kiểm soát. Có một số cách thường gặp:

### Truy cập trực tiếp qua API của secret manager

Ứng dụng xác thực bằng danh tính workload rồi gọi API để lấy bí mật. Cách này cho phép lấy phiên bản mới mà không cần đóng gói lại image, đồng thời có thể tận dụng credential ngắn hạn. Ứng dụng phải xử lý timeout, lỗi xác thực, giới hạn tốc độ, cache và việc secret bị rotation.

### Mount bí mật thành file

Nền tảng hoặc agent lấy bí mật từ secret manager rồi mount thành file chỉ cho tiến trình hoặc container cần dùng đọc. Cách này thường phù hợp với chứng thư, khóa hoặc thư viện hỗ trợ đọc credential từ file. Cần kiểm soát quyền file, quyền thư mục, người sở hữu và cách cập nhật nội dung sau rotation.

### Cung cấp qua biến môi trường

Một số nền tảng có thể đưa bí mật vào biến môi trường của tiến trình. Cách này dễ tích hợp với nhiều ứng dụng, nhưng cần hiểu giới hạn: biến môi trường có thể xuất hiện trong thông tin tiến trình, bản dump, log debug hoặc công cụ chẩn đoán nếu quyền trên máy không được kiểm soát tốt. Vì vậy, với bí mật có giá trị cao hoặc workload chạy trên hạ tầng nhiều người dùng, nên ưu tiên danh tính workload, API hoặc file mount có quyền hạn phù hợp.

Không có một phương thức phân phối duy nhất phù hợp với mọi ứng dụng. Quyết định cần dựa trên khả năng của runtime, yêu cầu cập nhật nóng, loại bí mật và mô hình đe dọa. Dù dùng phương thức nào, bí mật chỉ nên tồn tại trong phạm vi và thời gian cần thiết.

## 6. Không đưa bí mật vào quá trình build

Build thường diễn ra trong CI runner và tạo artifact được lưu trữ, quét, sao chép và triển khai ở nhiều môi trường. Nếu bí mật production được đưa vào lúc build, nó có thể bị lưu trong layer image, cache, log hoặc artifact trung gian.

Ví dụ Dockerfile chỉ nên đóng gói mã nguồn và tài nguyên cần thiết:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/order-api.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

Ứng dụng nhận cấu hình và bí mật khi chạy thông qua runtime. Dockerfile không chứa mật khẩu, token hoặc khóa riêng. Không dùng build argument như một cách chuyển bí mật dài hạn vào image; build argument và metadata build có thể bị lưu hoặc quan sát tùy công cụ.

Nếu bước build cần xác thực để tải dependency riêng tư, hãy dùng cơ chế secret dành riêng cho build của nền tảng, cấp quyền chỉ đọc và chỉ trong thời gian của bước cần thiết. Không ghi credential vào file được đưa vào context build hoặc layer cuối. Sau khi build xong, credential tạm cần hết hiệu lực hoặc được thu hồi theo chính sách.

Pipeline nên tách rõ:

- **Build identity:** quyền cần thiết để lấy mã nguồn và phụ thuộc.
- **Publish identity:** quyền ghi artifact vào đúng repository.
- **Deploy identity:** quyền triển khai vào môi trường đích.
- **Runtime identity:** quyền mà ứng dụng đang chạy cần để gọi dịch vụ hoặc đọc bí mật.

Không nên dùng một tài khoản có quyền quản trị rộng cho tất cả các bước. Nếu một runner hoặc workload bị xâm nhập, phân tách danh tính sẽ giới hạn quyền mà kẻ tấn công có thể sử dụng.

## 7. Dùng danh tính workload và credential ngắn hạn

Credential dài hạn có thể tồn tại nhiều tháng hoặc nhiều năm. Nếu bị lộ, nó tạo cơ hội truy cập kéo dài cho đến khi bị phát hiện và thu hồi. Credential ngắn hạn giảm khoảng thời gian có thể bị lạm dụng.

Với workload chạy trên cloud hoặc nền tảng hỗ trợ liên kết danh tính, ứng dụng có thể dùng danh tính của workload để nhận token ngắn hạn. Token được cấp theo audience, scope, thời hạn và chính sách cụ thể. Ví dụ, một service chỉ cần đọc bí mật kết nối database có thể được cấp quyền đọc đúng một secret trong môi trường production.

Trong CI/CD, có thể dùng cơ chế federation như OIDC để runner chứng minh danh tính workflow với cloud provider và nhận credential tạm thời. Cách này giúp tránh lưu access key dài hạn trong biến bí mật của pipeline. Trust policy cần giới hạn repository, branch, environment hoặc workflow được phép nhận quyền.

Credential ngắn hạn không tự động an toàn nếu quyền được cấp quá rộng. Cần giới hạn scope, thời hạn, đối tượng sử dụng và điều kiện cấp; đồng thời giám sát việc cấp token và truy cập tài nguyên.

## 8. Phân biệt ConfigMap và Secret trong Kubernetes

Trong Kubernetes, ConfigMap được dùng để cung cấp dữ liệu cấu hình không bí mật cho Pod. Secret được thiết kế để lưu dữ liệu nhạy cảm như token hoặc mật khẩu. Tuy nhiên, việc đặt dữ liệu vào đối tượng Secret không tự động làm nó an toàn.

Một số điểm cần hiểu:

- Dữ liệu trong Kubernetes Secret thường được biểu diễn bằng Base64 trong manifest hoặc khi xem nội dung. Base64 chỉ là mã hóa biểu diễn, không phải mã hóa bảo mật.
- Cần cấu hình encryption at rest cho dữ liệu Secret trong datastore của control plane theo hướng dẫn phiên bản và nền tảng đang sử dụng.
- RBAC cần giới hạn danh tính nào được phép đọc, tạo hoặc sửa Secret. Quyền đọc Pod hoặc quyền tạo Pod trong một namespace cũng có thể tạo đường truy cập gián tiếp đến Secret được mount cho Pod đó.
- Không commit manifest chứa giá trị bí mật đã giải mã hoặc nội dung có thể khôi phục về secret thật vào repository.
- Cần xem xét audit log, quyền truy cập node, backup của datastore và công cụ quan sát có thể thu thập dữ liệu nhạy cảm.

Ví dụ Pod tham chiếu một Secret đã được tạo và quản lý riêng:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-api
spec:
  containers:
    - name: app
      image: registry.example.com/order-api@sha256:VERIFIED_DIGEST
      env:
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: order-db-credentials
              key: password
~~~

Đoạn YAML chỉ minh họa cách tham chiếu Secret; nó không tạo Secret và không chứa giá trị mật khẩu. Trong môi trường thực tế, cần đánh giá liệu biến môi trường có phù hợp hay nên mount secret thành file hoặc tích hợp với external secret manager.

## 9. Rotation, thu hồi và cập nhật bí mật

**Rotation** là thay bí mật đang dùng bằng một giá trị mới theo kế hoạch hoặc khi có sự cố. Rotation giúp giảm thời gian sử dụng credential cũ và hỗ trợ đáp ứng chính sách bảo mật.

Một quy trình rotation cần phối hợp cả phía cấp credential và phía ứng dụng:

1. Tạo credential mới với quyền tương đương hoặc hẹp hơn credential cũ.
2. Lưu phiên bản mới trong secret manager.
3. Cập nhật ứng dụng hoặc runtime để nhận giá trị mới.
4. Kiểm tra kết nối và hành vi của ứng dụng bằng credential mới.
5. Xác nhận không còn workload nào phụ thuộc vào credential cũ.
6. Thu hồi credential cũ và ghi lại kết quả rotation.

Nếu hệ thống hỗ trợ hai credential cùng tồn tại trong thời gian ngắn, có thể dùng giai đoạn chuyển tiếp để tránh gián đoạn. Ví dụ, tạo database user mới, cập nhật dần các instance, xác minh kết nối, rồi mới vô hiệu hóa user cũ. Với một số khóa ký hoặc khóa mã hóa, cần kế hoạch tương thích và khả năng xác minh dữ liệu được tạo bằng khóa trước đó.

Không phải bí mật nào cũng có thể rotation mà không khởi động lại ứng dụng. Một số thư viện chỉ đọc credential lúc startup; một số nền tảng cập nhật file mount nhưng ứng dụng không tự nạp lại. Cần xác định rõ ứng dụng đọc secret khi nào, cache bao lâu và cách reload. Nếu phải restart, rollout cần bảo đảm các instance mới đã khỏe trước khi thay thế instance cũ.

**Thu hồi (revocation)** khác với rotation. Rotation thay giá trị đang dùng bằng giá trị mới; thu hồi làm credential cũ mất khả năng sử dụng. Khi phát hiện token bị lộ, có thể cần thu hồi ngay, kể cả khi việc đó gây gián đoạn, sau đó mới triển khai credential thay thế và khôi phục dịch vụ.

## 10. Xử lý khi bí mật bị lộ

Khi nghi ngờ một bí mật đã bị lộ, xóa giá trị khỏi màn hình hoặc commit mới không đủ để xử lý. Nhóm cần xem bí mật đó có thể cấp quyền gì, ở đâu và trong khoảng thời gian nào.

Một quy trình phản ứng cơ bản:

1. **Giới hạn tác động:** xác định loại bí mật, hệ thống liên quan và quyền mà nó cấp. Nếu có nguy cơ đang bị sử dụng trái phép, thu hồi hoặc vô hiệu hóa credential theo quy trình sự cố.
2. **Thay thế:** tạo giá trị mới, cập nhật secret manager và chuyển workload sang credential mới.
3. **Điều tra:** xem audit log, lịch sử truy cập, pipeline, repository, registry và hệ thống đích trong khoảng thời gian liên quan.
4. **Làm sạch nguồn lộ:** loại bỏ bí mật khỏi log, artifact hoặc repository theo quy trình được kiểm soát; xử lý các bản sao và cache có thể truy cập.
5. **Xác minh:** kiểm tra credential cũ đã bị vô hiệu hóa, credential mới hoạt động và không còn truy cập bất thường.
6. **Cải thiện:** tìm nguyên nhân gốc và thêm kiểm tra ngăn bí mật bị commit, đóng gói hoặc ghi log lần nữa.

Nếu bí mật nằm trong Git history, có thể cần làm sạch lịch sử repository theo quy trình phối hợp với mọi người đang sử dụng repository. Tuy nhiên, việc viết lại lịch sử không thay thế thu hồi credential vì các bản clone và bản sao có thể vẫn tồn tại.

## 11. Ví dụ: cấu hình dịch vụ đặt hàng ở staging và production

Một dịch vụ order API chạy ở hai môi trường. Cả hai dùng cùng một artifact, nhưng tên database, mức log và credential khác nhau.

| Thuộc tính | Staging | Production |
|---|---|---|
| Artifact | Cùng digest đã kiểm thử | Cùng digest đã kiểm thử |
| Database host | Host staging | Host production |
| Database name | orders_staging | orders |
| Log level | DEBUG theo thời hạn kiểm thử | INFO |
| Database credential | Secret thuộc staging | Secret thuộc production |
| Runtime identity | Quyền đọc secret staging | Quyền đọc secret production |

Khi triển khai, pipeline dùng cùng artifact đã được xác minh và cung cấp cấu hình phù hợp cho từng môi trường. Workload staging không có quyền đọc secret production. Workload production không cần biết mật khẩu staging. Việc tách danh tính và phạm vi bí mật làm giảm nguy cơ một môi trường thử nghiệm bị xâm nhập rồi dùng để truy cập dữ liệu thật.

Nếu mật khẩu database production cần rotation, nhóm tạo credential mới, cập nhật secret production và rollout workload theo từng đợt. Sau khi xác minh mọi instance đã kết nối bằng credential mới, nhóm thu hồi credential cũ. Artifact không cần build lại chỉ vì giá trị bí mật thay đổi.

## 12. Checklist quản lý cấu hình và bí mật

Trước và trong khi vận hành một ứng dụng, nhóm có thể kiểm tra:

- [ ] Cấu hình thông thường và bí mật đã được phân loại theo tác động nếu bị lộ hoặc bị sửa.
- [ ] Repository và artifact không chứa credential hoặc khóa riêng thật.
- [ ] Bí mật được lưu trong secret manager hoặc hệ thống chuyên dụng đã được phê duyệt.
- [ ] Dữ liệu được mã hóa khi lưu và khi truyền theo chính sách.
- [ ] Mỗi workload có danh tính riêng và chỉ được đọc các bí mật cần thiết.
- [ ] Credential của CI/CD được phân tách theo build, publish và deploy; ưu tiên token ngắn hạn.
- [ ] Log, trace, crash dump và báo cáo pipeline đã được kiểm soát để không ghi bí mật.
- [ ] Cách phân phối secret được chọn phù hợp với ứng dụng và quyền trên runtime.
- [ ] Rotation, thu hồi và thời hạn credential có người hoặc quy trình chịu trách nhiệm.
- [ ] Có quy trình xử lý khi bí mật bị lộ và có thể xác minh credential cũ đã bị vô hiệu hóa.

Một cấu hình triển khai tốt cho phép nhóm thay đổi hành vi ứng dụng theo môi trường mà không phải tạo lại artifact. Bí mật cần một vòng đời riêng: được cấp cho đúng danh tính, chỉ sử dụng trong phạm vi cần thiết, có thể luân chuyển và thu hồi, đồng thời mọi truy cập quan trọng đều có thể kiểm tra. Khi tách đúng hai loại dữ liệu này, pipeline dễ review hơn, artifact ít rủi ro hơn và việc vận hành production có thể được kiểm soát rõ ràng.
