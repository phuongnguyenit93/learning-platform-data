# Phân định kiến thức chung với hướng dẫn chuyên sâu Kubernetes và Helm

Trong module `DEVOPS_ORCHESTRATION_FUNDAMENTALS`, người học cần hiểu cách một nền tảng điều phối container vận hành: hệ thống tiếp nhận trạng thái mong muốn, chọn nơi chạy workload, cung cấp khả năng khám phá dịch vụ và lưu trữ, theo dõi vòng đời tài nguyên, tự phục hồi và hỗ trợ mở rộng. Kubernetes là nền tảng tham chiếu chính để quan sát những cơ chế này. Helm thường xuất hiện cùng Kubernetes để đóng gói và quản lý việc cài đặt ứng dụng.

Tuy nhiên, kiến thức về điều phối container có phạm vi rộng hơn cú pháp của một nền tảng cụ thể. Một bài học nền tảng cần giải thích vấn đề, mô hình và nguyên lý có thể áp dụng ở nhiều hệ thống. Hướng dẫn chuyên sâu Kubernetes hoặc Helm cần giải thích cách một công cụ cụ thể hiện thực hóa nguyên lý đó, với đối tượng, cấu hình, lệnh, giới hạn và quy trình vận hành tương ứng. Phân định đúng hai lớp giúp người học hiểu bản chất trước, đồng thời vẫn có đủ năng lực thao tác trên nền tảng thực tế.

## 1. Hai lớp kiến thức phục vụ hai mục tiêu khác nhau

### Kiến thức chung về điều phối container

Kiến thức chung mô tả các vấn đề mà nhiều nền tảng điều phối cần giải quyết, bất kể tên sản phẩm hay giao diện quản trị. Nội dung tập trung vào câu hỏi: hệ thống cần bảo đảm điều gì, các thành phần phối hợp ra sao, trạng thái được duy trì như thế nào và phải đánh đổi điều gì khi vận hành.

Ví dụ, một workload có thể được mô tả bằng số bản sao mong muốn. Bộ điều khiển liên tục so sánh trạng thái thực tế với trạng thái mong muốn và tạo hoặc loại bỏ workload để đưa hệ thống về gần mục tiêu. Đây là nguyên lý điều hòa trạng thái. Người học có thể gặp nguyên lý này trong Kubernetes và các nền tảng điều phối khác, dù tên đối tượng, thuật toán và cách cấu hình không giống nhau.

Những nội dung sau thường thuộc lớp kiến thức chung:

- **Trạng thái mong muốn và vòng điều khiển:** khai báo kết quả cần đạt, quan sát trạng thái hiện tại, tính toán sai lệch và thực hiện hành động điều chỉnh. Cần hiểu vì sao hệ thống điều phối thường hoạt động liên tục thay vì chỉ chạy một tập lệnh triển khai một lần.
- **Lập lịch workload:** lựa chọn máy hoặc nút phù hợp dựa trên tài nguyên, ràng buộc, mức độ ưu tiên, khả năng đáp ứng và chính sách phân bố. Kiến thức nền tảng giải thích tiêu chí và đánh đổi, không phụ thuộc vào tên trường cấu hình của một scheduler.
- **Khám phá và giao tiếp dịch vụ:** cung cấp cách để thành phần gọi tìm được thành phần nhận, dù địa chỉ của workload có thể thay đổi theo thời gian. Cần phân biệt danh tính dịch vụ ổn định với địa chỉ của từng phiên bản workload.
- **Lưu trữ và tính bền vững:** phân biệt dữ liệu gắn với vòng đời container với dữ liệu cần tồn tại qua lần tạo lại workload; hiểu yêu cầu về dung lượng, hiệu năng, độ bền và phạm vi truy cập.
- **Vòng đời và cập nhật workload:** tạo, thay thế, dừng, cập nhật phiên bản và kiểm soát thời điểm một phiên bản được xem là sẵn sàng phục vụ.
- **Tự phục hồi và kiểm tra sức khỏe:** phát hiện workload không hoạt động đúng, xác định hành động khắc phục phù hợp và hiểu giới hạn của việc tự động khởi động lại.
- **Mở rộng:** phân biệt mở rộng số bản sao với mở rộng tài nguyên của một bản sao; hiểu tín hiệu, ngưỡng, độ trễ và giới hạn ảnh hưởng đến quyết định autoscaling.
- **Danh tính và phân quyền:** xác định chủ thể nào được phép thực hiện hành động nào trên tài nguyên nào, theo nguyên tắc quyền tối thiểu.
- **Quan sát và chẩn đoán:** kết hợp trạng thái, sự kiện, log, metric và dấu vết để tìm nguyên nhân, thay vì chỉ dựa vào một thông báo lỗi.

