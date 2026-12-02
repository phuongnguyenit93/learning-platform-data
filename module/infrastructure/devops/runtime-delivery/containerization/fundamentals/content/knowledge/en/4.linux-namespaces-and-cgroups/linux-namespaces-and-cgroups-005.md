# UTS namespace và phạm vi hostname của container

Trong chương **Cơ chế cô lập bằng Linux namespaces và cgroups**, UTS namespace là một cơ chế của kernel Linux dùng để cô lập một số thông tin nhận diện hệ thống giữa các nhóm tiến trình. Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Khi một container có hostname riêng, điều đó không có nghĩa container sở hữu một kernel hoặc một máy chủ vật lý riêng. Runtime đặt tiến trình container vào một UTS namespace. Các tiến trình trong namespace đó nhìn thấy hostname và NIS domain name được gán cho namespace; tiến trình ở namespace khác có thể nhìn thấy giá trị khác.

Sau bài học, người học có thể:

- Giải thích UTS namespace cô lập những thông tin nào của hệ thống.
- Phân biệt hostname, NIS domain name, DNS name và địa chỉ IP.
- Mô tả cách Docker tạo UTS namespace và cấu hình hostname khi khởi chạy container.
- Kiểm tra hostname và UTS namespace từ host cũng như bên trong container.
- Nhận biết ảnh hưởng khi container chia sẻ UTS namespace với host.

## 1. UTS namespace là gì?

**UTS namespace** là một loại Linux namespace cô lập hai thông tin nhận diện hệ thống:

- **Hostname**, tương ứng với trường **nodename** trong cấu trúc thông tin do lời gọi hệ thống **uname()** cung cấp.
- **NIS domain name**, thường được gọi ngắn là domain name trong các công cụ Linux cũ, tương ứng với trường **domainname**.

UTS là tên bắt nguồn từ cấu trúc **utsname** được dùng để cung cấp thông tin nhận diện hệ thống. Khi một tiến trình gọi các công cụ như **hostname** hoặc **uname -n**, kernel trả về giá trị thuộc UTS namespace mà tiến trình đang tham gia.

Ví dụ, host có hostname **build-node-01**. Một container có thể có hostname **catalog-api**. Khi tiến trình trong container đọc hostname, nó nhìn thấy **catalog-api**; tiến trình trên host vẫn nhìn thấy **build-node-01**.

UTS namespace không tạo ra kernel riêng. Các tiến trình trong những UTS namespace khác nhau vẫn sử dụng cùng kernel Linux của host. Những thông tin như phiên bản kernel và kiến trúc máy không được UTS namespace ảo hóa theo cách hostname được ảo hóa.

## 2. Hostname, NIS domain name và DNS là các khái niệm khác nhau

Các thuật ngữ này thường xuất hiện cạnh nhau trong cấu hình mạng nhưng có vai trò khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Hostname | Tên hệ thống mà kernel trả về qua thông tin UTS | **catalog-api** |
| NIS domain name | Tên miền dùng trong hệ thống Network Information Service (NIS) truyền thống | **engineering** |
| DNS name | Tên trong hệ thống phân giải tên miền DNS | **catalog.internal.example** |
| IP address | Địa chỉ mạng được dùng để định tuyến và truyền dữ liệu | **172.20.0.5** |

Hostname là thông tin nhận diện của môi trường hệ thống. DNS là hệ thống phân giải tên thành địa chỉ hoặc dữ liệu DNS khác. Việc đặt hostname **catalog-api** không tự động tạo bản ghi DNS để máy khác có thể phân giải tên đó.

NIS domain name cũng không phải hậu tố DNS. Lệnh **domainname** trên Linux thường hiển thị hoặc thay đổi NIS domain name của UTS namespace. Không nên suy ra rằng **domainname** sẽ cấu hình DNS suffix, DNS search domain hoặc vùng DNS mà máy chủ quản lý.

