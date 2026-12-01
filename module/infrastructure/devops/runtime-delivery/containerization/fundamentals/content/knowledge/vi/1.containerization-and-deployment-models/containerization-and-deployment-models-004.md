# So sánh container, máy ảo và tiến trình chạy trực tiếp trên máy chủ

Trong chương **Nền tảng container hóa và lựa chọn mô hình triển khai**, bài học này giúp xác định nên chạy ứng dụng dưới dạng tiến trình trên máy chủ, đóng gói thành container hay triển khai trong máy ảo. Đây là quyết định nền tảng vì nó ảnh hưởng đến cách đóng gói phần mềm, mức độ cô lập, khả năng sử dụng tài nguyên, bảo mật và quy trình vận hành.

Phạm vi của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** là hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học sẽ thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Vì vậy, khi so sánh ba mô hình, cần xem xét cả cách ứng dụng được khởi chạy lẫn những gì được đóng gói và cô lập xung quanh nó.

## 1. Ba mô hình triển khai

### 1.1. Chạy tiến trình trực tiếp trên máy chủ

Ở mô hình này, ứng dụng được khởi chạy như một hoặc nhiều tiến trình thông thường trên hệ điều hành của máy chủ. Máy chủ cung cấp kernel, thư viện hệ thống, runtime và các dịch vụ mà ứng dụng cần. Ví dụ, một ứng dụng Java có thể được chạy bằng lệnh `java -jar app.jar` sau khi Java Runtime Environment và cấu hình cần thiết đã được cài đặt trên máy.

Tiến trình vẫn được hệ điều hành quản lý và có các ranh giới quyền hạn thông thường như user, group, quyền truy cập file và cơ chế quản lý tiến trình. Tuy nhiên, các tiến trình trên cùng máy chủ thường dùng chung môi trường hệ điều hành và có thể cùng nhìn thấy nhiều tài nguyên của máy chủ, tùy theo quyền được cấp.

Ưu điểm của cách chạy trực tiếp là đơn giản, ít lớp trung gian và có chi phí vận hành thấp khi số lượng ứng dụng ít. Nhược điểm là môi trường chạy phụ thuộc vào trạng thái máy chủ. Hai máy có thể khác phiên bản runtime, thư viện hoặc biến môi trường; nhiều ứng dụng cũng có thể yêu cầu các phiên bản dependency xung đột. Việc dựng lại chính xác môi trường ở máy khác vì thế khó hơn nếu không có quy trình cấu hình và quản lý máy chủ chặt chẽ.

### 1.2. Chạy ứng dụng trong máy ảo

Máy ảo (Virtual Machine, VM) mô phỏng một máy tính có phần cứng ảo. Hypervisor phân bổ CPU, bộ nhớ, thiết bị lưu trữ và thiết bị mạng cho từng VM. Bên trong VM có hệ điều hành khách (guest OS), kernel riêng và các ứng dụng chạy trên hệ điều hành đó.

Vì mỗi VM có hệ điều hành khách riêng, VM có thể chạy một hệ điều hành hoặc phiên bản kernel khác với máy chủ vật lý, miễn là hypervisor và phần cứng hỗ trợ. VM cũng tạo ra ranh giới cô lập ở cấp máy tính ảo. Đây là lựa chọn phù hợp khi cần môi trường hệ điều hành riêng, cần chạy phần mềm cũ phụ thuộc sâu vào OS, hoặc cần phân tách workload ở cấp hạ tầng.

Đổi lại, mỗi VM phải mang theo và vận hành một hệ điều hành khách. Điều đó tiêu thụ thêm bộ nhớ, dung lượng lưu trữ và CPU; quá trình khởi động cũng thường lâu hơn việc khởi chạy một container. Quản trị VM còn bao gồm cập nhật hệ điều hành, vá lỗi, cấu hình mạng và quản lý đĩa ảo.

### 1.3. Chạy ứng dụng trong container

Container đóng gói ứng dụng cùng những dependency cần thiết vào một image. Khi khởi chạy, container runtime tạo môi trường thực thi cho tiến trình trong container, cấu hình filesystem, mạng và các giới hạn tài nguyên. Trên Linux, cơ chế cô lập chủ yếu dựa vào namespaces và cgroups.

