# Runner tạm thời và runner dùng lâu dài: đánh đổi vận hành

GitLab Runner nhận job từ GitLab và thực thi các lệnh trong pipeline. Cách nhóm cấp phát và thu hồi hạ tầng chạy job ảnh hưởng trực tiếp đến thời gian chờ, chi phí, mức độ cô lập và công sức vận hành. Một máy Runner luôn bật có thể nhận job nhanh và tái sử dụng image đã tải; một môi trường tạm thời được tạo cho từng job giúp giảm trạng thái còn sót lại giữa các lần chạy nhưng cần thời gian khởi tạo và cơ chế tự động cấp phát.

Hai cách tổ chức này thường được gọi là runner tạm thời (ephemeral) và runner dùng lâu dài (persistent). Cần phân biệt vòng đời của tiến trình quản lý Runner với vòng đời của môi trường thực thi job. Một runner manager có thể chạy liên tục để nhận việc, trong khi mỗi job được thực thi trên một máy ảo hoặc container mới rồi bị hủy. Tương tự, Kubernetes executor có thể tạo pod mới cho mỗi job dù cluster và runner manager vẫn tồn tại lâu dài.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml. Người học sẽ so sánh hai mô hình, nhận diện các lớp hạ tầng có vòng đời khác nhau, đánh giá đánh đổi về bảo mật, hiệu năng, chi phí và độ tin cậy, rồi lựa chọn cách triển khai phù hợp với từng loại job.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt runner manager, Runner đã đăng ký, executor và môi trường thực thi job.
- Giải thích runner tạm thời và runner dùng lâu dài theo vòng đời của máy hoặc môi trường thực thi.
- So sánh hai mô hình về cô lập, tốc độ, chi phí, khả năng mở rộng và công sức vận hành.
- Nhận diện rủi ro khi dùng chung host hoặc tái sử dụng workspace giữa các job.
- Thiết kế cách chọn Runner bằng tags và chính sách bảo vệ phù hợp.
- Đề xuất mô hình kết hợp cho job kiểm thử, build và triển khai production.

## Phân biệt các thành phần và vòng đời

Trong GitLab CI/CD, từ "Runner" đôi khi được dùng để chỉ nhiều lớp khác nhau. Khi đánh giá mô hình vận hành, cần phân biệt:

- **Runner manager:** tiến trình GitLab Runner đang chạy, liên hệ với GitLab để nhận job và điều phối executor. Manager có thể hoạt động liên tục trên một máy hoặc trong một pod dịch vụ.
- **Runner được đăng ký:** danh tính và cấu hình Runner mà GitLab dùng để xác định phạm vi, tags, quyền và khả năng nhận job.
- **Executor:** cơ chế thực thi job, ví dụ Shell, Docker hoặc Kubernetes. Executor quyết định job chạy trực tiếp trên host, trong container hay trong pod.
- **Môi trường thực thi:** máy, container hoặc pod thực sự chạy script của job. Môi trường này có thể được tái sử dụng hoặc tạo mới tùy cách vận hành.

Một Runner có thể dùng executor tạo container riêng cho mỗi job nhưng vẫn chạy trên host cố định. Khi đó, container có vòng đời ngắn, còn host và runner manager vẫn tồn tại lâu dài. Ngược lại, một runner manager có thể yêu cầu hạ tầng tự động cấp máy ảo mới cho job rồi hủy máy sau khi hoàn tất.

~~~mermaid
flowchart TB
    G["GitLab"] --> M["Runner manager"]
    M --> E["Executor"]
    E --> J1["Môi trường job A"]
    E --> J2["Môi trường job B"]
    J1 --> X1["Thu hồi sau job"]
    J2 --> X2["Giữ lại hoặc tái sử dụng"]
~~~

Sơ đồ minh họa hai lựa chọn vòng đời của môi trường job. Nó không có nghĩa mọi executor đều tạo máy độc lập: Docker thường tạo container trên host hiện có, Kubernetes thường tạo pod trong cluster, còn executor kết hợp autoscaling có thể cấp máy hoặc instance mới.

## Runner tạm thời là gì?

