# Dùng groupId không có quyền hoặc nhầm nó với tên package bắt buộc

## 1. Hiểu đúng GAV, groupId và namespace

Một artifact Maven được định danh bằng ba thành phần:

- **groupId:** nhóm hoặc phạm vi dự án phát hành artifact.
- **artifactId:** tên component cụ thể trong nhóm đó.
- **version:** phiên bản của component.

Ba giá trị tạo thành tọa độ GAV:

~~~text
com.example.libs:slugify-core:1.2.0
|----------------|------------|---|
     groupId      artifactId version
~~~

Trong Maven Central, groupId còn liên quan đến quyền publish. Publisher phải được cấp quyền trên một **namespace** phù hợp trước khi phát hành. Namespace thường được xác minh bằng domain DNS hoặc tài khoản trên dịch vụ lưu trữ mã nguồn. Namespace là cơ chế quản lý quyền publisher và thường đóng vai trò prefix của các groupId mà publisher được phép sử dụng.

Đây là hai câu hỏi khác nhau:

1. **Tên tọa độ có hợp lý không?** Đây là quyết định thiết kế GAV của dự án.
2. **Tài khoản có quyền publish tọa độ đó không?** Đây là vấn đề namespace và authorization của Central.

Một groupId nhìn giống tên công ty hoặc package Java không tự chứng minh publisher có quyền sử dụng nó. Tương tự, một package Java tồn tại trong source code cũng không cấp quyền publish namespace tương ứng.

~~~mermaid
flowchart TD
    A["Chọn tọa độ GAV"] --> B["groupId"]
    B --> C{"Namespace publisher quản lý?"}
    C -->|Không| D["Không được publish groupId này"]
    C -->|Có| E["Kiểm tra quyền user / organization"]
    E --> F{"Có publisher permission?"}
    F -->|Không| G["Cấp quyền đúng account / organization"]
    F -->|Có| H["Kiểm tra POM và artifact"]
    H --> I["Build, ký và upload"]
    J["Java package trong source"] -. "không cấp quyền publish" .-> B
~~~

## 2. groupId không phải tên package Java bắt buộc

Một nhầm lẫn phổ biến là cho rằng nếu source code khai báo package:

~~~java
package io.acme.slugify;
~~~

thì POM bắt buộc phải khai báo:

~~~xml
<groupId>io.acme.slugify</groupId>
~~~

Điều này không đúng. groupId là tọa độ của artifact trong repository; package Java là namespace của class ở cấp source/bytecode. Chúng có thể được đặt theo cùng một quy ước để dễ nhận biết, nhưng Maven không yêu cầu chúng phải giống hệt nhau.

Ví dụ hợp lệ về mặt cấu trúc:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.0</version>
~~~

Trong khi source code có thể dùng:

~~~java
package io.acme.text.slug;
~~~

JAR có thể chứa class tại:

~~~text
io/acme/text/slug/Slugifier.class
~~~

Còn Maven Central lưu artifact theo tọa độ:

~~~text
com/acme/platform/slugify-core/1.2.0/
  slugify-core-1.2.0.pom
  slugify-core-1.2.0.jar
~~~

Hai đường dẫn này phục vụ hai mục đích khác nhau:

| Thành phần | Được dùng để | Ví dụ |
| --- | --- | --- |
| groupId | Định danh nhóm artifact và tạo đường dẫn repository | com.acme.platform |
| artifactId | Định danh component trong nhóm | slugify-core |
| version | Chọn bản phát hành | 1.2.0 |
| Java package | Định danh class trong source và bytecode | io.acme.text.slug |
| Class path trong JAR | Đường dẫn class sau khi biên dịch | io/acme/text/slug/Slugifier.class |

Không có quy tắc bắt buộc groupId phải bằng package Java. Có thể chọn package Java trùng với groupId để thống nhất quy ước; đây là lựa chọn thiết kế, không phải điều kiện bắt buộc của Maven Central.

### 2.1. Quy ước đặt tên không đồng nghĩa với quyền sở hữu

Apache Maven khuyến nghị groupId thường theo tên miền đảo ngược mà tổ chức kiểm soát, ví dụ:

~~~text
example.com       -> com.example
acme.io           -> io.acme
platform.acme.io  -> io.acme.platform
~~~

Quy ước này giúp groupId có tính duy nhất và dễ nhận biết nguồn gốc dự án. Tuy nhiên, việc tự viết một chuỗi theo dạng reverse-domain không tạo ra quyền publish. Publisher vẫn phải xác minh namespace tương ứng và được cấp quyền trong Central.

