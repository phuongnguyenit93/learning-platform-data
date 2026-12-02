# Triển khai bằng container và sự khác biệt với máy ảo

Khi triển khai ứng dụng, đội vận hành cần chọn cách đóng gói và cung cấp môi trường thực thi cho ứng dụng. Hai mô hình phổ biến là máy ảo (virtual machine, VM) và container. Cả hai đều giúp ứng dụng chạy trong một môi trường được kiểm soát, nhưng chúng tạo ranh giới cô lập ở những lớp khác nhau, có cách sử dụng tài nguyên và quy trình vận hành khác nhau.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, việc hiểu hai mô hình này giúp lựa chọn nền tảng phù hợp cho artifact, cấu hình, môi trường đích, rollout và khôi phục. Container thường phù hợp khi cần đóng gói ứng dụng cùng các phụ thuộc ở mức hệ điều hành và triển khai nhất quán trên nhiều môi trường. VM cung cấp một hệ điều hành khách riêng, hữu ích khi cần ranh giới hệ điều hành rõ ràng, chạy nhiều loại workload hoặc kiểm soát môi trường hệ thống sâu hơn. Nhiều hệ thống thực tế kết hợp cả hai: container chạy bên trong các VM do nền tảng hạ tầng quản lý.

## 1. Máy ảo là gì?

Máy ảo là một máy tính được mô phỏng bằng phần mềm. Một lớp ảo hóa gọi là **hypervisor** phân chia tài nguyên của máy vật lý như CPU, bộ nhớ, thiết bị lưu trữ và mạng để cung cấp cho một hoặc nhiều VM. Mỗi VM có phần cứng ảo và thường chạy một hệ điều hành khách (guest operating system) riêng.

Một VM thường bao gồm:

- CPU, bộ nhớ, bộ điều khiển lưu trữ và card mạng ảo do hypervisor cung cấp.
- Một hệ điều hành khách với kernel, dịch vụ hệ thống, thư viện và công cụ quản trị riêng.
- Ứng dụng cùng các thư viện và cấu hình cần thiết để hoạt động.
- Đĩa ảo và các thiết lập mạng, danh tính, quyền truy cập do nền tảng hạ tầng quản lý.

Khi ứng dụng chạy trong VM, tiến trình của ứng dụng sử dụng kernel của hệ điều hành khách. Kernel đó tương tác với phần cứng ảo thông qua hypervisor. Vì mỗi VM có hệ điều hành khách riêng, việc khởi động VM thường tốn nhiều thời gian và tài nguyên hơn so với khởi động một container.

VM có thể được tạo từ image mẫu (machine image) đã cài hệ điều hành, bản vá và phần mềm nền. Image giúp chuẩn hóa việc tạo máy, nhưng vẫn cần quản lý vòng đời của hệ điều hành: cập nhật bảo mật, cấu hình, tài khoản, agent giám sát và dung lượng đĩa.

## 2. Container là gì?

Container là một môi trường thực thi được cô lập ở cấp hệ điều hành. Container đóng gói ứng dụng cùng các thư viện, runtime và tệp cần thiết để chạy. Trên Linux, các container thông thường chia sẻ kernel của hệ điều hành máy chủ (host kernel), trong khi mỗi container có không gian tiến trình, mạng, mount và các giới hạn tài nguyên riêng.

Container không phải là một máy tính đầy đủ có kernel riêng. Nó là một nhóm tiến trình chạy trên kernel của host, được runtime và các cơ chế của hệ điều hành cô lập. Trên nền tảng khác Linux, cách triển khai có thể khác: ví dụ Docker Desktop trên Windows hoặc macOS thường sử dụng một môi trường Linux ảo hóa ở phía dưới để chạy Linux container.

Một container image thường chứa:

- Hệ thống tệp gốc với các thư viện và công cụ mà ứng dụng cần.
- Mã ứng dụng hoặc artifact đã biên dịch.
- Runtime và các phụ thuộc ở mức người dùng.
- Metadata như lệnh khởi động mặc định, thư mục làm việc, cổng được khai báo và user chạy tiến trình.

Khi khởi chạy image, container runtime tạo một container với cấu hình cụ thể. Các thay đổi trong lớp ghi của container thường có vòng đời gắn với container đó. Dữ liệu cần tồn tại qua lần thay thế container nên được lưu ở volume hoặc hệ thống lưu trữ bên ngoài, không nên phụ thuộc vào lớp ghi tạm.