Một bài thuộc lớp này nên làm rõ thuật ngữ, mô hình, luồng hoạt động, điều kiện đúng, trường hợp lỗi và đánh đổi. Có thể dùng Kubernetes làm ví dụ minh họa, nhưng kết luận phải diễn đạt được ở mức nguyên lý. Nếu người học chỉ ghi nhớ tên lệnh hoặc tên trường YAML mà chưa giải thích được vấn đề mà chúng giải quyết, mục tiêu kiến thức chung chưa đạt.

### Hướng dẫn chuyên sâu Kubernetes

Kubernetes là một hệ thống điều phối container có mô hình API và các thành phần triển khai cụ thể. Nội dung chuyên sâu Kubernetes trả lời câu hỏi: với nguyên lý đã học, cần tạo hoặc cấu hình đối tượng nào, thành phần nào chịu trách nhiệm và cần quan sát điều gì trong một cluster Kubernetes.

Ví dụ về cách ánh xạ từ nguyên lý chung sang Kubernetes:

| Nguyên lý chung | Cách thể hiện trong Kubernetes | Nội dung chuyên sâu có thể cần học |
|---|---|---|
| Khai báo trạng thái mong muốn | API objects và các controller | Cấu trúc manifest, `spec`, `status`, nhãn và selector |
| Duy trì số workload | Deployment và ReplicaSet | `replicas`, chiến lược cập nhật, rollout và rollback |
| Lập lịch | kube-scheduler | requests/limits, nodeSelector, affinity, taints và tolerations |
| Khám phá dịch vụ | Service và EndpointSlice | ClusterIP, DNS trong cluster, selector và kiểm tra endpoint |
| Lưu trữ bền vững | PersistentVolume, PersistentVolumeClaim và StorageClass | Provisioning, access mode, binding và vòng đời volume |
| Kiểm tra sức khỏe | startup, liveness và readiness probes | Cấu hình probe, ngưỡng thất bại và tác động khi probe không đạt |
| Mở rộng | Horizontal Pod Autoscaler và các cơ chế mở rộng node | Metrics, target, giới hạn bản sao và điều kiện thiếu tài nguyên |
| Phân quyền | Authentication, Authorization và RBAC | User/group/service account, Role, ClusterRole và binding |
| Cập nhật ứng dụng | Deployment rollout và các API liên quan | Theo dõi rollout, kiểm soát gián đoạn và xử lý phiên bản lỗi |

Bảng này là bản đồ ánh xạ, không có nghĩa mọi khái niệm đều tương đương hoàn toàn. Chẳng hạn, một scheduler của nền tảng khác có thể dùng thuật toán hoặc chính sách khác kube-scheduler. Một bài học chung nên trình bày tiêu chí lập lịch; bài Kubernetes mới đi sâu vào cách khai báo `resources`, affinity hay taints và tolerations.

Hướng dẫn Kubernetes nên nêu rõ bối cảnh áp dụng, phiên bản hoặc giả định môi trường khi chúng ảnh hưởng đến kết quả. Khi hướng dẫn thao tác, cần kết nối cấu hình với trạng thái quan sát được: lệnh hoặc manifest tạo ra thay đổi gì, kiểm tra kết quả ở đâu, dấu hiệu nào cho biết cấu hình chưa có hiệu lực và cách khoanh vùng nguyên nhân.

### Hướng dẫn chuyên sâu Helm

Helm là công cụ quản lý gói ứng dụng cho Kubernetes. Helm giúp mô tả, đóng gói, cấu hình và quản lý các lần cài đặt ứng dụng thông qua chart và release. Helm làm việc với API của Kubernetes để tạo hoặc cập nhật tài nguyên theo nội dung chart; các controller của Kubernetes tiếp tục chịu trách nhiệm duy trì trạng thái vận hành của workload.

Vì vậy, Helm và Kubernetes có vai trò liên quan nhưng khác nhau:

- Kubernetes cung cấp API tài nguyên và các cơ chế điều phối, lập lịch, duy trì trạng thái, mạng, lưu trữ và quản lý vòng đời workload.
- Helm cung cấp cách đóng gói và quản lý một tập tài nguyên Kubernetes như một đơn vị phát hành ứng dụng. Helm hỗ trợ cấu hình chart, quản lý release, nâng cấp và quay lui theo lịch sử release.
- Helm không thay thế scheduler, controller manager, kubelet hay cơ chế tự phục hồi của Kubernetes. Một lệnh cài đặt thành công cũng không tự chứng minh ứng dụng đã sẵn sàng phục vụ hoặc đáp ứng yêu cầu vận hành.