Sonatype cũng nêu rõ groupId không bắt buộc phải khớp cấu trúc package Java. Với domain có dấu gạch nối, ví dụ my-domain.com, namespace có thể là com.my-domain; dấu gạch nối được chấp nhận trong groupId và không buộc dự án phải đổi tên package Java để giống namespace.

## 3. Namespace kiểm soát quyền publish như thế nào?

### 3.1. Namespace là phạm vi quyền, không phải package prefix trong source

Giả sử tổ chức kiểm soát domain example.com và đã xác minh namespace:

~~~text
com.example
~~~

Publisher được cấp quyền trên namespace này có thể phát hành các groupId thuộc nhánh đó, ví dụ:

~~~text
com.example
com.example.libs
com.example.platform
com.example.platform.testing
~~~

Nhưng namespace này không cấp quyền cho groupId ngoài nhánh:

~~~text
org.example
com.acme
net.example
~~~

Ví dụ, nếu source code đang dùng package io.example.libs thì điều đó không tự cho phép publisher phát hành groupId io.example.libs. Muốn dùng groupId này, publisher cần có namespace hợp lệ và quyền tương ứng.

### 3.2. Quyền trên namespace cha và namespace con

Central hỗ trợ tổ chức namespace theo quan hệ cha/con. Publisher được cấp quyền trên namespace cha thường được phép publish các namespace con bên dưới nó. Chiều ngược lại không tự động đúng.

| Quyền được cấp | GroupId có thể publish | GroupId không được suy ra từ quyền này |
| --- | --- | --- |
| com.example | com.example, com.example.libs, com.example.platform.tools | org.example |
| com.example.libs | com.example.libs, com.example.libs.parser | com.example, com.example.platform |
| io.github.myuser | io.github.myuser và các groupId con thuộc namespace đó | io.github.otheruser |

Vì vậy, nếu tài khoản chỉ có quyền trên com.example.libs, không thể dùng quyền đó để phát hành com.example hoặc com.example.platform.

Không nên tự tạo namespace con chỉ để làm cho groupId khớp package. Hãy chọn namespace phản ánh quyền sở hữu thực tế và mô hình quản trị publisher của dự án.

### 3.3. Namespace theo domain

Với domain do tổ chức sở hữu:

| Domain kiểm soát | Namespace thường dùng |
| --- | --- |
| example.com | com.example |
| acme.io | io.acme |
| my-domain.com | com.my-domain |
| www.springframework.org | org.springframework |

Sonatype có ví dụ subdomain.example.com ánh xạ về com.example. Hãy làm theo namespace mà Portal cho phép đăng ký và xác minh; không tự suy ra rằng mọi subdomain đều tạo được một namespace con độc lập.

Sonatype yêu cầu chứng minh quyền kiểm soát domain thông qua DNS TXT record. Verification Key được cấp trong Central Publisher Portal phải được đặt ở đúng domain mà Sonatype yêu cầu kiểm tra.

Ví dụ với namespace com.example, domain chứng minh là example.com. Không tự đặt TXT record ở một domain khác chỉ vì tên đó trông gần với groupId.

### 3.4. Namespace theo dịch vụ lưu trữ mã nguồn

Với các dịch vụ code hosting được hỗ trợ, publisher cá nhân có thể dùng namespace gắn với username, ví dụ:

~~~text
GitHub:    io.github.myusername
GitLab:    io.gitlab.myusername
Gitee:     io.gitee.myusername
Bitbucket: io.bitbucket.myusername
~~~

Cơ chế này xác minh quyền kiểm soát tài khoản/repository. Nó không có nghĩa mọi package Java bắt đầu bằng io.github.myusername đều được tự động publish từ mọi account; publisher vẫn cần đăng ký và được cấp namespace phù hợp trong Portal.

## 4. Những sai lầm thường gặp khi chọn groupId