Việc phân giải tên trong container còn phụ thuộc vào cấu hình mạng, **/etc/hosts**, **/etc/resolv.conf**, DNS server và cơ chế DNS của nền tảng container. Docker có thể tạo các mục ánh xạ hostname trong **/etc/hosts** của container, nhưng hành vi phân giải tên giữa các container còn phụ thuộc network và DNS tích hợp.

Do đó, cần phân biệt hai câu hỏi:

- **Container tự nhận mình có hostname nào?** Kiểm tra UTS namespace bằng **hostname** hoặc **uname -n**.
- **Container có phân giải được một tên thành địa chỉ IP hay không?** Kiểm tra cấu hình DNS, **/etc/hosts**, network và dịch vụ phân giải tên.

## 3. UTS namespace hoạt động như thế nào?

Linux kernel gắn mỗi tiến trình với một tập namespace. Khi tiến trình được tạo trong UTS namespace mới, hostname và NIS domain name của namespace đó độc lập với các namespace khác.

Một số thao tác liên quan đến namespace:

- **clone()** có thể tạo tiến trình mới trong namespace mới bằng cờ **CLONE_NEWUTS**.
- **unshare()** cho phép tiến trình tách khỏi UTS namespace hiện tại và tham gia một namespace mới.
- **setns()** cho phép tiến trình có đủ quyền tham gia một namespace đã tồn tại.
- **sethostname()** và **setdomainname()** thay đổi hostname hoặc NIS domain name của UTS namespace mà tiến trình đang tham gia, nếu tiến trình có quyền cần thiết.

Sơ đồ khái quát:

~~~mermaid
flowchart TB
    K["Kernel Linux dùng chung"]
    subgraph U1["UTS namespace A"]
        A1["Tiến trình host"]
        A2["Hostname: build-node-01"]
    end
    subgraph U2["UTS namespace B"]
        B1["Tiến trình container A"]
        B2["Hostname: catalog-api"]
    end
    subgraph U3["UTS namespace C"]
        C1["Tiến trình container B"]
        C2["Hostname: worker"]
    end
    K --- U1
    K --- U2
    K --- U3
~~~

Các namespace trong sơ đồ có hostname riêng nhưng cùng sử dụng kernel Linux. UTS namespace chỉ điều chỉnh góc nhìn về những thông tin nhận diện thuộc UTS; nó không tự cô lập PID, network, mount, user hoặc IPC. Những phạm vi đó do các loại namespace tương ứng đảm nhiệm.

### Phạm vi hostname là phạm vi namespace

Hostname gắn với UTS namespace, không gắn cứng với một container theo định nghĩa của kernel. Container runtime thường tạo UTS namespace riêng cho mỗi container, nhưng Linux cho phép nhiều tiến trình cùng tham gia một UTS namespace. Nếu nhiều tiến trình cùng namespace, chúng cùng nhìn thấy hostname và NIS domain name của namespace đó.

Điều này giải thích vì sao một tiến trình thay đổi hostname trong UTS namespace có thể ảnh hưởng đến các tiến trình khác đang dùng chung namespace. Việc thay đổi hostname không chỉ tác động đến riêng tiến trình thực hiện lệnh.

## 4. Docker thiết lập hostname cho container

Khi chạy Linux container theo cấu hình mặc định, Docker tạo một UTS namespace riêng cho container. Docker thiết lập hostname của namespace khi tạo container. Nếu người dùng không chỉ định hostname, Docker thường dùng container ID làm hostname mặc định.

Có thể đặt hostname bằng tùy chọn **--hostname** hoặc dạng rút gọn **-h**:

~~~bash
docker run --rm --hostname catalog-api alpine:3.20 hostname
~~~

Kết quả mong đợi là:

~~~text
catalog-api
~~~

Lệnh **docker run** tạo container tạm thời từ image Alpine, đặt hostname của container thành **catalog-api**, chạy lệnh **hostname** rồi xóa container khi lệnh kết thúc.

Có thể xem hostname từ nhiều cách:

~~~bash
docker run --rm --hostname catalog-api alpine:3.20 uname -n
docker run --rm --hostname catalog-api alpine:3.20 hostname
~~~