Runner tạm thời là cách tổ chức trong đó môi trường thực thi được cấp phát cho một khoảng thời gian ngắn, thường cho một job hoặc một lượt chạy giới hạn, rồi bị hủy. Mục tiêu là bắt đầu mỗi job từ một môi trường sạch và hạn chế trạng thái tồn dư từ công việc trước.

Một cách triển khai thường gặp là runner manager hoạt động lâu dài nhưng dùng cơ chế autoscaling để tạo máy ảo hoặc instance mới khi có job. Máy mới được chuẩn bị với công cụ cần thiết, chạy job, gửi kết quả về GitLab rồi bị thu hồi. Một cách khác là dùng Kubernetes executor để tạo pod riêng cho từng job; pod bị xóa sau khi job kết thúc, trong khi cluster vẫn phục vụ nhiều job khác.

Luồng cấp phát máy thực thi tạm thời có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["GitLab giao job"] --> B["Runner manager nhận job"]
    B --> C["Cấp máy hoặc môi trường mới"]
    C --> D["Chuẩn bị image và công cụ"]
    D --> E["Chạy script của job"]
    E --> F["Gửi log và trạng thái"]
    F --> G["Thu hồi môi trường"]
~~~

Ưu điểm chính là mỗi job có một môi trường mới, dễ dự đoán hơn. Khi máy được hủy đúng cách, file tạm, tiến trình còn sót và thay đổi hệ thống từ job trước không tiếp tục tồn tại trên cùng môi trường. Mô hình cũng có thể tăng hoặc giảm số máy theo tải, tránh phải duy trì quá nhiều host nhàn rỗi.

Đổi lại, cấp phát máy, khởi động hệ điều hành, tải image, cài công cụ và kết nối mạng làm tăng thời gian khởi động. Hệ thống autoscaling còn phụ thuộc vào quota của nhà cung cấp, năng lực cluster, image registry và dịch vụ điều phối. Nếu không có năng lực dự phòng, job có thể phải chờ trong lúc môi trường mới được tạo.

## Runner dùng lâu dài là gì?

Runner dùng lâu dài thường chạy trên máy vật lý, máy ảo hoặc host cố định được duy trì liên tục. Runner manager và hạ tầng thực thi có thể nhận nhiều job qua thời gian. Nhóm cập nhật hệ điều hành, Runner, executor và công cụ build theo lịch vận hành.

Ví dụ, một VM Linux có Docker executor có thể nhận nhiều job. Mỗi job chạy trong container riêng, nhưng VM, daemon Docker, image đã tải và một phần cache cục bộ được giữ lại giữa các lần chạy. Nếu dùng Shell executor, script chạy trực tiếp trên host và có thể tác động đến file, tiến trình hoặc công cụ dùng chung.

Ưu điểm của mô hình này là môi trường luôn sẵn sàng, image và dependency có thể đã được tải, nên job thường bắt đầu nhanh hơn. Hạ tầng cố định cũng dễ dự toán tải và có thể tận dụng máy chuyên dụng, ổ đĩa nhanh hoặc thiết bị phần cứng đặc thù.

Nhược điểm là nhóm phải duy trì host ngay cả khi ít job, theo dõi dung lượng đĩa, cập nhật bảo mật, làm sạch workspace, xử lý sự cố máy và quản lý năng lực khi nhiều job chạy cùng lúc. Nếu job không được cô lập hoặc làm sạch đúng cách, file, process, credentials hoặc cấu hình còn sót lại có thể ảnh hưởng đến job sau.

## So sánh hai mô hình