| Sai lầm | Ví dụ | Vì sao sai | Cách sửa |
| --- | --- | --- | --- |
| Dùng domain không thuộc quyền kiểm soát | Chọn org.vendor dù tổ chức chỉ kiểm soát acme.io | Không chứng minh được quyền namespace | Dùng namespace từ domain/tài khoản mà publisher thực sự kiểm soát |
| Nghĩ package Java quyết định groupId | Package io.acme.parser nên đặt groupId io.acme.parser dù chưa có namespace | Package không cấp quyền publish | Chọn groupId thuộc namespace đã xác minh; giữ package theo thiết kế source |
| Tự đảo tên miền sai thứ tự | acme.io thành acme.io thay vì io.acme | Không theo convention reverse-domain | Dùng io.acme và xác minh domain acme.io |
| Dùng groupId quá rộng | com hoặc org | Không phản ánh quyền sở hữu cụ thể, dễ xung đột | Dùng namespace cụ thể thuộc domain/tài khoản |
| Dùng namespace của bên thứ ba | com.google.mytool khi không có quyền từ Google | Tên giống tổ chức khác không tạo quyền | Dùng namespace riêng hoặc xin quyền chính thức |
| Nhầm artifactId với groupId | slugify-core dùng làm groupId | Mất cấu trúc nhóm và dễ va chạm | Tách groupId và artifactId theo GAV |
| Dùng groupId con ngoài phạm vi quyền | Chỉ có com.acme.libs nhưng publish com.acme.platform | Namespace con không cấp ngược quyền cho namespace cha/nhánh khác | Yêu cầu quyền đúng hoặc đổi groupId theo namespace được cấp |
| Dùng sai account | Namespace thuộc account OSSRH cũ nhưng đăng nhập social account mới | Quyền có thể gắn với account khác | Đăng nhập đúng account hoặc yêu cầu Support đối chiếu |
| Đổi groupId tùy tiện sau khi đã phát hành | 1.2.0 từ com.acme.libs sang io.acme.libs | Tọa độ mới là dependency khác với consumer | Lập kế hoạch migration, publish tọa độ mới và hướng dẫn consumer chuyển đổi |
| Đổi package chỉ để khớp groupId | Chuyển toàn bộ package từ io.acme sang com.acme | Tạo breaking change không cần thiết | Giữ package nếu API không cần đổi; groupId độc lập với package |

## 5. Cách chọn groupId đúng trước khi tạo project

Thực hiện theo thứ tự sau để tránh thiết kế GAV dựa trên một namespace mà publisher không kiểm soát.

### Bước 1 — Xác định publisher thực sự

Trả lời các câu hỏi:

- Artifact do cá nhân, công ty hay một tổ chức mã nguồn mở phát hành?
- Ai kiểm soát domain hoặc tài khoản code hosting?
- Ai chịu trách nhiệm duy trì namespace và cấp quyền cho publisher?
- Tài khoản Central Publisher Portal nào sẽ thực hiện upload?
- Namespace có cần chia thành namespace cha/con để tách quyền không?

Không dùng domain của khách hàng, nhà cung cấp, trường học hoặc employer nếu tổ chức phát hành không được phép kiểm soát namespace đó.

### Bước 2 — Chọn namespace dựa trên bằng chứng sở hữu

Ví dụ:

- Công ty sở hữu acme.io: cân nhắc io.acme.
- Dự án cá nhân dùng GitHub username myusername: cân nhắc io.github.myusername.
- Tổ chức sở hữu example.com: cân nhắc com.example.

Tên miền đảo ngược là quy ước đặt tên; bằng chứng sở hữu và trạng thái Verified trong Portal mới là cơ sở quyền publish.

### Bước 3 — Kiểm tra quyền namespace trong Portal

Trong Central Publisher Portal:

1. Mở **View Namespaces**.
2. Kiểm tra namespace mong muốn có trong danh sách không.
3. Xác nhận trạng thái là **Verified**.
4. Kiểm tra tài khoản hiện tại có quyền publisher trên namespace.
5. Nếu thuộc organization, xác nhận user là thành viên đúng organization và được cấp quyền.
6. Nếu namespace có quan hệ cha/con, xác nhận groupId nằm trong nhánh được cấp.

Nếu namespace chưa Verified, hoàn tất DNS TXT hoặc code-host verification trước khi release. Nếu namespace đã Verified nhưng tài khoản không có quyền, xử lý membership/permission thay vì sửa POM.

### Bước 4 — Chọn groupId cho sản phẩm và artifactId cho component

Một tổ chức có thể chọn groupId theo sản phẩm hoặc miền chức năng:

~~~text
io.acme.platform
io.acme.platform.security
io.acme.platform.observability
~~~

ArtifactId xác định từng component:

~~~text
io.acme.platform:core
io.acme.platform:security-client
io.acme.platform:metrics-exporter
~~~