Điểm khác biệt cốt lõi so với VM là container thường **chia sẻ kernel của hệ điều hành máy chủ**. Image không mang theo một kernel khách đầy đủ. Container vì thế có thể khởi chạy nhanh và dùng tài nguyên hiệu quả hơn VM trong nhiều workload, đồng thời giúp môi trường ứng dụng nhất quán giữa máy phát triển, kiểm thử và triển khai nếu các điều kiện runtime tương thích.

Container không phải là một máy ảo thu nhỏ. Nó là một cách đóng gói và chạy tiến trình với filesystem, namespace và giới hạn tài nguyên được cấu hình. Mức cô lập của container phụ thuộc vào kernel, runtime, cấu hình quyền và nền tảng thực thi.

## 2. Cấu trúc của ba mô hình

Sơ đồ sau minh họa các lớp chính. Trong mô hình chạy trực tiếp, ứng dụng dùng môi trường của hệ điều hành máy chủ. Với container, nhiều môi trường ứng dụng được tạo trên cùng kernel máy chủ. Với VM, hypervisor cung cấp phần cứng ảo và mỗi máy ảo vận hành một hệ điều hành khách.

```mermaid
flowchart TB
    H[Phần cứng máy chủ]
    H --> HOST[Hệ điều hành máy chủ]
    HOST --> P1[Tiến trình ứng dụng trực tiếp]
    HOST --> CR[Container runtime]
    CR --> C1[Container A<br/>Ứng dụng và dependency]
    CR --> C2[Container B<br/>Ứng dụng và dependency]

    H --> HV[Hypervisor]
    HV --> VM1[Máy ảo A]
    HV --> VM2[Máy ảo B]
    VM1 --> G1[Guest OS và ứng dụng]
    VM2 --> G2[Guest OS và ứng dụng]
```

Trong sơ đồ, container runtime không tạo ra một kernel độc lập cho từng container. Nó phối hợp với kernel máy chủ để thiết lập các ranh giới và tài nguyên cần thiết. Ngược lại, mỗi VM có guest OS và kernel riêng. Cách bố trí thực tế có thể kết hợp các mô hình: một máy chủ vật lý chạy hypervisor, bên trong VM cài hệ điều hành máy chủ và chạy container runtime.

### 2.1. Image, layer và container

Image là mẫu filesystem bất biến dùng để tạo container. Image thường được cấu thành từ nhiều layer. Mỗi layer ghi nhận một phần thay đổi của filesystem, chẳng hạn hệ điều hành nền tối giản, runtime hoặc các file ứng dụng. Các layer có thể được dùng chung giữa nhiều image, giúp tiết kiệm dung lượng và tận dụng cache khi build.

Khi tạo container, runtime kết hợp các layer của image với một lớp ghi riêng cho container. Những thay đổi trong lớp ghi này thuộc về vòng đời của container; xóa container có thể làm mất các thay đổi đó. Dữ liệu cần tồn tại độc lập với vòng đời container nên được đặt trong volume hoặc hệ thống lưu trữ bên ngoài.

Image và container là hai khái niệm khác nhau:

- **Image** là mẫu đóng gói để phân phối và tạo môi trường chạy.
- **Container** là một instance đang hoặc đã được khởi chạy từ image, với cấu hình và trạng thái runtime riêng.
- **Container runtime** chịu trách nhiệm chuẩn bị môi trường và khởi chạy tiến trình container. Tùy nền tảng, các thành phần như Docker Engine, containerd và runc có thể tham gia ở những tầng khác nhau.

### 2.2. Namespaces và cgroups

Trên Linux, namespaces tạo ra các góc nhìn tài nguyên riêng cho tiến trình. Ví dụ:

| Namespace | Phạm vi được cô lập |
|---|---|
| PID | Cây tiến trình và định danh tiến trình nhìn thấy từ bên trong namespace |
| Network | Giao diện mạng, địa chỉ, bảng định tuyến và một số cấu hình mạng |
| Mount | Các điểm mount và góc nhìn filesystem |
| UTS | Tên host và domain name được nhìn thấy trong namespace |
| IPC | Một số cơ chế giao tiếp liên tiến trình |
| User | Ánh xạ user và group ID giữa namespace và hệ thống |

