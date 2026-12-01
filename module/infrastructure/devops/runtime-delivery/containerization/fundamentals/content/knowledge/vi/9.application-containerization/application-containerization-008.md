# Đóng gói chứng chỉ CA và xử lý kết nối TLS từ ứng dụng

Ứng dụng chạy trong container vẫn phải xác minh danh tính máy chủ khi kết nối HTTPS, database, message broker hoặc dịch vụ nội bộ. Việc xác minh này dựa trên chuỗi chứng chỉ TLS và tập CA mà runtime hoặc thư viện ứng dụng tin cậy. Một image tối giản có thể thiếu gói chứng chỉ CA; một môi trường doanh nghiệp có thể dùng CA nội bộ hoặc proxy kiểm tra TLS; một ứng dụng Java, Node.js hay Python cũng có thể sử dụng trust store riêng. Vì vậy, ứng dụng có thể chạy bình thường nhưng thất bại khi gọi dịch vụ qua TLS nếu container không có đúng CA hoặc ứng dụng không đọc đúng trust store.

Để xử lý đúng, cần xác định CA nào ký chứng chỉ máy chủ, cài trust anchor phù hợp vào image hoặc cấu hình trust store của ứng dụng, kiểm tra hostname và chuỗi chứng chỉ, đồng thời quản lý riêng chứng chỉ và khóa riêng dùng cho xác thực client. Không tắt xác minh TLS để né lỗi chứng chỉ.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Đóng gói CA đúng cách giúp ứng dụng kết nối an toàn và có thể triển khai nhất quán giữa máy phát triển, CI và production.

## 1. TLS xác minh máy chủ như thế nào?

Khi ứng dụng kết nối đến một endpoint TLS, máy chủ gửi chứng chỉ leaf (chứng chỉ định danh máy chủ) cùng các chứng chỉ trung gian cần thiết trong chuỗi. Client kiểm tra chữ ký, thời hạn, mục đích sử dụng và tên máy chủ trên chứng chỉ. Chuỗi phải dẫn đến một CA gốc hoặc trust anchor mà client đã tin cậy.

Các thành phần chính:

- **Leaf/server certificate:** chứng chỉ định danh hostname hoặc dịch vụ đang kết nối.
- **Intermediate CA:** CA trung gian ký leaf certificate hoặc CA cấp dưới khác.
- **Root CA:** CA gốc được cấu hình làm trust anchor trong trust store của client.
- **Trust store/CA bundle:** tập chứng chỉ CA mà hệ điều hành, runtime hoặc ứng dụng sử dụng để xác minh chuỗi.

Sơ đồ chuỗi chứng chỉ:

~~~mermaid
flowchart TD
    A[Root CA được client tin cậy] --> B[Intermediate CA]
    B --> C[Leaf certificate của api.internal.example]
    C --> D[Ứng dụng trong container]
    A -. trust anchor trong trust store .-> D
~~~

Sơ đồ biểu diễn quan hệ chữ ký: intermediate ký leaf, còn root CA ký intermediate. Máy chủ thường gửi leaf và intermediate; client cần có root CA tương ứng trong trust store. Không nên yêu cầu máy chủ gửi root CA như một cách thay thế cho việc quản lý trust anchor ở client.

### 1.1. CA certificate khác server certificate

CA certificate xác lập một điểm tin cậy để xác minh các chứng chỉ được CA đó ký. Server certificate xác định một máy chủ cụ thể, chẳng hạn api.internal.example. Đưa server certificate vào trust store như một CA có thể tạo ra cách tin cậy hẹp hoặc sai mục đích, tùy cấu hình. Thực hành thông thường là cài root CA được tổ chức phê duyệt và để máy chủ gửi chuỗi intermediate đầy đủ.

Không cài một chứng chỉ bất kỳ chỉ vì nó làm cho kết nối hết lỗi. Trước khi tin cậy CA nội bộ, hãy xác minh nguồn phát hành, fingerprint hoặc chữ ký qua kênh được tổ chức quản lý. Một CA được thêm vào trust store có thể ký chứng chỉ cho nhiều hostname và làm thay đổi phạm vi những máy chủ mà ứng dụng tin cậy.

### 1.2. Định dạng chứng chỉ

CA bundle trên Linux thường dùng PEM, là một hoặc nhiều chứng chỉ được mã hóa Base64 và đặt giữa các marker:

~~~text
-----BEGIN CERTIFICATE-----
MIIF...
-----END CERTIFICATE-----
~~~

Một file PEM có thể chứa nhiều certificate nối tiếp nhau. DER là dạng nhị phân; nếu công cụ yêu cầu PEM thì cần chuyển đổi đúng định dạng trước khi sử dụng. Không đổi tên file DER thành .crt rồi giả định nội dung đã trở thành PEM.