Các thành phần thường gặp trong hệ sinh thái container:

- **Container image:** gói bất biến dùng làm đầu vào để tạo container.
- **Image registry:** nơi lưu trữ và phân phối image, có thể là registry công khai hoặc riêng tư.
- **Container runtime:** thành phần tải image, tạo và quản lý vòng đời container.
- **Orchestrator:** hệ thống điều phối nhiều container trên nhiều máy, quản lý lịch chạy, trạng thái mong muốn, mạng, mở rộng và thay thế instance.

Ví dụ, Docker Engine là một nền tảng phổ biến để xây dựng và chạy container. Kubernetes là một hệ thống điều phối workload container. Đây là các thành phần ở những lớp chức năng khác nhau: Kubernetes thường yêu cầu một container runtime tương thích ở mỗi node để thực thi container.

## 3. So sánh container và máy ảo

Điểm khác biệt cốt lõi nằm ở ranh giới cô lập. VM ảo hóa phần cứng và thường có kernel riêng; container cô lập tiến trình ở cấp hệ điều hành và chia sẻ kernel của host.

| Tiêu chí | Máy ảo (VM) | Container |
| --- | --- | --- |
| Lớp ảo hóa/cô lập | Ảo hóa phần cứng qua hypervisor | Cô lập ở cấp hệ điều hành bằng namespace, cgroup và cơ chế liên quan |
| Kernel | Mỗi VM thường có kernel hệ điều hành khách riêng | Các container thông thường trên cùng host chia sẻ kernel host |
| Thành phần đóng gói | Máy ảo, hệ điều hành khách, ứng dụng và phụ thuộc | Image gồm hệ thống tệp người dùng, ứng dụng và phụ thuộc; dùng kernel host khi chạy |
| Thời gian khởi động | Thường lâu hơn vì phải khởi động hệ điều hành khách | Thường nhanh hơn vì khởi chạy tiến trình trong môi trường đã có kernel |
| Mức tiêu thụ tài nguyên | Có chi phí cho hệ điều hành khách và dịch vụ hệ thống của từng VM | Thường nhẹ hơn khi nhiều workload chia sẻ kernel và lớp hệ điều hành |
| Mật độ workload | Thường thấp hơn nếu mỗi VM cần một hệ điều hành đầy đủ | Thường có thể chạy nhiều container hơn trên cùng tài nguyên |
| Tính di động | Di chuyển được giữa hạ tầng tương thích, nhưng image và cấu hình VM có thể phụ thuộc hypervisor | Image có thể chạy trên nhiều host tương thích với kiến trúc CPU, kernel và runtime yêu cầu |
| Hệ điều hành | Có thể chạy các hệ điều hành khách khác nhau nếu hypervisor hỗ trợ | Container phụ thuộc vào loại kernel mà image và runtime cần |
| Cô lập | Có ranh giới VM ở lớp hypervisor; mức cô lập còn phụ thuộc cấu hình và nền tảng | Chia sẻ kernel nên ranh giới bảo mật khác VM; cần cấu hình runtime và host chặt chẽ |
| Quản trị | Phải vá và vận hành hệ điều hành khách cùng ứng dụng | Phải quản lý host, runtime, image, cấu hình container và lớp điều phối |
| Trạng thái | Có thể quản lý đĩa ảo và trạng thái VM theo cách của nền tảng | Container thường được thay thế; dữ liệu bền vững cần volume hoặc dịch vụ lưu trữ ngoài |

Không có mô hình nào luôn tốt hơn. Container thường cải thiện tốc độ đóng gói, triển khai và mật độ workload. VM thường cung cấp môi trường hệ điều hành độc lập hơn và phù hợp với các yêu cầu hệ thống hoặc tương thích đặc thù. Việc lựa chọn phải dựa trên yêu cầu ứng dụng, mô hình đe dọa, chi phí vận hành và năng lực của đội ngũ.

## 4. Container hoạt động như thế nào?

Trên Linux, container dựa vào các cơ chế của kernel để tạo ranh giới giữa các nhóm tiến trình.

### Namespace: tách góc nhìn của tiến trình

Namespace giới hạn những tài nguyên hoặc đối tượng hệ thống mà một nhóm tiến trình có thể nhìn thấy. Các loại namespace thường gặp gồm:

- **PID namespace:** tạo không gian định danh tiến trình riêng. Tiến trình bên trong container có thể thấy PID riêng, khác với PID mà host quan sát.
- **Network namespace:** cung cấp giao diện mạng, địa chỉ, bảng định tuyến và cấu hình mạng riêng.
- **Mount namespace:** tạo góc nhìn riêng về cây mount và hệ thống tệp.
- **UTS namespace:** cho phép có hostname riêng.
- **IPC namespace:** cô lập một số cơ chế giao tiếp liên tiến trình.
- **User namespace:** ánh xạ user và group giữa không gian bên trong container và host, hỗ trợ chạy tiến trình với quyền giới hạn trên host.

Namespace giúp tách góc nhìn, nhưng bản thân nó không đặt giới hạn mức tiêu thụ CPU hoặc bộ nhớ. Một tiến trình vẫn có thể tiêu thụ quá nhiều tài nguyên nếu không có cơ chế giới hạn phù hợp.

### Cgroup: theo dõi và giới hạn tài nguyên

Control groups (cgroup) cho phép kernel tổ chức tiến trình thành nhóm và theo dõi hoặc giới hạn mức sử dụng tài nguyên. Tùy phiên bản và cấu hình, cgroup có thể quản lý CPU, bộ nhớ, số tiến trình, I/O và các tài nguyên khác.

Ví dụ, nếu một container bị giới hạn bộ nhớ, kernel có thể ngăn nhóm tiến trình đó vượt ngưỡng được cấu hình. Khi ứng dụng sử dụng quá nhiều bộ nhớ, tiến trình có thể bị kết thúc do cơ chế OOM (out of memory). Điều này giúp giới hạn ảnh hưởng đến host và workload khác, nhưng không thay thế việc thiết kế ứng dụng để xử lý thiếu bộ nhớ.

### Filesystem layers: tái sử dụng các lớp image

Image container thường được tạo từ nhiều lớp hệ thống tệp. Các lớp dùng chung có thể được lưu một lần trên host và tái sử dụng cho nhiều image hoặc container. Khi container chạy, runtime thường bổ sung một lớp ghi riêng cho container đó.

Mô hình lớp giúp giảm lượng dữ liệu cần tải và lưu trữ, đồng thời hỗ trợ xây dựng image theo từng bước. Tuy nhiên, image nhiều lớp hoặc chứa nhiều công cụ không cần thiết có thể làm tăng kích thước, thời gian tải và bề mặt tấn công. Image nên chỉ chứa những gì ứng dụng cần khi chạy.

### Runtime và vòng đời container

Container runtime nhận image, cấu hình và yêu cầu tạo container, sau đó chuẩn bị hệ thống tệp, namespace, cgroup, mạng và tiến trình khởi động. Runtime theo dõi trạng thái của container và hỗ trợ dừng, xóa hoặc thu thập thông tin vận hành.

Ở môi trường điều phối, orchestrator mô tả trạng thái mong muốn, ví dụ số bản sao ứng dụng cần chạy. Bộ điều khiển liên tục so sánh trạng thái thực tế với trạng thái mong muốn và tạo, thay thế hoặc loại bỏ container để đưa hệ thống về trạng thái đã khai báo.

## 5. Quy trình triển khai ứng dụng bằng container

Một quy trình container thường đi qua các bước sau:

1. **Chuẩn bị ứng dụng:** xác định lệnh khởi động, cổng, biến cấu hình, secret, phụ thuộc và dữ liệu cần lưu bền vững.
2. **Xây dựng image:** tạo image từ mã nguồn hoặc artifact đã biên dịch, khai báo runtime và các tệp cần thiết.
3. **Kiểm tra image:** chạy kiểm thử, quét lỗ hổng, kiểm tra giấy phép phụ thuộc và xác minh image khởi động đúng.
4. **Định danh image:** gắn tag phục vụ con người và lưu digest để xác định chính xác nội dung bất biến.
5. **Đẩy image lên registry:** lưu image tại registry mà môi trường đích có quyền truy cập.
6. **Khai báo cấu hình triển khai:** chỉ định image, tài nguyên, biến môi trường, secret, volume, mạng, probe và số bản sao.
7. **Phát hành đến môi trường đích:** runtime hoặc orchestrator tải image và tạo container theo cấu hình.
8. **Kiểm tra sau phát hành:** xác minh trạng thái container, readiness, log, metric, kết nối phụ thuộc và luồng nghiệp vụ.