Cách nhóm này giúp consumer hiểu các artifact liên quan thuộc cùng một hệ sinh thái. Đừng đưa tên class hoặc toàn bộ package path vào artifactId nếu nó không giúp nhận diện component.

### Bước 5 — Kiểm tra GAV cuối cùng

Ví dụ POM:

~~~xml
<groupId>io.acme.platform</groupId>
<artifactId>security-client</artifactId>
<version>2.4.0</version>
~~~

Trước khi publish, xác nhận:

- groupId thuộc namespace đã Verified.
- User/organization có quyền publish trên namespace.
- artifactId mô tả đúng component và không trùng component khác trong cùng groupId.
- version là release version dự kiến.
- Tất cả module trong cùng release dùng GAV nhất quán.

## 6. Kiểm tra groupId và package Java trong cùng project

Một project có thể giữ package Java ổn định qua nhiều phiên bản dù groupId được thiết kế lại, hoặc có thể dùng nhiều package trong một artifact. Ví dụ:

POM:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>text-normalizer</artifactId>
<version>1.0.0</version>
~~~

Source:

~~~java
package io.acme.text;

public final class Normalizer {
    public String normalize(String input) {
        return input.trim();
    }
}
~~~

Một artifact khác trong cùng nhóm có thể chứa nhiều package:

~~~text
io/acme/text/Normalizer.class
io/acme/text/unicode/UnicodeRules.class
io/acme/text/internal/Cache.class
~~~

Không cần tạo groupId riêng cho mỗi package. groupId và artifactId phân chia component phát hành; package phân chia class và API bên trong component.

### 6.1. Khi nào nên để groupId và package gần nhau?

Có thể dùng cùng một reverse-domain base khi:

- Tổ chức muốn thống nhất nhận diện sản phẩm.
- Package public được thiết kế mới và chưa có cam kết tương thích.
- Không có lý do kỹ thuật hoặc lịch sử yêu cầu giữ package khác.

Ví dụ:

~~~text
groupId:      com.acme.platform
Java package: com.acme.platform.text
~~~

Đây là convention dễ hiểu, nhưng không làm cho package trở thành một điều kiện namespace verification.

### 6.2. Khi nào không nên đổi package?

Không đổi package chỉ để làm nó giống groupId nếu:

- Thư viện đã phát hành và consumer đang import package cũ.
- API tương thích ngược là yêu cầu của sản phẩm.
- Package phản ánh tên dự án hoặc tiêu chuẩn độc lập với tổ chức phát hành.
- Một artifact gom class từ nhiều package hoặc dự án nguồn.

Đổi package có thể làm consumer không compile được hoặc gây binary incompatibility. Đổi groupId cũng làm thay đổi tọa độ dependency. Hai quyết định có tác động khác nhau và cần được đánh giá riêng.

## 7. Ví dụ chẩn đoán các tình huống cụ thể

### Tình huống A — Package đúng nhưng groupId không có quyền

Source:

~~~java
package com.acme.billing;
~~~

POM:

~~~xml
<groupId>com.acme.billing</groupId>
<artifactId>invoice-client</artifactId>
<version>1.0.0</version>
~~~

Publisher chỉ có namespace io.acme.

**Chẩn đoán:** package Java không chứng minh quyền với namespace com.acme. POM đang dùng groupId ngoài phạm vi quyền đã cấp.

**Cách xử lý:** chọn groupId thuộc namespace io.acme, ví dụ io.acme.billing, nếu đó là namespace mà publisher được phép sử dụng. Giữ package com.acme.billing nếu không có lý do API để đổi.

### Tình huống B — groupId đúng nhưng package khác

POM:

~~~xml
<groupId>io.acme</groupId>
<artifactId>json-toolkit</artifactId>
<version>3.1.0</version>
~~~

Source:

~~~java
package org.example.json;
~~~

Publisher có namespace io.acme đã Verified.

**Chẩn đoán:** khác biệt groupId/package không tự tạo lỗi. Maven có thể publish tọa độ này nếu quyền namespace, POM và các điều kiện artifact khác đều hợp lệ.

**Cách xử lý:** giữ nguyên nếu đây là lựa chọn có chủ đích; ghi rõ convention trong tài liệu dự án để maintainer hiểu.

### Tình huống C — groupId con ngoài namespace được cấp

Publisher chỉ có namespace io.acme.platform.libs nhưng khai báo:

~~~xml
<groupId>io.acme.platform</groupId>
~~~