Hai lệnh đều đọc hostname của UTS namespace. **uname -n** hiển thị nodename trong thông tin UTS; **hostname** là công cụ chuyên dùng để đọc hostname.

Docker cũng hỗ trợ tùy chọn **--domainname** để thiết lập NIS domain name của container:

~~~bash
docker run --rm --hostname catalog-api --domainname lab.example alpine:3.20 sh -c 'hostname; domainname'
~~~

Trong ví dụ này, **lab.example** là giá trị NIS domain name được thiết lập trong UTS namespace. Đây không phải thao tác tạo bản ghi DNS hoặc cấu hình DNS search domain.

### Kiểm tra cấu hình qua Docker inspect

Với container đang tồn tại, có thể xem hostname được lưu trong cấu hình container:

~~~bash
docker run -d --name uts-demo --hostname catalog-api alpine:3.20 sleep 3600
docker inspect --format '{{.Config.Hostname}}' uts-demo
docker exec uts-demo hostname
~~~

**docker inspect** hiển thị cấu hình hostname mà Docker lưu cho container. **docker exec** chạy lệnh bên trong container để đọc giá trị hostname mà tiến trình nhìn thấy tại thời điểm kiểm tra.

Hai nguồn thông tin nên nhất quán trong trường hợp thông thường. Nếu hostname bị thay đổi trong UTS namespace sau khi container khởi động, giá trị runtime có thể khác với hostname ban đầu được lưu trong cấu hình Docker. Khi điều tra, hãy phân biệt cấu hình lúc tạo container và trạng thái hiện tại của namespace.

## 5. UTS namespace mặc định và chế độ chia sẻ với host

Theo cấu hình mặc định, container có UTS namespace riêng. Thay đổi hostname bên trong namespace đó không làm thay đổi hostname của host.

Docker có tùy chọn **--uts=host** để container sử dụng UTS namespace của host Docker Engine:

~~~bash
docker run --rm --uts=host alpine:3.20 hostname
~~~

Container trong ví dụ này nhìn thấy hostname của môi trường đang chạy Docker Engine. Vì container chia sẻ UTS namespace, hostname không còn được cô lập riêng cho container đó.

Ý nghĩa của **host** phụ thuộc nơi Docker Engine thực sự chạy:

- Với Docker Engine cài trực tiếp trên Linux, UTS namespace host là namespace của máy Linux đó.
- Với Docker Desktop trên macOS hoặc Windows, Linux Engine thường chạy trong VM hoặc backend Linux. Vì vậy, **--uts=host** tham chiếu UTS namespace của môi trường Linux mà Docker Engine sử dụng, không phải hostname của macOS hoặc Windows host.

Chia sẻ UTS namespace hữu ích trong một số trường hợp cần tiến trình container nhìn thấy hostname của môi trường engine. Tuy nhiên, nó làm giảm mức cô lập về thông tin nhận diện. Không dùng chế độ này chỉ để giải quyết vấn đề DNS hoặc đặt tên dịch vụ; hãy cấu hình network và DNS theo đúng mục đích.

### So sánh hai chế độ

| Tiêu chí | UTS namespace riêng (mặc định) | **--uts=host** |
|---|---|---|
| Hostname nhìn thấy | Hostname riêng của container | Hostname của môi trường Docker Engine |
| Thay đổi hostname | Chỉ ảnh hưởng namespace riêng | Tác động đến namespace host dùng chung nếu thao tác được phép |
| Mức cô lập UTS | Có | Không |
| Dùng **--hostname** riêng | Có thể đặt khi tạo container | Không có hostname riêng độc lập với namespace host |
| Trường hợp sử dụng | Hầu hết ứng dụng container | Trường hợp đặc biệt cần chia sẻ thông tin UTS với host |

## 6. Quyền thay đổi hostname trong container

Đọc hostname thường không cần quyền quản trị. Thay đổi hostname bằng lời gọi hệ thống **sethostname()** cần capability **CAP_SYS_ADMIN** trong user namespace sở hữu UTS namespace đó.