Namespaces giới hạn những gì tiến trình nhìn thấy; chúng không tự đặt hạn mức CPU hoặc bộ nhớ. cgroups (control groups) được dùng để theo dõi và giới hạn mức tiêu thụ tài nguyên của nhóm tiến trình. Tùy phiên bản kernel và cấu hình, cgroups có thể kiểm soát CPU, bộ nhớ, số tiến trình và I/O.

Hai cơ chế này giải quyết các vấn đề khác nhau và thường phối hợp với nhau: namespaces tạo ranh giới về góc nhìn, còn cgroups quản lý mức sử dụng tài nguyên. Chúng không thay thế toàn bộ các lớp bảo mật khác như quyền Linux, capabilities, seccomp hay các cơ chế kiểm soát truy cập của hệ điều hành.

## 3. So sánh trực tiếp

| Tiêu chí | Tiến trình trực tiếp trên máy chủ | Container | Máy ảo |
|---|---|---|---|
| Đơn vị triển khai | File ứng dụng, runtime và cấu hình trên máy chủ | Image và cấu hình khởi chạy container | VM image hoặc đĩa máy ảo cùng cấu hình VM |
| Kernel | Dùng kernel máy chủ | Thường dùng chung kernel máy chủ | Mỗi VM có kernel của guest OS |
| Môi trường phụ thuộc | Phụ thuộc nhiều vào trạng thái máy chủ | Dependency ứng dụng được đóng gói trong image; vẫn phụ thuộc kernel và runtime tương thích | Môi trường OS khách được quản lý riêng |
| Cô lập | Chủ yếu dựa vào cơ chế tiến trình và quyền của OS | Namespaces, cgroups và các cơ chế bảo mật của runtime/kernel | Hypervisor và ranh giới máy ảo |
| Khởi động | Thường nhanh khi runtime đã sẵn sàng | Thường nhanh vì không phải khởi động guest OS | Thường lâu hơn vì phải khởi động guest OS |
| Chi phí tài nguyên | Ít lớp trung gian, nhưng các ứng dụng có thể xung đột dependency | Thường có mật độ workload cao; vẫn có overhead và giới hạn tài nguyên | Thường cao hơn do mỗi VM vận hành một guest OS |
| Khả năng chạy OS khác kernel máy chủ | Không | Thông thường không; container cần kernel tương thích với nền tảng host | Có, trong giới hạn hypervisor hỗ trợ |
| Tính nhất quán môi trường | Cần quản lý cấu hình máy chủ cẩn thận | Cao hơn khi image, cấu hình và runtime được kiểm soát | Cao trong phạm vi một VM image và cấu hình được quản lý |
| Trường hợp phù hợp | Ứng dụng đơn giản, workload gắn với máy chủ đã quản lý tốt | Ứng dụng cần đóng gói, triển khai lặp lại và mở rộng linh hoạt | Workload cần OS riêng, kernel riêng hoặc ranh giới VM |

Không có mô hình nào tốt nhất trong mọi trường hợp. Container thường giảm chi phí đóng gói và khởi chạy so với VM, nhưng không có nghĩa container luôn nhẹ hơn mọi tiến trình trực tiếp hoặc luôn tạo ranh giới bảo mật tương đương VM. VM có overhead lớn hơn nhưng cung cấp môi trường kernel riêng. Chạy trực tiếp có ít lớp hạ tầng hơn nhưng yêu cầu kỷ luật cấu hình máy chủ.

## 4. Chọn mô hình theo yêu cầu

### Chọn tiến trình trực tiếp khi

- Ứng dụng nhỏ, số lượng ít và máy chủ được quản lý tập trung.
- Ứng dụng cần truy cập trực tiếp vào môi trường máy chủ hoặc phần cứng đặc thù.
- Nhóm vận hành đã có quy trình đáng tin cậy để cài runtime, quản lý dependency, cấu hình và rollback.
- Chi phí thiết lập container platform lớn hơn lợi ích mà workload hiện tại mang lại.

Khi chọn cách này, nên chuẩn hóa phiên bản runtime, quản lý cấu hình bằng công cụ tự động, chạy ứng dụng với user ít quyền và giám sát tiến trình. Nếu nhiều ứng dụng cùng máy chủ, cần kiểm soát xung đột cổng, thư viện, tài nguyên và quyền truy cập.