**Chẩn đoán:** quyền trên namespace con không cấp quyền ngược lên namespace cha.

**Cách xử lý:** dùng groupId bắt đầu bằng io.acme.platform.libs hoặc yêu cầu organization cấp quyền namespace rộng hơn theo mô hình quản trị phù hợp.

### Tình huống D — Namespace đã Verified nhưng account không publish được

POM dùng io.acme.libs và namespace hiển thị Verified, nhưng upload bị từ chối.

**Chẩn đoán:** cần kiểm tra account đang đăng nhập, organization membership và publisher permission. Verified chỉ chứng minh namespace đã qua bước xác minh; nó không có nghĩa mọi user đều có quyền upload.

**Cách xử lý:** xác nhận đúng Central account và yêu cầu owner/administrator cấp quyền phù hợp. Không sửa groupId hoặc package nếu tọa độ hiện tại đã đúng namespace.

### Tình huống E — Đổi package để né lỗi namespace

Source dùng org.company.product nhưng publisher không có namespace org.company. Nhóm đổi package thành com.acme.product nhưng vẫn để groupId org.company.product.

**Chẩn đoán:** package mới không thay đổi groupId. Lỗi quyền publish vẫn còn.

**Cách xử lý:** sửa groupId sang namespace publisher có quyền. Chỉ đổi package nếu có quyết định API độc lập và đánh giá tương thích.

## 8. Kiểm tra bằng POM và Maven

### 8.1. Xem tọa độ hiệu lực

Chạy:

~~~bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
~~~

Nếu groupId được kế thừa từ parent, kiểm tra cả POM parent và effective POM:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Không chỉ nhìn giá trị trong file POM con nếu nó không khai báo groupId trực tiếp.

### 8.2. Đối chiếu GAV với namespace

Tạo một bảng trước release:

| Trường | Giá trị | Nguồn xác nhận |
| --- | --- | --- |
| Namespace | io.acme | Central Publisher Portal |
| Namespace state | Verified | Trang Namespaces |
| Publisher account | release-bot hoặc user được cấp | Account/organization settings |
| groupId | io.acme.platform | POM/effective POM |
| artifactId | security-client | POM |
| version | 2.4.0 | Release manifest |
| Java package | org.acme.security | Source code/JAR |
| GAV | io.acme.platform:security-client:2.4.0 | Tọa độ phát hành |

Package Java được ghi lại để hiểu cấu trúc API; nó không phải nguồn chứng minh namespace.

### 8.3. Kiểm tra tọa độ trong archive và repository path

Với:

~~~text
io.acme.platform:security-client:2.4.0
~~~

Repository path sẽ dựa trên groupId:

~~~text
io/acme/platform/security-client/2.4.0/
~~~

Trong khi class path bên trong JAR dựa trên package Java. Hai cấu trúc có thể khác nhau mà không phải lỗi.

Nếu POM có groupId đúng nhưng archive hoặc tên file đặt sai GAV, đó là lỗi metadata/layout. Nếu GAV đúng cấu trúc nhưng groupId không thuộc namespace được cấp, đó là lỗi quyền publish.

## 9. Xử lý khi groupId đã phát hành bị chọn sai

Nếu artifact đã được phát hành với groupId không phù hợp, không thể coi việc sửa POM ở source repository là thay đổi tọa độ đã public. Consumer vẫn tham chiếu GAV cũ.

Trước khi đổi:

1. Xác định ai sở hữu namespace cũ và liệu publisher có thể xin quyền hợp lệ không.
2. Xác định consumer hiện tại đang dùng GAV nào.
3. Đánh giá liệu có cần publish tọa độ mới dưới namespace đúng không.
4. Lập kế hoạch chuyển đổi dependency, tài liệu, ví dụ và release notes.
5. Duy trì khả năng tải tọa độ cũ nếu publisher vẫn có quyền và chính sách dự án yêu cầu hỗ trợ.
6. Không thay bytes của một release version đã publish bằng cách upload lại cùng GAV/version.

Ví dụ migration:

~~~text
Tọa độ cũ:
org.example:slugify-core:1.2.0

Tọa độ mới:
io.acme:slugify-core:2.0.0
~~~

Đây là thay đổi tọa độ dependency. Consumer phải đổi groupId trong khai báo dependency; việc giữ nguyên package Java có thể giảm phạm vi thay đổi source, nhưng không loại bỏ yêu cầu đổi GAV.