Sơ đồ sau minh họa luồng từ mã nguồn đến workload đang chạy:

~~~mermaid
flowchart LR
    A["Mã nguồn và phụ thuộc"] --> B["Build image"]
    B --> C["Kiểm thử và quét"]
    C --> D["Gắn tag và digest"]
    D --> E["Image registry"]
    E --> F["Khai báo cấu hình triển khai"]
    F --> G["Runtime / Orchestrator"]
    G --> H["Container chạy"]
    H --> I["Health check và xác minh nghiệp vụ"]
    I --> J["Theo dõi sau phát hành"]
~~~

Một ưu điểm quan trọng là cùng một image có thể được đưa qua nhiều môi trường. Ví dụ, image được xây dựng và kiểm thử ở môi trường tích hợp có thể được triển khai tiếp ở staging rồi production. Mỗi môi trường cung cấp cấu hình, secret, quyền và tài nguyên riêng. Cách làm này giảm rủi ro do vô tình build các gói khác nhau cho từng môi trường.

## 6. Ví dụ đóng gói một ứng dụng thành container

Giả sử có một dịch vụ HTTP nhỏ được xây dựng bằng Node.js. Một Dockerfile tối giản có thể như sau:

~~~dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
ENV NODE_ENV=production
USER node
EXPOSE 3000
CMD ["node", "server.js"]
~~~

Các chỉ thị chính:

- **FROM** chọn image nền có runtime Node.js.
- **WORKDIR** đặt thư mục làm việc.
- **COPY** đưa manifest phụ thuộc và mã ứng dụng vào image.
- **RUN** cài phụ thuộc trong quá trình build.
- **ENV** khai báo giá trị môi trường mặc định không nhạy cảm.
- **USER** chạy tiến trình bằng user không phải root trong container.
- **EXPOSE** mô tả cổng ứng dụng dự kiến lắng nghe; nó không tự công khai cổng ra bên ngoài host.
- **CMD** xác định lệnh mặc định khi container khởi động.

Sau khi kiểm tra Dockerfile và mã ứng dụng, đội phát triển có thể build và chạy thử image:

~~~bash
docker build -t orders-api:1.4.0 .
docker run --rm -p 3000:3000 orders-api:1.4.0
~~~

Lệnh build tạo image cục bộ. Lệnh run tạo container từ image và ánh xạ cổng 3000 của host đến cổng 3000 trong container. Đây là ví dụ cho môi trường thử nghiệm; khi triển khai production cần bổ sung quy trình định danh image, quản lý secret, giới hạn tài nguyên, kiểm tra sức khỏe, log, mạng và lưu trữ bền vững.

Một số thực hành quan trọng khi xây dựng image:

- Dùng image nền có nguồn gốc rõ ràng, phiên bản được kiểm soát và có lịch cập nhật bảo mật.
- Ưu tiên build tái lập được; khóa phiên bản phụ thuộc và giữ lại thông tin về commit, quy trình build và digest của image.
- Dùng multi-stage build khi cần biên dịch ứng dụng, để compiler và công cụ build không phải nằm trong image chạy cuối cùng.
- Không đưa mật khẩu, token hoặc private key vào Dockerfile, build argument có thể bị lưu lại, image layer hay mã nguồn.
- Dùng file ignore để tránh đưa thư mục build, cache, tệp bí mật và dữ liệu cục bộ vào build context.
- Chạy ứng dụng bằng user ít quyền nhất có thể; chỉ cấp capability hoặc quyền đặc biệt khi có lý do cụ thể.
- Quét image và thư viện phụ thuộc, sau đó cập nhật và build lại khi có bản vá phù hợp.

## 7. Cấu hình, secret và dữ liệu bền vững

Container image nên chứa phần mềm cần chạy, còn cấu hình theo môi trường nên được cung cấp khi triển khai. Ví dụ, cùng image của dịch vụ đặt hàng có thể kết nối đến database staging hoặc production tùy cấu hình của môi trường đích.

Phân biệt ba loại thông tin:

- **Cấu hình thông thường:** địa chỉ dịch vụ, chế độ hoạt động, giới hạn timeout hoặc tên queue. Có thể cung cấp qua biến môi trường hoặc cấu hình gắn vào workload.
- **Secret:** mật khẩu, token, private key và thông tin xác thực. Cần dùng hệ thống quản lý secret, kiểm soát quyền đọc và có quy trình luân chuyển.
- **Dữ liệu bền vững:** dữ liệu nghiệp vụ hoặc tệp phải tồn tại qua lần thay thế container. Cần lưu ở volume, database, object storage hoặc dịch vụ lưu trữ phù hợp.

Không nên ghi dữ liệu quan trọng vào lớp ghi tạm của container. Khi orchestrator thay container bị lỗi bằng container mới, lớp ghi của container cũ có thể bị loại bỏ. Nếu ứng dụng cần lưu tệp cục bộ, phải xác định rõ volume gắn vào đâu, ai sở hữu dữ liệu, cách sao lưu, cách khôi phục và cách nhiều bản sao cùng truy cập.

Container stateless thường dễ thay thế và mở rộng hơn. Với workload stateful, cần quản lý danh tính ổn định, volume, thứ tự khởi động, sao lưu, phục hồi và nhất quán dữ liệu. Việc chạy workload stateful trong container là khả thi, nhưng không tự động làm cho lưu trữ trở nên bền vững.

## 8. Triển khai container trên máy ảo và máy vật lý

Container và VM không nhất thiết là hai lựa chọn loại trừ nhau. Một mô hình phổ biến là chạy nhiều VM trên hạ tầng vật lý, sau đó cài container runtime hoặc Kubernetes trên từng VM. VM đóng vai trò node, còn container là đơn vị triển khai ứng dụng.

~~~mermaid
flowchart TB
    P["Máy chủ vật lý"] --> HV["Hypervisor"]
    HV --> VM1["VM / Node 1"]
    HV --> VM2["VM / Node 2"]
    VM1 --> R1["Hệ điều hành + container runtime"]
    VM2 --> R2["Hệ điều hành + container runtime"]
    R1 --> C1["Container API"]
    R1 --> C2["Container Worker"]
    R2 --> C3["Container API"]
    R2 --> C4["Container Worker"]
~~~

Mô hình này mang lại nhiều lợi ích:

- VM tạo ranh giới quản trị và phân vùng hạ tầng giữa các nhóm workload hoặc tenant.
- Container giúp đóng gói ứng dụng nhất quán và tăng mật độ triển khai trong từng node.
- Nền tảng có thể thay node VM khi cần nâng cấp hệ điều hành, mở rộng năng lực hoặc phục hồi sau lỗi.
- Orchestrator điều phối container qua nhiều node và duy trì số bản sao theo trạng thái mong muốn.

Mô hình kết hợp cũng có chi phí: đội vận hành phải quản lý hypervisor hoặc dịch vụ VM, hệ điều hành của node, container runtime, orchestrator và ứng dụng. Cần xác định rõ lớp nào chịu trách nhiệm vá lỗi, giám sát, backup, cấp quyền và phản ứng khi có sự cố.

Container cũng có thể chạy trực tiếp trên máy vật lý. Cách này giảm một lớp ảo hóa và có thể phù hợp với hệ thống cần hiệu năng hoặc mật độ cao. Tuy nhiên, đội vận hành phải tự thiết kế phân vùng host, dự phòng, cách ly workload, bảo trì phần cứng và phục hồi node.

## 9. Bảo mật và giới hạn cô lập

Vì các container thông thường chia sẻ kernel host, lỗ hổng nghiêm trọng ở kernel hoặc cấu hình runtime có thể ảnh hưởng nhiều workload cùng chạy trên máy. Container isolation là một lớp bảo vệ quan trọng, nhưng không nên mặc định nó tương đương ranh giới của một VM độc lập.

Các biện pháp giảm rủi ro:

- Giữ kernel host, container runtime và orchestrator được cập nhật.
- Không chạy container với quyền privileged nếu workload không thực sự cần.
- Chạy bằng user không phải root; hạn chế Linux capabilities và quyền truy cập thiết bị.
- Bật các cơ chế kiểm soát truy cập như seccomp, AppArmor hoặc SELinux theo nền tảng hỗ trợ.
- Giới hạn CPU, bộ nhớ, số tiến trình và I/O để giảm nguy cơ một container làm ảnh hưởng host.
- Phân tách mạng, giới hạn luồng truy cập giữa workload và không công khai cổng quản trị.
- Quản lý secret bên ngoài image; cấp quyền tối thiểu và luân chuyển credential.
- Chỉ cho phép image từ registry và quy trình build đáng tin cậy; xác minh chữ ký hoặc provenance khi hệ thống hỗ trợ.
- Theo dõi hành vi bất thường, sự kiện runtime, log bảo mật và việc truy cập tài nguyên nhạy cảm.