Có thể xem thông tin chứng chỉ PEM bằng:

~~~bash
openssl x509 -in company-root.crt -noout -subject -issuer -dates -fingerprint -sha256
~~~

Nếu file chứa nhiều chứng chỉ, hãy tách hoặc kiểm tra từng certificate theo công cụ phù hợp. Lệnh trên minh họa cho một certificate PEM đơn.

## 2. Vì sao container có thể thiếu CA?

Các image đầy đủ thường có gói CA mặc định, nhưng image tối giản hoặc image tự xây dựng có thể không cài trust bundle. Một số nguyên nhân thường gặp:

- Dùng image nền tối giản như scratch hoặc một biến thể distroless không chứa CA bundle cần thiết.
- Dùng image runtime mới nhưng chưa cài package ca-certificates.
- Ứng dụng sử dụng trust store riêng thay vì trust store hệ điều hành.
- Tổ chức dùng CA nội bộ nhưng chưa đưa root CA vào image hoặc runtime.
- Container đi qua proxy TLS inspection và client chưa tin cậy CA của proxy.
- CA đã được cập nhật trên host nhưng không tự động xuất hiện trong filesystem của container.
- Chứng chỉ máy chủ thiếu intermediate hoặc hostname không khớp; đây không phải lỗi có thể luôn giải quyết bằng cách thêm CA vào container.

Container có filesystem riêng. Việc cài CA trên host không có nghĩa CA tự động được cài vào mọi image hoặc container. Nếu dùng bind mount trust bundle từ host, cần hiểu rằng container sẽ phụ thuộc cấu hình và vòng đời của host đó; image có thể không còn tái lập giữa các môi trường.

## 3. Cài CA hệ thống vào image Linux

Nếu ứng dụng dùng trust store mặc định của hệ điều hành, hãy cài package CA và đưa chứng chỉ nội bộ đã được xác minh vào đúng thư mục dành cho CA bổ sung.

### 3.1. Debian và Ubuntu

Trên image Debian/Ubuntu, package ca-certificates cung cấp bundle CA và công cụ cập nhật trust store. Chứng chỉ CA nội bộ dạng PEM thường được đặt dưới /usr/local/share/ca-certificates/ với phần mở rộng .crt, sau đó chạy update-ca-certificates.

Ví dụ Dockerfile:

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*

COPY company-root.crt /usr/local/share/ca-certificates/company-root.crt
RUN update-ca-certificates

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

Lệnh cập nhật tạo hoặc cập nhật bundle hệ thống, thường có đường dẫn /etc/ssl/certs/ca-certificates.crt, cùng các liên kết chứng chỉ trong /etc/ssl/certs/. Ứng dụng dùng OpenSSL hoặc thư viện dựa trên trust store hệ thống thường có thể sử dụng bundle này theo cấu hình mặc định.

Không dùng COPY để đưa private key của CA vào image. Chỉ root CA certificate công khai đã được phê duyệt mới được đưa vào trust store.

### 3.2. Alpine Linux

Trên Alpine, cài package ca-certificates và dùng update-ca-certificates tương tự:

~~~dockerfile
FROM alpine:3.21

RUN apk add --no-cache ca-certificates
COPY company-root.crt /usr/local/share/ca-certificates/company-root.crt
RUN update-ca-certificates

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

Tên package, đường dẫn và hành vi cụ thể cần được kiểm tra theo phiên bản image nền. Không giả định image Alpine tối giản đã có CA bundle chỉ vì nó có OpenSSL hoặc curl.

### 3.3. Hệ RHEL và các image tương thích

Trên các hệ dựa trên RHEL, cơ chế quản lý trust thường dùng update-ca-trust và thư mục anchors:

~~~dockerfile
FROM registry.access.redhat.com/ubi9/ubi-minimal

RUN microdnf install -y ca-certificates && microdnf clean all
COPY company-root.crt /etc/pki/ca-trust/source/anchors/company-root.crt
RUN update-ca-trust extract
~~~

Ví dụ này phụ thuộc package manager và công cụ có trong biến thể image. Một số image tối giản dùng microdnf, một số dùng dnf hoặc công cụ khác. Hãy xác minh trên image nền thực tế trước khi sử dụng.

### 3.4. Không sửa trust store bằng cách chép file tùy tiện

Chỉ copy một file certificate vào một thư mục bất kỳ không đảm bảo thư viện TLS sẽ đọc nó. Cần dùng cơ chế cập nhật trust store của bản phân phối hoặc cấu hình đúng đường dẫn bundle cho ứng dụng.