Docker thường thiết lập hostname lúc tạo container, vì vậy ứng dụng thông thường chỉ cần đọc hostname. Bộ capability mặc định của container không cấp **CAP_SYS_ADMIN**; do đó, lệnh thay đổi hostname từ bên trong container có thể thất bại với lỗi **Operation not permitted**.

Ví dụ thử đọc hostname:

~~~bash
docker run --rm --hostname api-dev alpine:3.20 hostname
~~~

Nếu thử thay đổi hostname từ bên trong một container không có quyền phù hợp:

~~~bash
docker run --rm --hostname api-dev alpine:3.20 sh -c 'hostname changed-name'
~~~

Lệnh có thể bị từ chối vì container không có capability cần thiết. Đây là hành vi bảo vệ quyền hạn, không phải bằng chứng rằng UTS namespace không hoạt động.

Không nên cấp **--privileged** hoặc thêm **CAP_SYS_ADMIN** chỉ để thay hostname. Quyền này rất rộng và có thể làm suy giảm đáng kể ranh giới bảo mật. Hãy đặt hostname bằng **--hostname** hoặc cấu hình tương ứng trong hệ thống điều phối khi tạo container.

## 7. Quan sát UTS namespace trên Linux

Linux cung cấp thông tin namespace qua **/proc**. Liên kết **/proc/<pid>/ns/uts** trỏ đến UTS namespace mà tiến trình đang tham gia. Giá trị hiển thị thường có dạng **uts:[402653xxxx]**; số bên trong là inode nhận diện namespace trong kernel.

Trên Linux host, kiểm tra namespace của shell hiện tại:

~~~bash
readlink /proc/self/ns/uts
hostname
uname -n
~~~

Chạy một container với UTS namespace riêng và xem namespace:

~~~bash
docker run --rm alpine:3.20 sh -c 'readlink /proc/self/ns/uts; hostname; uname -n'
~~~

Nếu container dùng UTS namespace riêng, mã định danh namespace thường khác với UTS namespace của shell host. Không nên dựa duy nhất vào con số inode qua các lần khởi động, vì namespace có thể được giải phóng và inode được tái sử dụng.

Với container đang chạy:

~~~bash
docker run -d --name uts-observe --hostname observe-node alpine:3.20 sleep 3600
docker exec uts-observe readlink /proc/self/ns/uts
docker exec uts-observe hostname
docker rm -f uts-observe
~~~

Lệnh **docker exec** chạy trong cùng môi trường namespace của container. Khi container bị xóa, tiến trình và UTS namespace riêng của nó được giải phóng khi không còn tiến trình tham chiếu.

### Tạo UTS namespace thử nghiệm bằng unshare

Trên Linux, công cụ **unshare** của gói util-linux có thể tạo một UTS namespace mới để quan sát trực tiếp cơ chế kernel:

~~~bash
sudo unshare --uts --fork sh -c 'hostname uts-lab; hostname; uname -n'
hostname
~~~

Lệnh đầu chạy shell trong UTS namespace mới, đặt hostname thành **uts-lab** rồi đọc lại. Lệnh thứ hai chạy sau khi shell thử nghiệm kết thúc, hiển thị hostname của namespace ban đầu. Hostname ban đầu không bị thay đổi.

Thao tác tạo namespace và thay đổi hostname yêu cầu quyền phù hợp. Trên hệ thống bị giới hạn user namespace hoặc chính sách bảo mật, lệnh có thể không được phép thực hiện.

## 8. UTS namespace không thay thế network namespace và DNS

UTS namespace và network namespace giải quyết hai vấn đề khác nhau:

- UTS namespace cô lập hostname và NIS domain name.
- Network namespace cô lập góc nhìn mạng như network device, địa chỉ IP, bảng định tuyến, socket và một số tài nguyên mạng khác.

Một container có thể có hostname **catalog-api** nhưng vẫn không thể được container khác phân giải tên nếu DNS hoặc cấu hình mạng không cung cấp bản ghi tương ứng.