### Chọn container khi

- Cần đóng gói ứng dụng và dependency thành một đơn vị có thể build, lưu trữ, phân phối và chạy lặp lại.
- Muốn giảm khác biệt môi trường giữa máy phát triển, CI, kiểm thử và production.
- Ứng dụng gồm nhiều dịch vụ có vòng đời triển khai độc lập.
- Cần tận dụng mật độ triển khai cao và quy trình tự động hóa image.

Khi dùng container, cần quản lý tag và phiên bản image, giới hạn CPU/bộ nhớ, cấu hình network, lưu dữ liệu bền vững bên ngoài lớp ghi tạm, bảo vệ secret và áp dụng quyền tối thiểu. Image có thể chạy trên nhiều host tương thích, nhưng tính di động không tuyệt đối: kiến trúc CPU, kernel, runtime, driver và cấu hình nền tảng vẫn có thể tạo khác biệt.

### Chọn máy ảo khi

- Ứng dụng cần một hệ điều hành hoặc kernel riêng.
- Workload phụ thuộc vào cấu hình OS, driver hoặc phần mềm cũ khó đóng gói thành container.
- Cần phân tách môi trường ở cấp VM theo yêu cầu hạ tầng hoặc mô hình vận hành.
- Tổ chức đã có nền tảng ảo hóa và quy trình quản lý VM phù hợp.

VM vẫn cần được cập nhật, vá lỗi, giám sát và cấu hình bảo mật. Việc có guest OS riêng không tự động loại bỏ rủi ro từ cấu hình yếu, lỗ hổng hypervisor hoặc quyền truy cập sai.

### Kết hợp VM và container

Hai mô hình thường được sử dụng cùng nhau. Ví dụ, mỗi nhóm workload có thể chạy trong một VM riêng; bên trong VM, container runtime chạy các container của ứng dụng. VM tạo ranh giới ở cấp máy ảo, còn container giúp đóng gói và quản lý từng dịch vụ. Cách kết hợp này hữu ích khi hạ tầng cần ranh giới VM nhưng nhóm phát triển vẫn muốn quy trình build và triển khai dựa trên image.

## 5. Ví dụ: triển khai cùng một ứng dụng API

Giả sử nhóm phát triển có một ứng dụng API Java được đóng gói thành `app.jar`, lắng nghe trên cổng `8080`. Có thể triển khai ứng dụng đó theo cả ba mô hình.

### 5.1. Chạy trực tiếp trên máy chủ

Quản trị viên cài Java runtime phù hợp, đưa `app.jar` lên máy chủ, cấp cấu hình và khởi chạy:

```bash
java -jar app.jar --server.port=8080
```

Máy chủ cần có đúng phiên bản Java và các cấu hình phụ thuộc. Khi triển khai sang máy khác, nhóm phải lặp lại các bước cài đặt và bảo đảm môi trường tương thích. Trong production, lệnh chạy thường được quản lý bởi service manager, chẳng hạn systemd, để tự khởi động lại và quản lý log.

### 5.2. Đóng gói và chạy bằng container

Một Dockerfile tối giản có thể mô tả runtime và file ứng dụng:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/app.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Build image và khởi chạy container:

```bash
docker build -t sample-api:1.0 .
docker run --rm --name sample-api \
  -p 8080:8080 \
  --memory=512m --cpus=1 \
  sample-api:1.0
```

Image chứa Java runtime và file JAR nên host không cần cài Java riêng cho ứng dụng này; host vẫn cần một nền tảng container tương thích. Tùy môi trường, các tùy chọn giới hạn tài nguyên được thực thi thông qua cơ chế quản lý tài nguyên của host. Cổng `8080` trong container được ánh xạ ra cổng `8080` của host.

Ví dụ này chỉ minh họa cách đóng gói và khởi chạy. Khi triển khai thực tế, cần chọn image nền phù hợp, cố định phiên bản hoặc digest, kiểm tra lỗ hổng, dùng user không đặc quyền, truyền cấu hình và secret từ hệ thống bên ngoài, đồng thời lưu dữ liệu bền vững trong volume hoặc dịch vụ lưu trữ riêng. Không nên đưa mật khẩu hay token vào Dockerfile hoặc image layer.