Các nội dung chuyên sâu Helm thường bao gồm:

- **Chart:** cấu trúc gói, metadata, thư mục `templates`, tệp giá trị mặc định và các tài nguyên đi kèm.
- **Values và template:** truyền cấu hình theo môi trường, sử dụng giá trị mặc định và ghi đè có kiểm soát; hiểu cách template được kết xuất thành manifest Kubernetes.
- **Release:** phân biệt chart với một lần cài đặt chart; hiểu tên release, revision, trạng thái và lịch sử thay đổi.
- **Cài đặt và nâng cấp:** dùng quy trình cài đặt hoặc nâng cấp phù hợp, kiểm tra manifest được sinh ra và theo dõi trạng thái tài nguyên sau khi Helm gửi yêu cầu tới cluster.
- **Rollback:** hiểu phạm vi quay lui của release và những thay đổi ngoài phạm vi Helm có thể vẫn tồn tại, chẳng hạn dữ liệu đã ghi vào volume hoặc tác động từ hệ thống bên ngoài.
- **Dependency và hook:** quản lý chart phụ thuộc, thứ tự hoặc thời điểm thực thi hook, cùng rủi ro khi hook thất bại hay không có tính lặp an toàn.
- **Quản lý cấu hình và bí mật:** tránh đưa thông tin nhạy cảm trực tiếp vào giá trị mặc định hoặc lưu trữ không an toàn; phối hợp với cơ chế quản lý Secret và quy trình bảo mật của môi trường.

Một bài về Helm cần làm rõ chart là mẫu mô tả, còn release là một lần triển khai chart được quản lý. Cần giải thích giá trị cấu hình cuối cùng được đưa vào manifest như thế nào và cách xác minh tài nguyên thực tế sau khi triển khai. Các lệnh như `helm install`, `helm upgrade`, `helm history` hay `helm rollback` chỉ có ý nghĩa khi người học hiểu tác động và giới hạn của từng thao tác.

## 2. Cách nhận biết một nội dung thuộc lớp nào

Khi biên soạn hoặc học một chủ đề, có thể phân loại bằng bốn câu hỏi:

1. **Nội dung đang giải thích vấn đề hay hướng dẫn thao tác?** Nếu trọng tâm là lý do cần cơ chế, mô hình hoạt động và các đánh đổi, nội dung thuộc kiến thức chung. Nếu trọng tâm là tạo đối tượng, chỉnh manifest, chạy lệnh hoặc cấu hình một cluster, nội dung thuộc hướng dẫn nền tảng.
2. **Kết luận có còn đúng khi thay Kubernetes bằng một nền tảng khác không?** Nếu có, đây thường là nguyên lý chung. Nếu kết luận phụ thuộc vào API, tên tài nguyên, hành vi hoặc phiên bản của Kubernetes, cần gắn rõ phạm vi Kubernetes.
3. **Người học cần biết chi tiết nào để thực hiện được?** Tên tài nguyên, schema, cờ lệnh, đường dẫn tệp, giá trị cấu hình và bước xác minh thường thuộc phần chuyên sâu. Các khái niệm như trạng thái mong muốn, tính sẵn sàng, phân quyền tối thiểu và tính bền vững thuộc phần nền tảng.
4. **Điều gì có thể thay đổi theo phiên bản hoặc môi trường?** Chi tiết có khả năng thay đổi theo phiên bản Kubernetes, chart, driver lưu trữ, CNI hoặc cấu hình cluster cần được ghi rõ như một hướng dẫn cụ thể, kèm điều kiện áp dụng.

Một chủ đề có thể chứa cả hai lớp nếu được tổ chức rõ ràng. Chẳng hạn, bài học về rollout có thể giới thiệu mục tiêu cập nhật workload mà vẫn duy trì khả năng phục vụ, giải thích cách kiểm soát gián đoạn và điều kiện sẵn sàng ở phần chung. Phần Kubernetes sau đó trình bày Deployment, `strategy`, `maxSurge`, `maxUnavailable`, readiness probe và cách theo dõi rollout. Nếu phần Helm được đề cập, nội dung cần giải thích chart tạo ra cấu hình Deployment nào, cách nâng cấp release và vì sao rollback release không đảo ngược mọi tác động bên ngoài cluster.

## 3. Ví dụ phân định qua một tình huống triển khai

Giả sử một dịch vụ web cần chạy ba bản sao, được cập nhật phiên bản mà không làm gián đoạn toàn bộ người dùng và tự phục hồi khi một bản sao gặp lỗi.