| Tiêu chí | Runner tạm thời | Runner dùng lâu dài |
|---|---|---|
| Vòng đời môi trường job | Tạo mới cho job hoặc lượt chạy, sau đó thu hồi | Host được giữ lại và phục vụ nhiều job |
| Trạng thái giữa các job | Ít trạng thái cục bộ được tái sử dụng nếu hạ tầng được hủy sạch | Có thể còn image, cache, file hoặc cấu hình cục bộ |
| Thời gian bắt đầu | Có thể cao hơn do cấp phát và chuẩn bị môi trường | Thường thấp hơn khi host và công cụ đã sẵn sàng |
| Khả năng mở rộng | Có thể tăng/giảm tự động theo tải, tùy hạ tầng | Thường cần dự trù và bổ sung host hoặc concurrency |
| Chi phí | Trả theo thời gian sử dụng có thể tiết kiệm khi tải biến động; có chi phí khởi động và tài nguyên tạm | Có chi phí duy trì năng lực nhàn rỗi; dễ dự toán với tải ổn định |
| Cô lập | Hỗ trợ giảm ảnh hưởng giữa job nếu mỗi job có máy hoặc môi trường riêng và bị hủy đúng cách | Phụ thuộc executor, cấu hình host, quyền và quy trình làm sạch |
| Vận hành | Cần quản lý autoscaling, image nền, quota và lỗi cấp phát | Cần vá lỗi, giám sát, làm sạch, nâng cấp và quản lý dung lượng host |
| Cache cục bộ | Ít có cơ hội tái sử dụng cache trên máy đã bị hủy | Có thể tận dụng cache và image đã tải |
| Trường hợp phù hợp | Job không tin cậy, tải biến động, build cần môi trường sạch | Tải ổn định, công cụ chuyên dụng, job cần tài nguyên luôn sẵn sàng |

Không mô hình nào tự động bảo đảm an toàn hoặc hiệu năng tốt. Kết quả phụ thuộc vào mức độ cô lập thực tế, cách quản lý secrets, quyền của job, cấu hình executor và khả năng vận hành hạ tầng.

## Cô lập và rủi ro bảo mật

### Môi trường tạm thời giảm trạng thái tồn dư

Nếu mỗi job nhận một máy ảo riêng và máy được hủy sau khi hoàn tất, job tiếp theo không dùng lại hệ thống file hoặc tiến trình của máy trước. Điều này giảm nguy cơ job vô tình đọc dữ liệu còn sót hoặc tác động đến môi trường dùng chung.

Tuy nhiên, chỉ tạo container mới trên cùng một host không đồng nghĩa với cô lập ở mức máy ảo. Container chia sẻ kernel của host. Nếu job được cấp quyền privileged, mount thư mục nhạy cảm, truy cập Docker socket hoặc dùng host network, ranh giới bảo vệ có thể suy yếu đáng kể. Cần đánh giá cấu hình thực thi và mức tin cậy của mã được chạy.

### Runner lâu dài cần phân vùng theo mức độ tin cậy

Một host dùng chung cho nhiều project hoặc cho cả mã nguồn nội bộ và mã nguồn bên ngoài có thể tạo đường truy cập chéo nếu quyền và executor không được giới hạn. Rủi ro đặc biệt cao với Shell executor vì script chạy trực tiếp trên host, có thể đọc file mà tài khoản chạy Runner được phép truy cập và ảnh hưởng tiến trình dùng chung.

Với runner lâu dài, nên:

- Tách Runner theo project, nhóm hoặc mức độ tin cậy của workload.
- Không chạy job không tin cậy trên host có secrets hoặc quyền triển khai production.
- Dùng tài khoản hệ điều hành có quyền tối thiểu và giới hạn quyền truy cập filesystem.
- Làm sạch workspace và dữ liệu tạm sau job; không dựa vào việc job trước tự dọn đúng.
- Tránh mount Docker socket hoặc bật privileged nếu không có yêu cầu rõ ràng.
- Cập nhật hệ điều hành, GitLab Runner, executor và image nền thường xuyên.

### Tags không phải ranh giới bảo mật

Job có thể chọn Runner bằng `tags`, nhưng tags chỉ là tiêu chí ghép job với Runner. Việc một job có tag `production` không tự chứng minh rằng chỉ người có thẩm quyền mới chạy được job đó. Cần kết hợp cấu hình Runner được bảo vệ, protected branches hoặc tags, quyền chạy pipeline, protected environments và quy tắc phê duyệt triển khai.

## Hiệu năng, cache và chi phí