### 5.3. Triển khai trong máy ảo

Nhóm tạo một VM, cấp CPU, bộ nhớ và đĩa, cài guest OS cùng Java runtime, sau đó đưa `app.jar` vào VM và khởi chạy ứng dụng. Quy trình triển khai có thể gần giống cách chạy trực tiếp, nhưng môi trường OS nằm trong VM và được quản lý như một máy riêng.

VM có thể được tạo từ một template chuẩn để giảm khác biệt giữa các môi trường. Tuy vậy, mỗi VM vẫn cần cập nhật guest OS, quản lý tài khoản, firewall, dung lượng đĩa và giám sát. Nếu nhóm cài container runtime bên trong VM, ứng dụng có thể chạy trong container mà vẫn được đặt trong ranh giới của VM.

## 6. Tác động đến vận hành

### Mạng

Với tiến trình trực tiếp, ứng dụng thường dùng network stack của host và bind vào địa chỉ/cổng mà hệ điều hành cho phép. Với container, runtime có thể tạo network namespace, giao diện mạng ảo và quy tắc ánh xạ cổng; các container có thể giao tiếp qua network được cấu hình. Với VM, mỗi guest OS có cấu hình card mạng ảo, địa chỉ IP, route và firewall riêng.

Khi thiết kế mạng, cần xác định rõ dịch vụ nào được phép truy cập, cổng nào được công bố ra ngoài và cách phân giải tên dịch vụ. Không nên mặc định rằng một tiến trình trong container chỉ vì được cô lập thì sẽ tự động không thể truy cập mạng ngoài hoặc các dịch vụ nội bộ.

### Lưu trữ và dữ liệu

Tiến trình trực tiếp thường ghi vào filesystem của host. VM có filesystem trên đĩa ảo hoặc thiết bị lưu trữ được gắn vào guest OS. Container có lớp ghi gắn với vòng đời container; vì vậy dữ liệu quan trọng cần được đặt trong volume, bind mount có kiểm soát hoặc dịch vụ lưu trữ bên ngoài. Image nên được xem là artifact bất biến, còn dữ liệu ứng dụng cần có chiến lược backup, phục hồi và quản lý vòng đời riêng.

### Tài nguyên và khả năng mở rộng

Ở cả ba mô hình, CPU, bộ nhớ, I/O và dung lượng đĩa đều là tài nguyên hữu hạn. Chạy trực tiếp cần theo dõi từng tiến trình và cấu hình giới hạn ở cấp OS hoặc service manager. Container thường dùng cgroups để đặt giới hạn và theo dõi nhóm tiến trình. VM được cấp tài nguyên ảo qua hypervisor; bên trong VM, guest OS tiếp tục phân phối tài nguyên cho ứng dụng.

Giới hạn tài nguyên giúp ngăn một workload chiếm toàn bộ máy, nhưng đặt giới hạn quá thấp có thể gây throttling, lỗi thiếu bộ nhớ hoặc giảm thông lượng. Cần đo tải thực tế, đặt giới hạn phù hợp và giám sát cả host lẫn workload.

### Bảo mật

Mỗi mô hình có bề mặt tấn công và trách nhiệm bảo mật riêng. Với tiến trình trực tiếp, cần hạn chế quyền user, bảo vệ file cấu hình và cập nhật host. Với container, cần kiểm soát nguồn image, quét lỗ hổng, chạy non-root, giảm Linux capabilities, giới hạn syscall khi phù hợp, đặt filesystem read-only nếu ứng dụng cho phép và tránh mount socket hoặc thư mục nhạy cảm của host một cách tùy tiện. Với VM, cần vá guest OS, kiểm soát quyền quản trị hypervisor, bảo vệ image/template và phân đoạn mạng.

Container chia sẻ kernel host nên lỗ hổng kernel có thể ảnh hưởng đến nhiều container trên cùng host. VM tạo ranh giới kernel riêng nhưng vẫn phụ thuộc vào hypervisor và cấu hình hạ tầng. Vì thế, mức cô lập cần được đánh giá theo mô hình đe dọa, yêu cầu tuân thủ và cấu hình thực tế, thay vì chỉ dựa vào tên công nghệ.