Trong Docker, user-defined bridge network cung cấp DNS tích hợp để các container trên cùng network có thể tìm nhau bằng tên hoặc alias theo cấu hình. Đây là cơ chế discovery ở tầng mạng do Docker cung cấp; nó không phải chức năng tự động của UTS namespace.

Ví dụ tạo network và hai container:

~~~bash
docker network create app-net
docker run -d --name catalog --hostname catalog-api --network app-net nginx:alpine
docker run --rm --network app-net busybox:1.36 nslookup catalog
~~~

Trong ví dụ, **catalog-api** là hostname bên trong container **catalog**. Tên **catalog** được Docker dùng làm tên container trên user-defined network để DNS tích hợp có thể phân giải. Hai tên có thể giống nhau nếu người vận hành lựa chọn, nhưng chúng thuộc hai vai trò khác nhau.

Nếu cần tên ổn định để các dịch vụ khác truy cập, hãy cấu hình service name hoặc network alias phù hợp. Đừng chỉ đổi hostname rồi giả định DNS bên ngoài sẽ tự cập nhật.

## 9. UTS namespace trong vòng đời container

UTS namespace được thiết lập khi runtime tạo container. Hostname là một phần cấu hình nhận diện của môi trường chạy, nên cần được quản lý cùng với các thiết lập triển khai khác.

Một vòng đời thông thường:

1. Người vận hành hoặc hệ thống điều phối chọn hostname mong muốn.
2. Docker nhận cấu hình qua **--hostname** hoặc cấu hình tương đương.
3. Runtime tạo UTS namespace riêng và thiết lập hostname cho namespace.
4. Tiến trình trong container đọc hostname qua **hostname**, **uname -n** hoặc API hệ thống.
5. Khi container bị xóa, UTS namespace riêng được giải phóng khi không còn tiến trình sử dụng.
6. Container mới được tạo có thể nhận hostname mới, dù image ứng dụng vẫn giống phiên bản trước.

Hostname thường phục vụ log, chẩn đoán và nhận diện nội bộ của tiến trình. Với hệ thống triển khai nhiều replica, không nên xem hostname là định danh bền vững của ứng dụng. Container có thể bị thay thế, hostname có thể thay đổi và địa chỉ IP có thể được cấp lại.

Nếu cần định danh dịch vụ ổn định, hãy dùng cơ chế service discovery, DNS nội bộ, tên service của hệ thống điều phối hoặc một định danh ứng dụng được quản lý riêng.

## 10. Thực hành: so sánh hostname của host và container

Mục tiêu là quan sát hostname của host, hostname riêng của container và hostname khi chia sẻ UTS namespace.

### Bước 1: Xem hostname trên host

Trên Linux:

~~~bash
hostname
uname -n
readlink /proc/self/ns/uts
~~~

Ghi lại hostname và mã định danh UTS namespace của shell hiện tại.

### Bước 2: Tạo hai container có hostname khác nhau

~~~bash
docker run -d --name uts-a --hostname api-a alpine:3.20 sleep 3600
docker run -d --name uts-b --hostname worker-b alpine:3.20 sleep 3600
~~~

Đọc hostname và namespace:

~~~bash
docker exec uts-a hostname
docker exec uts-b hostname
docker exec uts-a readlink /proc/self/ns/uts
docker exec uts-b readlink /proc/self/ns/uts
~~~

Hai container có hostname khác nhau và thông thường có UTS namespace riêng. Việc chúng dùng chung image Alpine không làm cho hostname trở thành một giá trị dùng chung, vì hostname thuộc cấu hình runtime và UTS namespace.

### Bước 3: Chạy container chia sẻ UTS namespace host

Trên Docker Engine Linux:

~~~bash
docker run --rm --uts=host alpine:3.20 hostname
~~~

So sánh kết quả với hostname của host ở bước 1. Nếu dùng Docker Desktop, hostname được nhìn thấy là của môi trường Linux VM/backend mà Docker Engine chạy trong đó.

### Bước 4: Dọn dẹp