Không dùng namespace của bên khác chỉ để tránh migration. Quyền publisher phải được xử lý chính thức.

## 10. Checklist tránh sai lầm groupId

### Quyền namespace

- [ ] Xác định domain hoặc code-host account mà publisher thực sự kiểm soát.
- [ ] Namespace được tạo và trạng thái là Verified.
- [ ] User/organization có publisher permission.
- [ ] groupId nằm trong namespace hoặc namespace con được cấp quyền.
- [ ] Không dùng groupId của tổ chức khác chỉ vì package/source có tên tương tự.

### Thiết kế tọa độ

- [ ] groupId được chọn theo reverse-domain convention phù hợp với quyền sở hữu.
- [ ] artifactId mô tả component.
- [ ] version đúng release.
- [ ] GAV nhất quán giữa parent, child, BOM và release manifest.
- [ ] Không nhầm groupId với package Java.
- [ ] Không đổi package chỉ để làm cho nó giống groupId.
- [ ] Đã đánh giá ảnh hưởng nếu thay đổi GAV của thư viện đã phát hành.

### Kiểm tra trước upload

- [ ] Effective POM cho thấy groupId thực tế.
- [ ] Parent POM không ghi đè groupId ngoài dự kiến.
- [ ] Mọi module publish dùng namespace được phép.
- [ ] Repository path khớp GAV.
- [ ] Namespace/permission được kiểm tra trước khi điều tra metadata deployment.

## 11. Bài tập thực hành

1. Một công ty sở hữu domain acme.io. Xác định namespace reverse-domain và ba groupId con phù hợp cho core, security và observability.
2. Source code có package org.acme.billing nhưng publisher chỉ có namespace io.acme. Chọn một groupId hợp lệ mà không bắt buộc đổi package.
3. Publisher có namespace com.example.libs nhưng khai báo groupId com.example. Giải thích vì sao đây là vấn đề quyền namespace.
4. Một thư viện có groupId io.acme.text nhưng package Java com.vendor.parser. Phân tích xem đây có phải lỗi Maven hay không.
5. Tạo bảng đối chiếu GAV, namespace, account và package cho một dự án đa module.
6. Đọc effective POM của một module kế thừa groupId từ parent; xác định tọa độ thực tế sẽ được publish.
7. Thiết kế namespace cha/con cho một tổ chức có hai nhóm publisher cần quyền khác nhau.
8. Viết runbook xử lý khi namespace Verified nhưng upload bị từ chối vì account không có quyền.
9. Lập kế hoạch migration từ groupId cũ sang namespace mới, bao gồm version mới và thay đổi dependency ở consumer.
10. Giải thích vì sao đổi package Java không sửa được lỗi groupId ngoài namespace.

## 12. Câu hỏi tự đánh giá

1. GAV gồm những thành phần nào và mỗi thành phần có vai trò gì?
2. groupId và namespace khác nhau như thế nào?
3. Vì sao groupId cần nằm trong namespace publisher được cấp quyền?
4. groupId có bắt buộc trùng với package Java không? Vì sao?
5. Khi nào nên để groupId và package Java gần nhau?
6. Một namespace cha và namespace con ảnh hưởng quyền publish ra sao?
7. Vì sao tên miền đảo ngược là convention tốt nhưng không tự cấp quyền publish?
8. Nếu package Java đúng nhưng groupId ngoài namespace, Central sẽ gặp vấn đề gì?
9. Nếu namespace Verified nhưng user không có quyền publisher, nên kiểm tra gì?
10. Vì sao thay groupId sau khi phát hành là thay đổi dependency coordinate?
11. Maven repository path khác class path trong JAR ở điểm nào?
12. Làm thế nào dùng effective POM để tìm groupId thực tế khi project kế thừa parent?

## Tài liệu tham khảo

- Sonatype — [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): vai trò namespace trong quyền publisher, prefix relationship và namespace families.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): reverse-domain namespace, DNS/code-host verification và groupId hyphen.
- Sonatype — [Why do I need to verify project ownership?](https://central.sonatype.org/faq/verify-ownership/): lý do xác minh quyền sở hữu namespace trước khi publish.
- Apache Maven — [Naming Conventions of Maven Coordinates](https://maven.apache.org/guides/mini/guide-naming-conventions.html): convention cho groupId, artifactId và version.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): Maven coordinates và quan hệ giữa groupId với package structure.
- Apache Maven — [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): GAV và effective POM.