Nếu tự tạo CA bundle, cần giữ định dạng PEM, bảo đảm file chứa đầy đủ certificate cần thiết và đặt quyền đọc phù hợp. Không ghi đè bundle hệ thống bằng một file chỉ có CA nội bộ nếu ứng dụng vẫn cần tin cậy các CA công khai khác. Thường nên bổ sung CA nội bộ qua cơ chế anchors của hệ điều hành để bundle có cả CA công khai lẫn CA được tổ chức phê duyệt.

## 4. Đóng gói CA trong multi-stage và image tối giản

Một số runtime image không có package manager hoặc không có công cụ update-ca-certificates. Có thể chuẩn bị CA bundle trong build stage rồi copy bundle đã tạo sang runtime stage, nhưng cần bảo đảm đường dẫn và định dạng tương thích với runtime image cuối.

Ví dụ khái quát cho hai stage dùng cùng họ Debian:

~~~dockerfile
FROM debian:bookworm-slim AS trust
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
COPY company-root.crt /usr/local/share/ca-certificates/company-root.crt
RUN update-ca-certificates

FROM debian:bookworm-slim AS runtime
COPY --from=trust /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

Ví dụ minh họa việc chuyển bundle đã cập nhật sang stage runtime. Trong thực tế, runtime stage cũng cần các thư viện và package hệ thống mà ứng dụng yêu cầu. Nếu dùng distroless hoặc một nền tảng khác, hãy xác minh đường dẫn CA bundle được runtime hỗ trợ; không mặc định mọi image đều đọc /etc/ssl/certs/ca-certificates.crt.

Với Java, việc copy CA bundle hệ điều hành chưa chắc thay đổi trust store mà JVM đang dùng. Với Node.js hoặc Python, thư viện TLS cũng có thể có lựa chọn trust store riêng. Hãy kiểm tra runtime cụ thể thay vì chỉ nhìn thấy file CA trong image.

### 4.1. Chọn giữa CA trong image và CA mount lúc chạy

| Cách cung cấp | Khi phù hợp | Đánh đổi |
|---|---|---|
| Cài CA vào image | CA ổn định theo môi trường phát hành và cần image tự chứa trust configuration | Thay đổi CA cần build và phát hành image mới |
| Mount CA bundle read-only lúc chạy | CA thay đổi theo môi trường hoặc được quản lý ngoài vòng đời image | Deployment phụ thuộc file mount và cấu hình host/orchestrator |
| Cấu hình trust store riêng của ứng dụng | Ứng dụng cần tập CA độc lập hoặc runtime không dùng trust store hệ thống | Cần duy trì cấu hình riêng cho từng runtime |

Nếu dùng mount, hãy mount đúng đường dẫn mà ứng dụng đọc, đặt read-only và quản lý phiên bản bundle. Tránh mount một file rỗng hoặc một bundle thiếu CA công khai làm ứng dụng chỉ tin cậy một tập chứng chỉ ngoài dự kiến.

## 5. Cấu hình CA theo runtime và thư viện ứng dụng

Không phải mọi ứng dụng đều sử dụng cùng một trust store. Một container có thể chứa CA hệ thống đúng nhưng vẫn gặp lỗi vì thư viện ứng dụng dùng CA bundle riêng. Trước khi thay đổi, cần xác định runtime, thư viện HTTP/TLS và cấu hình hiện hành.

### 5.1. OpenSSL và curl

Các chương trình dùng OpenSSL thường tìm CA theo đường dẫn mặc định được build vào thư viện hoặc theo biến môi trường. Có thể chỉ định bundle khi kiểm tra bằng curl:

~~~bash
curl --cacert /etc/ssl/certs/ca-certificates.crt https://api.internal.example/health
~~~

Một số biến môi trường thường gặp:

- SSL_CERT_FILE: đường dẫn đến CA bundle dạng file trong các thư viện hỗ trợ biến này.
- SSL_CERT_DIR: thư mục chứa CA certificate theo định dạng và cách lập chỉ mục mà thư viện hỗ trợ.
- CURL_CA_BUNDLE: bundle CA mà curl có thể dùng theo cấu hình build của nó.

Hỗ trợ biến môi trường và thứ tự ưu tiên có thể khác theo phiên bản thư viện hoặc cách build. Kiểm tra tài liệu của runtime và dùng tùy chọn chỉ định CA trực tiếp khi cần chẩn đoán.

### 5.2. Python và Requests

Python có nhiều thư viện TLS. requests thường sử dụng CA bundle của certifi trong nhiều cách cài đặt. Nếu ứng dụng cần CA nội bộ, có thể cấu hình rõ bundle:

~~~dockerfile
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
~~~

Hoặc chỉ định trong code:

~~~python
import requests

response = requests.get(
    "https://api.internal.example/health",
    verify="/etc/ssl/certs/ca-certificates.crt",
    timeout=10,
)
response.raise_for_status()
~~~

Nếu dùng verify với một file bundle riêng, file đó phải chứa tất cả CA mà ứng dụng cần tin cậy. Không thay bằng verify=False; tùy chọn đó tắt xác minh chứng chỉ và khiến kết nối dễ bị giả mạo.

### 5.3. Node.js

Node.js có cơ chế quản lý CA riêng và hành vi mặc định phụ thuộc phiên bản, bản build và tùy chọn khởi chạy. Có thể bổ sung CA bằng biến:

~~~dockerfile
ENV NODE_EXTRA_CA_CERTS=/etc/ssl/certs/company-root.pem
~~~

File được trỏ đến phải chứa certificate PEM hợp lệ. Biến NODE_EXTRA_CA_CERTS được đọc khi tiến trình Node khởi động; thay đổi biến sau khi process đã chạy không cập nhật trust store của process đó. Nếu ứng dụng truyền tùy chọn ca riêng cho một TLS client, cần kiểm tra cách tùy chọn đó tương tác với CA mặc định và CA bổ sung theo tài liệu phiên bản Node đang dùng.

Không đặt NODE_TLS_REJECT_UNAUTHORIZED=0 để bỏ xác minh TLS trong production. Cách đó làm mất kiểm tra danh tính máy chủ.

### 5.4. Java và JVM truststore

JVM thường sử dụng truststore Java, phổ biến là cacerts trong thư mục bảo mật của JRE/JDK. Truststore Java có thể độc lập với bundle CA hệ thống. Vì vậy, cài CA vào /etc/ssl/certs chưa chắc đủ cho ứng dụng Java.

Có thể tạo truststore riêng chứa CA nội bộ:

~~~bash
keytool -importcert -noprompt -trustcacerts -alias company-root -file company-root.crt -keystore /opt/app/truststore.p12 -storetype PKCS12 -storepass changeit
~~~

Ví dụ tạo một truststore riêng chỉ chứa CA nội bộ và đặt mật khẩu minh họa để lệnh chạy không cần tương tác. Khi cấu hình javax.net.ssl.trustStore trỏ đến truststore riêng, JVM dùng truststore đó cho việc xác minh; nó không tự động hợp nhất với cacerts mặc định. Nếu ứng dụng còn gọi dịch vụ dùng CA công khai, cần đưa các root CA công khai cần thiết vào truststore riêng hoặc cập nhật cacerts mặc định thay vì thay thế nó bằng một truststore chỉ có CA nội bộ.

~~~dockerfile
ENV JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=/opt/app/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12 -Djavax.net.ssl.trustStorePassword=changeit"
~~~

Mật khẩu changeit chỉ là giá trị minh họa, cần chọn và quản lý theo chính sách của tổ chức. Truststore chỉ chứa CA công khai có thể được đóng gói trong image nếu tổ chức chấp nhận; cần bảo vệ quyền ghi để process ứng dụng không thể sửa trust anchors. Nếu ứng dụng dùng truststore riêng trong code hoặc HTTP client, hãy kiểm tra cấu hình của client đó.

Có thể kiểm tra alias và certificate trong truststore bằng:

~~~bash
keytool -list -keystore /opt/app/truststore.p12 -storetype PKCS12
~~~

### 5.5. Go và các ứng dụng dùng system root pool

Trên Linux, nhiều ứng dụng Go dùng system certificate pool khi gọi TLS theo mặc định. Vì vậy, cài CA vào trust store hệ điều hành thường là cách phù hợp. Go cũng có thể hỗ trợ SSL_CERT_FILE và SSL_CERT_DIR để chỉ định nguồn CA trên một số nền tảng.

Nếu ứng dụng tự tạo tls.Config và gán RootCAs bằng một pool mới, pool đó có thể thay thế hành vi lấy system roots mặc định. Cần kiểm tra code ứng dụng: nếu muốn bổ sung CA nội bộ, hãy khởi tạo system pool rồi thêm certificate vào pool khi nền tảng hỗ trợ, thay vì tạo pool rỗng chỉ chứa một CA nếu ứng dụng còn phải gọi dịch vụ công khai.

### 5.6. .NET và các runtime khác

Ứng dụng .NET trên Linux thường dựa vào trust store của hệ điều hành thông qua nền tảng TLS. Cách cấu hình cụ thể phụ thuộc phiên bản .NET, image nền và handler HTTP đang dùng. Các runtime khác cũng có thể dùng trust store hệ thống hoặc bundle riêng.