Với workload có mức độ tin cậy khác nhau hoặc yêu cầu cách ly mạnh, có thể dùng VM riêng, sandbox runtime hoặc mô hình microVM tùy nền tảng. Quyết định cần dựa trên mô hình đe dọa, yêu cầu tuân thủ và chi phí vận hành, thay vì chỉ dựa trên mật độ container.

## 10. Chọn container hay VM?

Nên chọn mô hình dựa trên đặc tính workload và năng lực vận hành:

| Nhu cầu | Hướng lựa chọn thường phù hợp | Lý do và điểm cần xem xét |
| --- | --- | --- |
| Nhiều dịch vụ ứng dụng cần build và phát hành thường xuyên | Container | Image chuẩn hóa, dễ tự động hóa, hỗ trợ rollout và thay thế instance |
| Ứng dụng stateless cần mở rộng ngang | Container | Có thể tăng số bản sao nhanh nếu ứng dụng và phụ thuộc hỗ trợ |
| Ứng dụng cần kernel hoặc hệ điều hành khách riêng | VM | Cho phép chọn và quản trị kernel khách độc lập |
| Phần mềm cũ phụ thuộc cấu hình hệ điều hành đặc thù | VM hoặc container sau khi đánh giá tương thích | VM thường dễ giữ nguyên môi trường hệ điều hành; container cần xác định phụ thuộc kernel và thư viện |
| Workload có yêu cầu cách ly mạnh giữa các tenant | VM hoặc sandbox tăng cường | Cần đánh giá ranh giới bảo mật và mô hình đe dọa |
| Cần chạy workload khác hệ điều hành trên cùng hạ tầng | VM | Các VM có thể dùng hệ điều hành khách khác nhau nếu hypervisor hỗ trợ |
| Muốn chuẩn hóa nền tảng node và triển khai ứng dụng linh hoạt | VM kết hợp container | VM quản lý node; container đóng gói ứng dụng |

Một số câu hỏi nên trả lời trước khi quyết định:

1. Ứng dụng yêu cầu kernel, driver hoặc dịch vụ hệ thống nào?
2. Workload có cần truy cập thiết bị, filesystem hoặc mạng ở mức đặc biệt không?
3. Mức cô lập cần thiết là gì và ai kiểm soát host?
4. Tần suất phát hành, thời gian khởi động và nhu cầu mở rộng ra sao?
5. Dữ liệu nào cần tồn tại khi instance bị thay thế?
6. Đội ngũ có năng lực quản trị image, registry, runtime và orchestrator hay quản trị hệ điều hành VM tốt hơn?
7. Chi phí gồm tài nguyên, license, lưu trữ image, mạng, giám sát, bảo mật và nhân lực vận hành là bao nhiêu?

## 11. Những hiểu lầm thường gặp

**Container luôn an toàn như VM:** không chính xác. Container và VM có ranh giới cô lập khác nhau. Container chia sẻ kernel host nên cần quản lý kernel, runtime, quyền và cấu hình host chặt chẽ.

**Container không chứa hệ điều hành:** container image thường chứa user space như thư viện, shell hoặc các tệp hệ thống cần thiết. Điều được chia sẻ là kernel của host trong mô hình container Linux thông thường.

**Có thể chạy mọi container trên mọi hệ điều hành:** image phụ thuộc kiến trúc CPU và môi trường kernel phù hợp. Linux container trên Windows hoặc macOS thường cần một Linux VM hoặc lớp tương thích ở phía dưới.

**Xóa container sẽ không ảnh hưởng dữ liệu:** chỉ đúng nếu dữ liệu cần giữ được lưu ở nơi bền vững. Dữ liệu trong lớp ghi tạm có thể mất khi container bị xóa.

**Container tự động làm ứng dụng có khả năng mở rộng:** container chỉ là cách đóng gói và thực thi. Ứng dụng vẫn cần thiết kế phù hợp với nhiều bản sao, xử lý trạng thái, cân bằng tải, giới hạn tài nguyên và quản lý phụ thuộc.