**Ở lớp kiến thức chung**, người học xác định yêu cầu ba bản sao là trạng thái mong muốn; bộ điều khiển so sánh số bản sao đang hoạt động với mục tiêu; cơ chế lập lịch tìm nơi chạy bản sao; cơ chế kiểm tra sức khỏe xác định khả năng phục vụ; cơ chế cập nhật thay thế phiên bản theo giới hạn gián đoạn. Người học cũng phân tích tình huống cluster thiếu tài nguyên, probe cấu hình sai hoặc cả ba bản sao cùng đặt trên một nút.

**Ở lớp Kubernetes**, người học tạo Deployment với số `replicas` phù hợp, cấu hình requests/limits, readiness và liveness probe, chọn chiến lược rollout, rồi quan sát trạng thái Pod và tiến trình cập nhật. Khi workload không được lập lịch, cần kiểm tra sự kiện, tài nguyên khả dụng, selector và các ràng buộc node. Khi Pod chạy nhưng Service không chuyển lưu lượng tới Pod, cần kiểm tra readiness, selector và EndpointSlice.

**Ở lớp Helm**, người học đóng gói Deployment và Service trong chart, đưa số bản sao và cấu hình probe thành values, kết xuất manifest để xem trước thay đổi, sau đó cài đặt hoặc nâng cấp release. Sau nâng cấp, cần kiểm tra cả trạng thái release lẫn trạng thái workload trong Kubernetes. Nếu ứng dụng không hoạt động, cần xác định lỗi nằm ở giá trị đầu vào, manifest sinh ra, quá trình tạo tài nguyên hay chính ứng dụng. Rollback chart có thể khôi phục phiên bản manifest trước đó, nhưng không tự hoàn tác dữ liệu hoặc tác động mà ứng dụng đã ghi ra hệ thống bên ngoài.

Ví dụ này cho thấy cùng một tình huống có thể được học qua ba góc nhìn. Kiến thức chung giải thích mục tiêu và cơ chế; Kubernetes cung cấp tài nguyên và hành vi cụ thể; Helm quản lý cách đóng gói và phát hành tập tài nguyên đó.

## 4. Cách tổ chức tài liệu để giữ ranh giới rõ ràng

Khi viết một bài nền tảng, nên đi theo trình tự: vấn đề thực tế, khái niệm, mô hình hoạt động, luồng xử lý, tình huống lỗi, đánh đổi và ví dụ minh họa. Nếu dùng Kubernetes, hãy giới thiệu đây là ví dụ hiện thực hóa nguyên lý và tránh biến tên API thành định nghĩa của khái niệm. Ví dụ, định nghĩa service discovery bằng nhu cầu tìm đích giao tiếp ổn định; sau đó mới minh họa bằng Service và DNS của Kubernetes.

Khi viết hướng dẫn chuyên sâu Kubernetes hoặc Helm, nên xác định rõ điều kiện tiên quyết và phạm vi phiên bản, sau đó trình bày cấu hình hoặc lệnh, giải thích tác động, chỉ ra cách kiểm tra kết quả và mô tả lỗi thường gặp. Không nên giả định người học đã suy ra được cơ chế bên dưới chỉ từ việc chạy lệnh thành công.

Có thể dùng cấu trúc sau để rà soát một bản thảo:

| Thành phần của bài | Bài kiến thức chung | Bài chuyên sâu Kubernetes/Helm |
|---|---|---|
| Mục tiêu | Hiểu vấn đề, nguyên lý và đánh đổi | Thực hiện và vận hành một tác vụ cụ thể |
| Thuật ngữ | Khái niệm độc lập với sản phẩm | Tên API, đối tượng, chart, release và trường cấu hình |
| Mô hình | Sơ đồ thành phần và luồng xử lý khái quát | Quan hệ giữa các tài nguyên và thành phần thực tế |
| Ví dụ | Tình huống minh họa có thể chuyển sang nền tảng khác | Manifest, values, lệnh và đầu ra có điều kiện áp dụng |
| Kiểm tra kết quả | Giải thích dấu hiệu hệ thống đạt mục tiêu | Lệnh, trạng thái, sự kiện và log cần kiểm tra |
| Giới hạn | Đánh đổi mang tính nguyên lý | Giới hạn API, phiên bản, cấu hình cluster và công cụ |

Một bài chuyên sâu tốt vẫn cần nhắc lại ngắn gọn nguyên lý liên quan để người học hiểu mục đích của thao tác. Ngược lại, một bài nền tảng có thể có ví dụ Kubernetes nhưng không nên yêu cầu người học ghi nhớ toàn bộ cú pháp Kubernetes để nắm được kết luận chính.