Không nên áp dụng một biến môi trường chung cho mọi ngôn ngữ. Hãy xác định thư viện TLS cụ thể, xem tài liệu phiên bản runtime và thử nghiệm bằng đúng binary chạy trong container.

## 6. Kết nối qua proxy TLS inspection

Trong một số mạng doanh nghiệp, proxy trung gian giải mã và mã hóa lại kết nối TLS. Ứng dụng nhìn thấy chứng chỉ được ký bởi CA của tổ chức thay vì CA công khai của website đích. Nếu container không tin cậy CA của proxy, kết nối có thể báo lỗi unknown issuer hoặc certificate verify failed.

Để xử lý:

1. Xác nhận ứng dụng thực sự đi qua proxy theo cấu hình HTTPS_PROXY hoặc cấu hình client.
2. Lấy root CA của proxy từ kênh phân phối chính thức của tổ chức.
3. Xác minh fingerprint và thời hạn CA.
4. Cài CA vào trust store hệ thống hoặc trust store riêng của runtime.
5. Kiểm tra NO_PROXY cho các dịch vụ nội bộ không nên đi qua proxy.
6. Thử kết nối từ chính container và xem chuỗi certificate mà client nhận được.

Ví dụ biến môi trường cho proxy:

~~~dockerfile
ENV HTTPS_PROXY=http://proxy.internal.example:8080
ENV HTTP_PROXY=http://proxy.internal.example:8080
ENV NO_PROXY=localhost,127.0.0.1,.internal.example
~~~

Địa chỉ và danh sách trên chỉ là ví dụ. Không đưa credential proxy vào Dockerfile bằng ENV hoặc ARG. Nếu proxy cần xác thực, cấp credential bằng secret phù hợp lúc chạy và bảo đảm log không in thông tin đó.

Proxy TLS inspection thay đổi mô hình tin cậy vì CA của proxy có thể ký chứng chỉ thay mặt nhiều hostname. Chỉ cài CA này khi chính sách bảo mật của tổ chức yêu cầu và đã xác minh nguồn gốc. Không chấp nhận CA không rõ nguồn chỉ để làm cho request thành công.

## 7. Phân biệt trust store với chứng chỉ client trong mTLS

TLS một chiều thường yêu cầu client xác minh chứng chỉ máy chủ. Mutual TLS (mTLS) bổ sung việc máy chủ xác minh chứng chỉ client. Hai chiều xác thực có thể dùng CA khác nhau:

- Client dùng trust store để xác minh server certificate.
- Client gửi client certificate và chứng minh quyền sở hữu private key tương ứng khi server yêu cầu.
- Server có trust store riêng để xác minh client certificate.

Chứng chỉ client và private key không phải CA certificate. Không đưa private key vào image, Dockerfile, build argument, source repository hoặc image layer. Cung cấp chúng lúc chạy thông qua secret manager, Kubernetes Secret hoặc cơ chế quản lý bí mật của nền tảng; mount read-only với quyền file hạn chế.

Ví dụ ứng dụng cần hai file được mount lúc chạy:

~~~text
/run/secrets/client.crt
/run/secrets/client.key
~~~

Ứng dụng được cấu hình đường dẫn đến client certificate và private key. Root CA để xác minh server có thể nằm trong image hoặc trust store được mount riêng. Không gộp client private key vào CA bundle.

## 8. Kiểm tra TLS từ bên trong container

Khi ứng dụng gặp lỗi TLS, hãy kiểm tra từ đúng image và container vì môi trường host có thể có trust store, DNS, proxy và thư viện khác.

### 8.1. Xác nhận CA bundle có mặt

~~~bash
ls -l /etc/ssl/certs/ca-certificates.crt
openssl version
~~~

Đường dẫn bundle phụ thuộc bản phân phối. Nếu file không tồn tại, kiểm tra package CA và cơ chế trust store của image. Nếu ứng dụng Java hoặc runtime có trust store riêng, kiểm tra cả trust store đó.

### 8.2. Kiểm tra chuỗi chứng chỉ với OpenSSL

~~~bash
openssl s_client -connect api.internal.example:443 -servername api.internal.example -verify_hostname api.internal.example -CAfile /etc/ssl/certs/ca-certificates.crt -verify_return_error </dev/null
~~~

Tùy chọn -servername gửi SNI để máy chủ chọn đúng chứng chỉ cho hostname. -CAfile chỉ định bundle tin cậy và -verify_return_error yêu cầu lỗi xác minh được phản ánh trong kết quả. Hãy xem phần verify return code và thông tin chain.