Runner tạm thời thường phải trả thời gian khởi tạo cho mỗi môi trường mới. Tối ưu bằng image nền nhỏ, chuẩn bị sẵn image đã cài công cụ, đặt Runner gần registry và dịch vụ phụ thuộc, hoặc duy trì một lượng nhỏ capacity ấm nếu hạ tầng hỗ trợ. Capacity ấm làm giảm thời gian chờ nhưng có thể làm tăng chi phí và tạo lại một phần trạng thái dùng chung.

Runner lâu dài có thể tận dụng image đã tải và cache cục bộ, nhưng cache cần có khóa và phạm vi phù hợp. Không dùng cache để lưu credentials hoặc dữ liệu nhạy cảm. Cache có thể bị làm mới hoặc mất; artifact mới là cơ chế phù hợp để chuyển đầu ra bắt buộc giữa các job.

Khi so sánh chi phí, không chỉ tính số phút CPU. Cần tính thời gian máy nhàn rỗi, dung lượng đĩa, chi phí registry và mạng, chi phí autoscaling, thời gian vận hành và tác động của job chờ. Với workload biến động mạnh, máy tạm thời có thể tiết kiệm năng lực nhàn rỗi. Với workload đều và liên tục, host cố định có thể tận dụng tài nguyên tốt hơn.

Nên đo các chỉ số:

- Thời gian từ lúc pipeline tạo đến khi job bắt đầu.
- Thời gian chuẩn bị môi trường so với thời gian chạy script thực tế.
- Tỷ lệ job chờ do thiếu Runner hoặc thiếu năng lực autoscaling.
- Tỷ lệ cache hit và thời gian tải image/dependency.
- Chi phí theo job thành công, theo project hoặc theo nhóm workload.
- Tần suất lỗi do host, image, quota, mạng hoặc môi trường không sạch.

## Chọn executor và mô hình vòng đời phù hợp

Executor và vòng đời hạ tầng là hai quyết định liên quan nhưng khác nhau. Ví dụ:

| Cách chạy | Môi trường thực thi | Host hoặc cluster |
|---|---|---|
| Shell executor trên VM cố định | Script chạy trực tiếp trên host | Thường dùng lâu dài |
| Docker executor trên VM cố định | Container riêng cho job | Host và Docker daemon dùng lâu dài |
| Kubernetes executor | Pod riêng cho job | Cluster và runner manager có thể dùng lâu dài |
| Executor kết hợp autoscaling | Máy hoặc instance mới cho job | Máy thực thi tạm thời; manager có thể vẫn chạy liên tục |

Vì vậy, không nên chỉ nhìn tên executor để kết luận môi trường là tạm thời hay lâu dài. Hãy hỏi: thành phần nào được tạo mới, thành phần nào được tái sử dụng, dữ liệu nào tồn tại sau job và ai có thể truy cập chúng?

### Docker executor trên host lâu dài

Mô hình này phù hợp khi nhóm muốn container hóa công việc nhưng vẫn tận dụng một VM cố định. Container giúp đóng gói môi trường job, còn host chịu trách nhiệm cung cấp Docker daemon và tài nguyên. Cần cấu hình dọn container, image hoặc volume theo chính sách; tránh chia sẻ volume chứa dữ liệu nhạy cảm giữa các job.

### Kubernetes executor

Kubernetes executor thường tạo pod cho từng job. Pod có thể được cấu hình resource requests/limits, service account, network policy, volume và các giới hạn bảo mật. Pod bị xóa sau job theo cấu hình, nhưng node, cluster, storage, image cache và các thành phần quản lý vẫn có vòng đời riêng. Pod riêng không bảo đảm cách ly hoàn toàn nếu nhiều workload dùng chung node hoặc được cấp quyền quá rộng.

### Máy ảo tạm thời theo job

Mô hình này tạo ranh giới mạnh hơn container dùng chung host khi mỗi job chạy trên VM riêng và VM bị thu hồi sau đó. Đổi lại, khởi động VM có thể lâu hơn và cần quản lý image nền, thông tin đăng ký Runner, quota, mạng, log và quá trình hủy máy. Cần bảo đảm máy bị thu hồi kể cả khi job timeout hoặc bị hủy giữa chừng.

## Kết hợp runner tạm thời và lâu dài trong một dự án