## 5. Những nhầm lẫn thường gặp

- **Đồng nhất khái niệm với tên tài nguyên:** Pod là một đối tượng cụ thể trong Kubernetes, còn workload là khái niệm rộng mô tả đơn vị công việc cần chạy. Không nên dùng hai từ như thể chúng luôn thay thế được cho nhau.
- **Coi Kubernetes và Helm là hai bộ điều phối tương đương:** Kubernetes điều phối workload; Helm quản lý việc đóng gói và phát hành tài nguyên Kubernetes. Hai công cụ hoạt động ở các lớp khác nhau.
- **Cho rằng cài đặt thành công đồng nghĩa ứng dụng khỏe mạnh:** thao tác tạo release hoặc gửi manifest thành công chưa chứng minh Pod đã sẵn sàng, dịch vụ có thể truy cập hay dữ liệu được bảo toàn.
- **Cho rằng rollback hoàn tác toàn bộ hệ thống:** rollback của Helm chủ yếu điều chỉnh tài nguyên được quản lý theo lịch sử release. Thay đổi dữ liệu, tác động bên ngoài và một số thao tác không thể đảo ngược cần được xử lý riêng.
- **Đưa chi tiết phiên bản vào định nghĩa phổ quát:** tên trường, API, hành vi mặc định và khả năng tích hợp có thể thay đổi. Cần ghi rõ chi tiết nào phụ thuộc phiên bản và môi trường.
- **Chỉ dạy lệnh mà thiếu cách xác minh:** người học cần biết trạng thái kỳ vọng, nguồn quan sát và cách phân biệt lỗi cấu hình với lỗi tài nguyên hoặc lỗi ứng dụng.
- **Trộn quá nhiều mục tiêu trong một bài:** nếu một tài liệu vừa giải thích nguyên lý lập lịch, vừa liệt kê toàn bộ tùy chọn affinity, vừa hướng dẫn phát hành chart, người học khó nhận ra đâu là kiến thức cốt lõi và đâu là thao tác theo công cụ.

## 6. Lộ trình học từ nền tảng đến thao tác

Một lộ trình phù hợp bắt đầu bằng việc hiểu vấn đề điều phối và các nguyên lý chung, sau đó ánh xạ từng nguyên lý sang Kubernetes, cuối cùng sử dụng Helm để chuẩn hóa cách đóng gói và phát hành ứng dụng.

1. **Nắm mô hình chung:** giải thích trạng thái mong muốn, vòng điều khiển, lập lịch, khám phá dịch vụ, lưu trữ, cập nhật, tự phục hồi, mở rộng, phân quyền và quan sát.
2. **Nhận diện cơ chế Kubernetes:** liên hệ các khái niệm với API object, controller, scheduler, kubelet, Service, volume, probe, autoscaler và RBAC.
3. **Thực hành vận hành Kubernetes:** tạo và cập nhật workload, kiểm tra trạng thái, đọc sự kiện và log, chẩn đoán lỗi lập lịch, mạng, lưu trữ và quyền truy cập.
4. **Đóng gói bằng Helm:** xây dựng chart, cấu hình values, xem manifest được kết xuất, quản lý release, nâng cấp và rollback có kiểm soát.
5. **Đánh giá theo mục tiêu:** giải thích được vì sao hệ thống hoạt động hoặc thất bại, chọn đúng lớp công cụ để xử lý và nhận diện giới hạn của tự động hóa.

Sau lộ trình này, người học có thể đọc tài liệu của một nền tảng điều phối khác và nhận ra những vấn đề quen thuộc, đồng thời biết rằng cách hiện thực hóa, tên gọi và giới hạn kỹ thuật có thể khác Kubernetes. Khi làm việc với Kubernetes và Helm, người học cũng hiểu được trách nhiệm của từng thành phần thay vì xem một lệnh triển khai là toàn bộ quy trình vận hành.

## Kết luận

Kiến thức chung cung cấp mô hình tư duy có thể chuyển giao giữa các nền tảng: hệ thống cần đạt trạng thái nào, thành phần nào duy trì trạng thái đó và những đánh đổi nào xuất hiện khi vận hành. Hướng dẫn Kubernetes đi sâu vào API và cơ chế điều phối cụ thể. Hướng dẫn Helm tập trung vào đóng gói, cấu hình và quản lý các lần phát hành tài nguyên Kubernetes. Giữ rõ ba phạm vi này giúp nội dung học tập có trình tự, tránh nhầm vai trò công cụ và giúp người học vận dụng nguyên lý vào môi trường thực tế.