Lệnh này kiểm tra chuỗi theo CA bundle và hostname theo tùy chọn verify_hostname. Một kết nối TLS thành công ở OpenSSL không bảo đảm ứng dụng dùng cùng thư viện hoặc cùng trust store.

### 8.3. Kiểm tra bằng curl

~~~bash
curl --verbose --fail https://api.internal.example/health
~~~

Nếu cần kiểm tra một CA bundle cụ thể:

~~~bash
curl --cacert /etc/ssl/certs/ca-certificates.crt --verbose --fail https://api.internal.example/health
~~~

Không dùng curl -k hoặc --insecure để kết luận rằng kết nối đã được cấu hình đúng. Các tùy chọn này bỏ qua xác minh chứng chỉ.

### 8.4. Kiểm tra bằng runtime thật

Sau khi OpenSSL hoặc curl thành công, hãy chạy smoke test bằng chính ứng dụng:

- Java: gọi endpoint bằng HTTP client mà ứng dụng sử dụng.
- Python: thực hiện request bằng Requests hoặc thư viện thực tế.
- Node.js: chạy request qua client TLS/HTTP trong ứng dụng.
- Go: chạy binary và xác minh system roots hoặc cấu hình tls.Config.

Nếu công cụ dòng lệnh thành công nhưng ứng dụng thất bại, khả năng cao ứng dụng dùng trust store riêng, CA bundle riêng hoặc cấu hình TLS khác. Kiểm tra log ứng dụng và đường dẫn trust store thay vì thay đổi toàn bộ hệ thống một cách tùy tiện.

## 9. Chẩn đoán lỗi TLS thường gặp

| Lỗi hoặc triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| unknown authority hoặc unable to get local issuer certificate | Thiếu root CA, thiếu intermediate hoặc server gửi chain chưa đầy đủ | Xem chain bằng OpenSSL; kiểm tra trust store và cấu hình server |
| certificate has expired | Leaf hoặc CA đã hết hạn | Kiểm tra thời hạn từng certificate và đồng hồ hệ thống |
| not yet valid | Đồng hồ container/host sai hoặc chứng chỉ có thời điểm hiệu lực trong tương lai | Kiểm tra thời gian hệ thống và trường validity |
| hostname mismatch | URL không khớp SAN của certificate | Dùng hostname đúng; kiểm tra DNS và SAN |
| handshake failure | Không tương thích protocol, cipher, client certificate hoặc chính sách server | Xem log hai phía và cấu hình TLS |
| Chỉ lỗi khi đi qua proxy | Container chưa tin CA của proxy hoặc cấu hình proxy sai | Kiểm tra proxy, chain và NO_PROXY |
| curl thành công nhưng ứng dụng lỗi | Ứng dụng dùng CA bundle hoặc trust store khác | Kiểm tra runtime, biến môi trường và code client |
| Server từ chối client certificate | mTLS thiếu certificate, sai private key hoặc CA phía server không tin cậy | Kiểm tra client cert, key pair và cấu hình server |

### 9.1. Lỗi thiếu intermediate certificate

Nếu máy chủ không gửi intermediate cần thiết, một số client có thể không xây dựng được chuỗi đến root CA. Thêm một intermediate bất kỳ vào trust store của container có thể che lỗi cấu hình server và làm thay đổi phạm vi tin cậy. Cách xử lý ưu tiên là cấu hình máy chủ gửi đầy đủ intermediate chain theo yêu cầu của TLS server.

Nếu tổ chức có yêu cầu trust anchor đặc biệt hoặc sử dụng private PKI, hãy làm theo kiến trúc PKI đã được phê duyệt. Không biến mọi intermediate nhận được từ kết nối lỗi thành root CA được tin cậy.

### 9.2. Lỗi hostname và SNI

Một certificate có thể hợp lệ về chữ ký nhưng không hợp lệ cho hostname ứng dụng đang gọi. Client phải xác minh SAN (Subject Alternative Name) phù hợp với hostname. Khi kết nối bằng IP trong khi certificate chỉ có DNS name, xác minh có thể thất bại.

SNI cho phép client gửi hostname trong TLS handshake để server chọn certificate đúng khi nhiều virtual host dùng chung địa chỉ IP. Dùng URL hostname chính xác và cấu hình DNS đúng; không tắt hostname verification để bỏ qua mismatch.

### 9.3. Đồng hồ hệ thống

Xác minh thời hạn certificate phụ thuộc đồng hồ hệ thống. Container thường dùng đồng hồ kernel của host; nếu host lệch thời gian, nhiều container có thể cùng gặp lỗi not yet valid hoặc expired. Kiểm tra thời gian ở host và trong container trước khi thay đổi certificate.