Nhiều nhóm không cần ép toàn bộ pipeline vào một mô hình. Có thể dùng Runner tạm thời cho kiểm thử mã nguồn chưa được tin cậy hoặc build cần môi trường sạch, đồng thời dùng Runner lâu dài chuyên dụng cho công việc nội bộ cần công cụ đặc thù. Job triển khai production nên chạy trên nhóm Runner được bảo vệ và chỉ nhận workload từ ref, người dùng và environment được phép.

Ví dụ chọn Runner bằng tags:

~~~yaml
stages:
  - test
  - build
  - deploy

unit_test:
  stage: test
  tags:
    - linux
    - ephemeral
  script:
    - ./scripts/test.sh

build_internal:
  stage: build
  tags:
    - linux
    - persistent
  script:
    - ./scripts/build.sh

deploy_production:
  stage: deploy
  tags:
    - linux
    - production
  environment:
    name: production
  script:
    - ./scripts/deploy.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
~~~

Đây là ví dụ chọn Runner theo tags; nó không tự tạo hoặc hủy máy. Quản trị viên cần cấu hình các Runner tương ứng trong GitLab và hạ tầng. Runner mang tag `ephemeral` phải được nối với cơ chế cấp phát và thu hồi môi trường tạm thời; Runner `persistent` dùng host duy trì lâu dài; Runner `production` cần được bảo vệ và giới hạn project/ref theo chính sách.

Tag `production` không thay thế protected Runner hoặc protected environment. Cần bảo đảm chỉ các pipeline được phép mới có thể sử dụng Runner triển khai và chỉ người có thẩm quyền mới có thể chạy job manual trong môi trường production.

## Ví dụ quyết định mô hình theo loại workload

| Workload | Mô hình thường phù hợp | Lý do và điều kiện |
|---|---|---|
| Kiểm thử merge request từ nguồn chưa tin cậy | Môi trường tạm thời, quyền hạn chế | Giảm trạng thái tồn dư; không cấp secrets production; cần kiểm soát network và quyền truy cập |
| Build ứng dụng phổ biến, tải đều | Runner lâu dài hoặc autoscaling có capacity ấm | Có thể tận dụng image và cache; chọn theo mức sử dụng và chi phí nhàn rỗi |
| Build cần môi trường sạch, có thể chạy song song cao | Runner tạm thời | Mở rộng theo tải và giảm nhiễm chéo giữa job |
| Build cần thiết bị hoặc công cụ đặc thù | Runner lâu dài chuyên dụng | Thiết bị và môi trường đặc biệt có thể khó tạo mới cho mỗi job |
| Triển khai staging | Runner phù hợp với môi trường, thường có thể tự động hóa | Cấp đúng credentials staging và giới hạn environment |
| Triển khai production | Runner được bảo vệ, tách biệt và có kiểm soát | Kết hợp protected refs, quyền triển khai và phê duyệt; vòng đời có thể tạm thời hoặc lâu dài tùy hạ tầng |

Đây là điểm xuất phát để đánh giá, không phải quy tắc cứng. Mức độ tin cậy của mã nguồn, yêu cầu tuân thủ, tải, khả năng autoscaling và công cụ của tổ chức mới quyết định lựa chọn cuối cùng.

## Quy trình lựa chọn và vận hành

Khi thiết kế hạ tầng Runner cho dự án, có thể thực hiện theo các bước:

1. **Phân loại workload:** xác định job đến từ branch, merge request, tag hay schedule; đánh giá độ tin cậy của mã nguồn và quyền mà job cần.
2. **Xác định yêu cầu môi trường:** hệ điều hành, kiến trúc CPU, bộ nhớ, thiết bị, công cụ, network và quyền truy cập dịch vụ.
3. **Chọn ranh giới cô lập:** quyết định tạo container, pod, VM hay dùng host trực tiếp; xác định thành phần nào được tái sử dụng.
4. **Ước lượng tải và chi phí:** đo số job đồng thời, thời gian chờ, thời gian khởi động, mức sử dụng tài nguyên và thời gian host nhàn rỗi.
5. **Tách Runner theo mục đích:** đặt tags rõ ràng, giới hạn project, protected status và concurrency theo năng lực thực tế.
6. **Quản lý trạng thái:** xác định cách dọn workspace, container, volume, file tạm và credentials; quy định cache nào được chia sẻ.
7. **Kiểm tra khả năng thu hồi:** xác nhận máy hoặc pod được xóa khi job thành công, thất bại, timeout hoặc bị hủy.
8. **Giám sát và điều chỉnh:** theo dõi queue time, tỷ lệ lỗi, chi phí, cache hit, tài nguyên và sự cố bảo mật để thay đổi capacity hoặc mô hình khi cần.