~~~bash
docker rm -f uts-a uts-b
~~~

Lệnh xóa hai container thử nghiệm. Không cần xóa image Alpine nếu vẫn còn dùng cho những bài thực hành khác.

## 11. Những nhầm lẫn thường gặp

**“Mỗi container có một kernel riêng vì có hostname riêng.”** Hostname riêng chỉ cho thấy tiến trình nhìn thấy một UTS namespace khác. Các Linux containers vẫn sử dụng kernel Linux chung của môi trường engine.

**“Hostname chính là DNS name.”** Hostname là thông tin nhận diện trong UTS namespace. DNS name được phân giải bởi hệ thống DNS và cấu hình mạng; đổi hostname không tự tạo bản ghi DNS.

**“NIS domain name là DNS domain suffix.”** NIS domain name là thông tin riêng thuộc UTS namespace, không đồng nghĩa DNS search domain hoặc tên miền DNS.

**“Đổi hostname trong một container sẽ đổi hostname của host.”** Với UTS namespace riêng mặc định, thay đổi chỉ thuộc namespace container. Khi dùng **--uts=host**, container chia sẻ namespace host và ranh giới này không còn.

**“UTS namespace cô lập toàn bộ thông tin hệ điều hành.”** UTS namespace cô lập hostname và NIS domain name. Kernel release, phiên bản kernel và kiến trúc máy vẫn phản ánh kernel dùng chung.

**“Hostname của container quyết định địa chỉ IP.”** Địa chỉ IP được quản lý bởi network namespace và cấu hình mạng. Hostname không tự cấp hoặc thay đổi địa chỉ IP.

**“Cấp privileged là cách phù hợp để đổi hostname.”** Docker cho phép cấu hình hostname khi tạo container. Cấp quyền đặc biệt rộng chỉ để thay đổi một giá trị nhận diện là không cần thiết.

## 12. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Host có hostname **node-01**, container A có hostname **api-a** và container B có hostname **worker-b**. Vì sao ba tiến trình có thể nhìn thấy ba giá trị hostname khác nhau dù dùng cùng kernel Linux?
2. Hai container dùng chung một UTS namespace. Nếu một tiến trình thay đổi hostname thành **batch-node**, các tiến trình còn lại trong namespace sẽ nhìn thấy giá trị nào?
3. Một container có hostname **catalog-api** nhưng không thể phân giải tên **catalog-db**. Cần kiểm tra những thành phần nào ngoài UTS namespace?
4. Vì sao **uname -n** trong container có thể khác hostname của host, trong khi **uname -r** vẫn hiển thị cùng kernel release?
5. Khi chạy **docker run --uts=host**, từ **host** trên Docker Desktop có thể chỉ môi trường nào?
6. Vì sao Docker mặc định cấu hình hostname lúc tạo container thay vì yêu cầu ứng dụng tự thay hostname khi khởi động?
7. Hãy mô tả cách kiểm tra UTS namespace bằng **/proc/self/ns/uts** và giải thích vì sao mã inode không phải định danh bền vững qua mọi lần chạy.

## 13. Ghi nhớ

- UTS namespace là cơ chế Linux cô lập hostname và NIS domain name giữa các nhóm tiến trình.
- Hostname thuộc UTS namespace; nó không phải DNS name và không quyết định địa chỉ IP.
- Docker thường tạo UTS namespace riêng cho Linux container và cho phép cấu hình hostname bằng **--hostname** hoặc NIS domain name bằng **--domainname**.
- **--uts=host** khiến container chia sẻ UTS namespace của môi trường Docker Engine. Với Docker Desktop, môi trường đó thường là Linux VM/backend.
- Thay đổi hostname cần quyền **CAP_SYS_ADMIN** trong user namespace sở hữu UTS namespace. Bộ quyền mặc định của container thường không cấp capability này.
- UTS namespace chỉ xử lý thông tin nhận diện hệ thống. Network namespace, DNS, PID, mount và cgroups đảm nhiệm những phạm vi cô lập khác.