## 10. Quản lý CA rotation và cập nhật image

CA có thể được thay thế do hết hạn, thay đổi chính sách, sự cố khóa hoặc chuyển đổi hạ tầng PKI. Nếu root CA mới được triển khai, ứng dụng cần tin cậy CA mới trước khi dịch vụ bắt đầu trình chứng chỉ được ký bởi CA đó.

Một quy trình rotation an toàn thường gồm:

1. Nhận root CA mới từ nguồn chính thức và xác minh fingerprint qua kênh độc lập.
2. Cập nhật bundle để có cả CA cũ và CA mới trong giai đoạn chuyển tiếp nếu kiến trúc PKI yêu cầu.
3. Build image mới hoặc cập nhật trust bundle được mount.
4. Triển khai thử vào môi trường kiểm thử và xác minh kết nối tới endpoint dùng chain mới.
5. Rollout image/cấu hình mới đến các workload.
6. Chuyển máy chủ sang certificate chain mới theo kế hoạch.
7. Xác nhận không còn client cần CA cũ trước khi loại bỏ trust anchor cũ.
8. Theo dõi lỗi handshake và hoàn tất thu hồi CA cũ theo chính sách.

Không xóa CA cũ quá sớm khi vẫn còn endpoint dùng certificate chain cũ. Cũng không giữ CA đã bị thu hồi hoặc không còn được phép tin cậy vô thời hạn. Việc giữ đồng thời CA cũ và mới chỉ nên là giai đoạn chuyển tiếp có thời hạn và được quản lý.

### 10.1. CA trong image và tính bất biến

Nếu CA được đóng gói trong image, thay đổi CA cần tạo image mới và rollout container mới. Đây là hành vi phù hợp với mô hình image bất biến: mọi replica cùng phiên bản có cùng tập trust anchor.

Nếu CA được mount lúc chạy, cần quản lý phiên bản bundle và cơ chế cập nhật. Một số ứng dụng chỉ đọc trust store lúc khởi động; sau khi thay file, có thể cần restart process hoặc container để ứng dụng nạp lại CA.

### 10.2. Không đưa private key vào image khi rotation

CA root certificate là dữ liệu công khai dùng để xác minh chữ ký. Private key CA là tài sản cực kỳ nhạy cảm và không bao giờ được đóng gói vào image ứng dụng. Tương tự, private key client dùng cho mTLS cần được cấp qua secret store lúc chạy, có quyền truy cập hạn chế và quy trình rotation riêng.

## 11. Bảo mật và vận hành

Khi quản lý CA trong container, cần duy trì các nguyên tắc:

- Chỉ tin cậy CA từ nguồn đã được xác minh và có chủ sở hữu rõ ràng.
- Giữ hostname verification và certificate chain validation luôn bật.
- Không dùng verify=False, curl -k, --insecure hoặc NODE_TLS_REJECT_UNAUTHORIZED=0 trong production.
- Không đưa private key, password, token hoặc credential vào Dockerfile, build args, image layer hay log.
- Cài CA vào trust store phù hợp với bản phân phối và runtime của ứng dụng.
- Giữ cả CA công khai và CA nội bộ cần thiết; không ghi đè bundle hệ thống bằng một danh sách thiếu.
- Đặt quyền trust store chỉ đọc với ứng dụng nếu không cần cập nhật lúc chạy.
- Ghi nhận fingerprint, thời hạn, nguồn phát hành và ngày rotation của CA.
- Kiểm tra TLS từ bên trong container và bằng chính thư viện mà ứng dụng sử dụng.
- Theo dõi lỗi certificate verification sau khi cập nhật image, proxy hoặc PKI.

## 12. Ví dụ triển khai ứng dụng Java gọi API nội bộ

Giả sử một ứng dụng Java gọi https://orders-api.internal.example. Endpoint sử dụng certificate do CA nội bộ ký. Image runtime là Debian-based và ứng dụng dùng JVM truststore.

Trước tiên, quản trị viên nhận company-root.crt từ PKI nội bộ và xác minh fingerprint. Dockerfile cập nhật cacerts mặc định của JDK để thêm CA nội bộ, rồi chuyển truststore đó sang image JRE cùng artifact ứng dụng:

~~~dockerfile
FROM eclipse-temurin:21-jdk-jammy AS trust
COPY company-root.crt /tmp/company-root.crt
RUN keytool -importcert -noprompt -trustcacerts -alias company-root -file /tmp/company-root.crt -cacerts -storepass changeit

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY --from=trust /opt/java/openjdk/lib/security/cacerts /opt/java/openjdk/lib/security/cacerts
COPY app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Ví dụ dùng cùng họ image Temurin Jammy ở hai stage và cập nhật trực tiếp cacerts mặc định của JDK, nhờ vậy các CA công khai có sẵn được giữ lại cùng CA nội bộ. Đường dẫn JAVA_HOME có thể thay đổi theo image; hãy xác minh đường dẫn truststore trên tag thực tế trước khi dùng. Giá trị changeit là mật khẩu minh họa mặc định thường gặp, cần điều chỉnh theo chính sách tổ chức và bảo vệ quyền ghi của file.

Sau khi build, chạy container trong môi trường kiểm thử và xác minh:

~~~bash
docker run --rm example/orders-service:1.0
~~~

Kiểm tra kết nối từ ứng dụng, log handshake và xác nhận hostname orders-api.internal.example khớp SAN trên server certificate. Nếu lỗi vẫn xuất hiện, kiểm tra chain mà server gửi, truststore JVM đang nạp và thời hạn certificate. Không tắt xác minh hostname hoặc trust manager để làm cho request chạy qua.

## 13. Checklist trước khi phát hành image

- Đã xác định ứng dụng dùng trust store hệ điều hành hay trust store riêng của runtime.
- Root CA được nhận từ nguồn chính thức và fingerprint đã được xác minh.
- CA certificate đúng định dạng PEM hoặc định dạng mà công cụ yêu cầu.
- Không đưa private key CA hoặc client private key vào image.
- CA được cài bằng cơ chế đúng của bản phân phối hoặc được cấu hình rõ cho ứng dụng.
- Image runtime cuối thực sự chứa bundle/truststore mà ứng dụng đọc.
- CA công khai cần thiết vẫn được giữ trong bundle.
- Hostname verification, chain validation và thời hạn certificate vẫn được kiểm tra.
- Proxy và NO_PROXY được cấu hình theo môi trường.
- Kết nối được kiểm tra từ container và bằng runtime thật.
- Có kế hoạch rotation CA, rollout image và loại bỏ CA cũ.
- Log không ghi token, private key, password hoặc nội dung secret.

## 14. Những hiểu lầm thường gặp

**“Host đã cài CA nên container cũng tin cậy CA đó.”** Container có filesystem và trust store riêng. CA cần được đóng gói, mount hoặc cấu hình trong runtime của container.

**“Chỉ cần copy file .crt vào bất kỳ thư mục nào.”** Thư viện TLS chỉ đọc các vị trí hoặc bundle được cấu hình. Dùng cơ chế cập nhật trust store của bản phân phối hoặc chỉ định đúng đường dẫn.

**“Thêm server certificate vào trust store là cách chuẩn để sửa lỗi.”** Trust anchor thông thường là root CA được phê duyệt. Máy chủ cần gửi chain intermediate đầy đủ; không tùy tiện biến leaf certificate thành CA tin cậy.

**“Mọi runtime dùng chung CA bundle hệ điều hành.”** Java, Node.js, Python và ứng dụng tự cấu hình TLS có thể dùng trust store hoặc CA bundle riêng.

**“Secret mount và CA certificate là cùng một loại dữ liệu.”** CA public certificate dùng để xác minh chữ ký; private key và credential là bí mật cần quản lý riêng.

**“Tắt xác minh TLS là giải pháp tương đương cài CA.”** Tắt xác minh loại bỏ khả năng kiểm tra danh tính máy chủ và làm kết nối dễ bị tấn công trung gian.

**“CA mới được cài là mọi ứng dụng đang chạy sẽ tự nạp lại.”** Một số runtime đọc trust store khi khởi động. Cần restart hoặc reload theo hành vi của ứng dụng và triển khai.

## 15. Nguyên tắc kết luận

Để kết nối TLS hoạt động an toàn trong container, hãy xác định đúng CA cần tin cậy, xác minh nguồn gốc certificate, cài nó vào trust store mà runtime thực sự sử dụng và kiểm tra toàn bộ chain cùng hostname từ bên trong container. Nếu có proxy TLS inspection, cấu hình CA của proxy theo chính sách tổ chức. Nếu dùng mTLS, quản lý client certificate và private key như secret runtime, tách biệt với CA bundle.

CA được đóng gói trong image giúp môi trường chạy nhất quán và có thể truy vết theo phiên bản image. CA mount lúc chạy phù hợp khi trust bundle được quản lý theo môi trường, nhưng cần có quy trình cập nhật và reload. Dù chọn cách nào, xác minh TLS phải luôn được bật, CA phải có nguồn tin cậy và quá trình rotation phải được triển khai có kiểm soát.