## Lỗi vận hành thường gặp

### Cho rằng container mới đồng nghĩa host mới

Docker executor có thể tạo container mới cho mỗi job trên cùng một VM. Container tách filesystem và process ở mức nhất định, nhưng kernel, daemon và một số tài nguyên vẫn dùng chung. Nếu yêu cầu cách ly cao, cần đánh giá VM riêng hoặc cấu hình Kubernetes/host phù hợp.

### Để job không tin cậy chạy trên Runner có secrets

Mã trong merge request có thể thay đổi script và đọc các biến được cấp cho job. Không cấp credentials production cho pipeline không tin cậy; tách Runner, protected variables và quyền theo ref/environment.

### Tái sử dụng workspace mà không làm sạch

File hoặc tiến trình còn sót có thể làm kết quả job sau không xác định hoặc làm lộ dữ liệu. Dùng môi trường tạm thời hoặc cấu hình cleanup đáng tin cậy; không giả định mọi script luôn tự dọn.

### Xem cache là dữ liệu đầu ra bắt buộc

Cache có thể mất hoặc bị làm mới. Dùng artifact cho đầu ra cần chuyển giữa job hoặc cần lưu theo pipeline; giới hạn cache key và phạm vi để tránh chia sẻ dữ liệu nhạy cảm.

### Autoscaling nhưng không có capacity hoặc quota dự phòng

Khi nhiều job đến cùng lúc, nhà cung cấp có thể giới hạn số máy hoặc thời gian tạo máy. Theo dõi queue time, quota và lỗi cấp phát; đặt concurrency phù hợp và chuẩn bị cách xử lý khi autoscaler không tạo được môi trường.

### Không thu hồi máy khi job bị hủy

Job timeout hoặc bị hủy có thể để lại máy tạm nếu quy trình dọn dẹp không xử lý mọi trạng thái. Cần có cơ chế timeout, kiểm tra instance tồn dư và thu hồi theo nhãn hoặc định danh job.

## Ghi nhớ

- Runner manager, Runner đã đăng ký, executor và môi trường thực thi là các lớp khác nhau, có thể có vòng đời khác nhau.
- Runner tạm thời tạo môi trường job mới rồi thu hồi; Runner lâu dài tái sử dụng host qua nhiều job.
- Container hoặc pod mới không nhất thiết có nghĩa host hoặc cluster cũng mới.
- Môi trường tạm thời giảm trạng thái tồn dư nhưng có thể tăng thời gian khởi động và phụ thuộc autoscaling.
- Runner lâu dài tận dụng image và cache tốt hơn nhưng cần vá lỗi, làm sạch và phân vùng theo mức độ tin cậy.
- Tags chỉ chọn Runner phù hợp; cần thêm protected Runner, protected refs, protected environments và quyền phù hợp để bảo vệ triển khai.
- Mô hình kết hợp thường phù hợp: chọn vòng đời theo độ tin cậy, yêu cầu môi trường, tải và quyền của từng nhóm job.

## Câu hỏi tự kiểm tra

1. Vì sao runner manager có thể chạy lâu dài trong khi môi trường thực thi job vẫn là tạm thời?
2. Docker executor trên một VM cố định khác máy ảo tạm thời theo job ở điểm nào?
3. Nêu hai lợi ích và hai chi phí vận hành của Runner tạm thời.
4. Vì sao Shell executor trên Runner dùng chung cần được giới hạn với mã nguồn không tin cậy?
5. Tags có đủ để bảo vệ job triển khai production không? Cần kết hợp những cơ chế nào?