**Chỉ cần build image một lần là đủ:** image vẫn cần quét lỗ hổng, cập nhật thư viện và image nền, kiểm thử lại, phát hành digest mới và theo dõi sau triển khai.

## 12. Ví dụ lựa chọn nền tảng cho dịch vụ đặt hàng

Một hệ thống đặt hàng có ba thành phần: API nhận yêu cầu, worker xử lý tác vụ nền và cơ sở dữ liệu lưu đơn hàng.

API và worker có thể được đóng gói thành container vì chúng cần phát hành thường xuyên, có thể mở rộng số bản sao và không nên phụ thuộc vào dữ liệu cục bộ của container. Hai workload dùng cùng quy trình build image nhưng có lệnh khởi động và giới hạn tài nguyên khác nhau.

Cơ sở dữ liệu cần được thiết kế lưu trữ bền vững, sao lưu và phục hồi. Đội ngũ có thể dùng dịch vụ database được quản lý hoặc chạy database trên VM có volume và quy trình vận hành riêng. Chạy database trong container cũng có thể thực hiện được, nhưng phải giải quyết rõ volume, backup, phục hồi, cập nhật, nhất quán và vận hành stateful.

Một kiến trúc kết hợp có thể như sau:

- Các VM tạo thành nhóm node của nền tảng container.
- API và worker chạy thành các workload container được điều phối.
- Database chạy trên dịch vụ quản lý riêng hoặc một nhóm VM chuyên dụng.
- Registry lưu image đã kiểm thử và được định danh bằng digest.
- Secret manager cung cấp credential khi workload khởi chạy.
- Hệ thống giám sát thu thập metric, log và trạng thái rollout.

Khi phát hành API mới, pipeline build và kiểm tra image, đẩy image lên registry, sau đó cập nhật workload để orchestrator thay các bản sao theo chiến lược rollout đã chọn. Readiness probe xác định khi nào bản sao mới có thể nhận lưu lượng. Trong suốt quá trình, đội vận hành theo dõi lỗi, độ trễ, kết nối database và số lượng bản sao sẵn sàng. Nếu phiên bản mới gây lỗi, có thể dừng rollout và quay về image trước đó khi phiên bản cũ còn tương thích với schema và dữ liệu hiện tại.

Ví dụ này cho thấy container và VM giải quyết các lớp vấn đề khác nhau. Việc chọn đúng ranh giới thực thi cho từng thành phần giúp quy trình triển khai dễ kiểm soát, đồng thời giữ được các yêu cầu về dữ liệu, bảo mật và khôi phục.

## 13. Checklist trước khi đưa container vào môi trường đích

- [ ] Image được build từ nguồn xác định, có tag và digest rõ ràng.
- [ ] Image đã được kiểm thử, quét lỗ hổng và kiểm tra phụ thuộc.
- [ ] Tiến trình chạy bằng user ít quyền; không bật privileged tùy tiện.
- [ ] Cấu hình môi trường và secret được cung cấp qua cơ chế phù hợp.
- [ ] Dữ liệu cần giữ được lưu trên volume hoặc dịch vụ lưu trữ bền vững.
- [ ] CPU, bộ nhớ và các giới hạn cần thiết đã được xác định.
- [ ] Mạng, cổng, DNS và quyền truy cập dịch vụ phụ thuộc đã được kiểm tra.
- [ ] Health check phản ánh khả năng phục vụ thực tế của ứng dụng.
- [ ] Log, metric, cảnh báo và tín hiệu rollout đã sẵn sàng.
- [ ] Có phương án dừng rollout, rollback hoặc roll-forward đã được xem xét cùng khả năng tương thích dữ liệu.

## Kết luận

VM cung cấp một máy tính ảo với hệ điều hành khách riêng; container cung cấp môi trường cô lập ở cấp hệ điều hành và thường chia sẻ kernel của host. Container giúp đóng gói, phân phối và thay thế ứng dụng nhanh, trong khi VM cung cấp môi trường hệ điều hành độc lập hơn. Nền tảng triển khai có thể dùng riêng từng mô hình hoặc kết hợp chúng. Lựa chọn phù hợp cần xét đến kernel, mức cô lập, dữ liệu bền vững, hiệu năng, bảo mật và năng lực vận hành. Khi image, cấu hình, quyền, lưu trữ và kiểm tra sau phát hành được quản lý rõ ràng, container có thể trở thành đơn vị triển khai nhất quán trong quy trình CI/CD.