### Vòng đời triển khai

Với tiến trình trực tiếp, vòng đời thường gồm cài đặt runtime, đưa artifact lên máy chủ, cấu hình service, khởi động, giám sát và rollback. Với VM, vòng đời còn bao gồm tạo/cập nhật template, cấp phát VM, quản lý guest OS và đĩa. Với container, vòng đời tập trung vào build image, gắn tag, lưu image trong registry, triển khai container, theo dõi health và thay thế instance khi phát hành phiên bản mới.

Trong cả ba mô hình, cần có quy trình phát hành có thể lặp lại, quản lý cấu hình tách khỏi artifact, theo dõi log/metric/trace, kiểm tra sức khỏe ứng dụng và chuẩn bị phương án rollback. Container giúp chuẩn hóa artifact nhưng không tự giải quyết việc điều phối nhiều instance, quản lý secret, backup dữ liệu hoặc giám sát production.

## 7. Những nhầm lẫn thường gặp

1. **“Container là VM nhỏ.”** Container thường chia sẻ kernel host và cô lập tiến trình bằng các cơ chế của hệ điều hành; VM có guest OS và kernel riêng.
2. **“Có image là ứng dụng đang chạy.”** Image là mẫu bất biến; container là instance được tạo và khởi chạy từ image.
3. **“Container luôn an toàn hơn chạy trực tiếp.”** Mức bảo mật phụ thuộc vào quyền, cấu hình runtime, kernel, image và cách cấp tài nguyên.
4. **“Container luôn chạy được ở mọi máy.”** Image cần tương thích với kiến trúc, kernel, runtime và nền tảng của nơi triển khai.
5. **“Xóa container không ảnh hưởng dữ liệu.”** Dữ liệu nằm trong lớp ghi của container có thể mất khi container bị xóa; dữ liệu cần giữ phải được lưu ở nơi có vòng đời độc lập.
6. **“Dùng VM thì không cần quản lý OS.”** Guest OS vẫn cần vá lỗi, cập nhật, quản lý tài khoản, mạng và dung lượng.

## 8. Quy trình ra quyết định

Trước khi chọn mô hình, hãy trả lời lần lượt các câu hỏi sau:

1. Ứng dụng có cần kernel hoặc hệ điều hành riêng không? Nếu có, VM thường là lựa chọn phù hợp hơn.
2. Có cần đóng gói runtime và dependency để triển khai nhất quán qua nhiều môi trường không? Nếu có, container thường mang lại lợi ích rõ rệt.
3. Workload có đơn giản, ít phụ thuộc và được quản lý tốt trên một máy chủ không? Chạy trực tiếp có thể đáp ứng đủ.
4. Yêu cầu cô lập và mô hình đe dọa là gì? Xác định ranh giới cần thiết ở cấp tiến trình, container hay VM.
5. Đội ngũ có thể vận hành mô hình đã chọn không? Tính cả registry, network, storage, giám sát, cập nhật, backup và xử lý sự cố.

Một lựa chọn tốt là lựa chọn đáp ứng yêu cầu kỹ thuật và vận hành với chi phí tổng thể phù hợp. Có thể bắt đầu bằng một mô hình đơn giản, đo lường kết quả rồi mở rộng khi nhu cầu về tính nhất quán, mật độ triển khai, cô lập hoặc tự động hóa tăng lên.

## 9. Kết luận

Tiến trình chạy trực tiếp tận dụng môi trường của máy chủ và có ít lớp trung gian. Container đóng gói ứng dụng cùng dependency thành image, sau đó dùng runtime, namespaces và cgroups để tạo môi trường chạy được cô lập và quản lý tài nguyên trên kernel host. Máy ảo cung cấp phần cứng ảo và guest OS với kernel riêng, đổi lại cần thêm tài nguyên và công sức vận hành hệ điều hành.

Hiểu rõ sự khác nhau giữa ba mô hình là cơ sở để thiết kế cách build, phân phối và chạy ứng dụng; cấu hình mạng và lưu trữ; đặt giới hạn tài nguyên; xây dựng lớp bảo mật; và quản lý vòng đời triển khai phù hợp với workload.
