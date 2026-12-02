# Hội tụ từ trạng thái thực tế đến trạng thái mong muốn

Infrastructure as Code (IaC) giúp nhóm mô tả trạng thái hạ tầng cần có và dùng công cụ để tạo hoặc điều chỉnh tài nguyên theo mô tả đó. Tuy nhiên, hạ tầng không đứng yên sau khi một lần triển khai hoàn tất. Người vận hành có thể thay đổi tài nguyên trực tiếp, một dịch vụ có thể tự điều chỉnh số bản sao, thao tác triển khai có thể thất bại giữa chừng hoặc nền tảng có thể thay đổi một số giá trị theo thời gian.

Vì vậy, quản lý hạ tầng cần một cơ chế đưa hệ thống trở lại trạng thái đã thống nhất. Quá trình này gọi là **convergence (hội tụ)**: quan sát trạng thái hiện tại, xác định khác biệt so với trạng thái mong muốn, thực hiện điều chỉnh phù hợp rồi kiểm tra lại kết quả. Khi được thiết kế tốt, quá trình lặp lại sẽ giảm sai lệch và đưa hệ thống đến trạng thái ổn định.

## 1. Trạng thái mong muốn và trạng thái thực tế

Để hiểu hội tụ, trước hết cần phân biệt hai trạng thái.

**Trạng thái mong muốn (desired state)** là cấu hình mà nhóm đã quyết định hệ thống cần có. Nó thường được thể hiện trong mã IaC, biến đầu vào, chính sách và các tham số triển khai. Ví dụ, một dịch vụ web cần ba bản sao, đặt trong mạng riêng, chỉ nhận lưu lượng HTTPS từ bộ cân bằng tải và sử dụng một phiên bản image đã xác định.

**Trạng thái thực tế (actual state)** là những gì đang tồn tại trên nền tảng tại thời điểm quan sát. Hệ thống có thể đang chạy hai bản sao vì một máy chủ bị lỗi, một rule mạng có thể đã được sửa trực tiếp hoặc một máy ảo có thể đang dùng image khác với cấu hình mong muốn.

Hai trạng thái có thể khác nhau vì nhiều lý do:

- Người vận hành chỉnh sửa tài nguyên bằng giao diện quản trị hoặc CLI.
- Một pipeline khác thay đổi cùng tài nguyên.
- Tài nguyên bị xóa, lỗi hoặc được tạo ngoài quy trình IaC.
- Một thao tác apply dừng giữa chừng.
- Dịch vụ tự động mở rộng hoặc thu hẹp tài nguyên.
- Một thay đổi trong mã đã được commit nhưng chưa triển khai.
- Nền tảng tự sinh giá trị như IP động, trạng thái hoặc metadata.

Mục tiêu của hội tụ là xử lý những khác biệt có ý nghĩa để actual state tiến gần desired state. Không phải mọi giá trị quan sát được đều phải giống hệt mã cấu hình: có thuộc tính do nền tảng sinh ra, giá trị động hoặc thuộc tính được chủ động giao cho hệ thống khác quản lý.

## 2. State của công cụ IaC nằm ở đâu trong mô hình?

Ngoài desired state và actual state, nhiều công cụ IaC còn duy trì **state** riêng. State là dữ liệu công cụ dùng để theo dõi resource mà nó quản lý, liên kết địa chỉ logic trong mã với định danh trên nền tảng và lưu những thuộc tính cần cho các lần lập kế hoạch tiếp theo.

Ba khái niệm này có vai trò khác nhau:

| Khái niệm | Nội dung | Câu hỏi cần trả lời |
|---|---|---|
| Desired state | Cấu hình và kết quả mà nhóm yêu cầu | Ta muốn hệ thống có gì? |
| Actual state | Tài nguyên và thuộc tính đang tồn tại trên nền tảng | Hiện hệ thống có gì? |
| IaC state | Thông tin công cụ đang ghi nhận về các resource được quản lý | Công cụ đang theo dõi những đối tượng nào? |

State không phải bản sao đầy đủ, cập nhật tức thời của nền tảng. Nó có thể cũ nếu tài nguyên thay đổi bên ngoài công cụ. Khi lập kế hoạch, công cụ có thể truy vấn provider để làm mới thông tin quan sát được rồi so sánh với cấu hình. Cách thức và phạm vi làm mới phụ thuộc công cụ, provider và tùy chọn sử dụng.

Ví dụ:

- Mã IaC khai báo ba máy chủ.
- State ghi nhận ba máy chủ cùng các ID tương ứng.
- Trên cloud, một máy chủ đã bị xóa thủ công.

Nếu chỉ nhìn mã và state, nhóm có thể nghĩ rằng cả ba máy vẫn tồn tại. Khi quan sát actual state, công cụ phát hiện một máy đã mất và có thể đề xuất tạo lại. Nếu state bị mất hoặc sai liên kết, công cụ cũng có thể không nhận ra tài nguyên hiện có thuộc về cấu hình nào. Trường hợp đó cần khôi phục hoặc đồng bộ state theo cơ chế được hỗ trợ, không nên chạy tạo mới một cách mù quáng.

## 3. Hội tụ là một vòng lặp phản hồi

Hội tụ có thể được mô tả như một vòng lặp điều khiển. Công cụ hoặc người vận hành quan sát hệ thống, so sánh với mục tiêu, quyết định hành động, thực hiện rồi quan sát lại.

~~~mermaid
flowchart TD
    A["Khai báo trạng thái mong muốn"] --> B["Quan sát trạng thái thực tế"]
    B --> C["So sánh và phát hiện sai lệch"]
    C --> D{"Có khác biệt cần xử lý?"}
    D -- "Không" --> E["Xác nhận trạng thái ổn định"]
    E --> B
    D -- "Có" --> F["Tính toán kế hoạch điều chỉnh"]
    F --> G["Rà soát rủi ro và phạm vi"]
    G --> H["Thực hiện thay đổi"]
    H --> I["Kiểm tra kết quả"]
    I --> B
~~~

Vòng lặp có thể được hiểu qua sáu bước:

1. **Khai báo mục tiêu:** xác định số lượng, thuộc tính, quan hệ và chính sách mong muốn.
2. **Quan sát:** lấy thông tin từ nền tảng và state mà công cụ đang quản lý.
3. **So sánh:** xác định phần nào đã đúng, phần nào thiếu, thừa hoặc sai giá trị.
4. **Lập kế hoạch:** quyết định cần tạo, cập nhật, thay thế hay xóa resource nào.
5. **Thực hiện:** áp dụng thay đổi theo quyền hạn và quy trình được phép.
6. **Xác minh:** quan sát lại để biết hệ thống đã đạt mục tiêu hay còn sai lệch.

Một lần apply thành công chưa đủ chứng minh hệ thống đã hội tụ. Provider có thể báo tạo resource thành công nhưng ứng dụng chưa sẵn sàng; một phụ thuộc có thể chưa hoạt động; hoặc một hệ thống khác có thể lập tức thay đổi thuộc tính vừa được cập nhật. Cần xác minh ở mức phù hợp với mục tiêu, từ thuộc tính resource đến health check và tín hiệu vận hành.

## 4. Khác biệt giữa hội tụ và tính lũy đẳng

Hai khái niệm này liên quan chặt chẽ nhưng không giống nhau.

**Idempotence (tính lũy đẳng)** mô tả hành vi của một thao tác: thực hiện thao tác nhiều lần trong cùng điều kiện sẽ cho kết quả tương đương với thực hiện một lần. Ví dụ, thao tác bảo đảm một rule mạng có mặt với cấu hình xác định sẽ không tạo thêm nhiều rule trùng lặp mỗi lần chạy.

**Convergence (tính hội tụ)** mô tả quá trình hệ thống tiến về trạng thái mong muốn. Công cụ quan sát sai lệch, điều chỉnh rồi lặp lại cho đến khi đạt điều kiện ổn định hoặc dừng vì một giới hạn hay lỗi.

Một thao tác idempotent giúp vòng lặp hội tụ an toàn hơn, nhưng không tự bảo đảm hệ thống sẽ hội tụ. Nếu một nhóm khác liên tục thay đổi cùng thuộc tính theo hướng ngược lại, hệ thống có thể dao động. Nếu thao tác không thể hoàn tất do thiếu quyền hoặc thiếu quota, vòng lặp sẽ không đạt mục tiêu. Ngược lại, một quy trình có thể hội tụ sau một số bước dù từng bước riêng lẻ không hoàn toàn lũy đẳng, miễn là có kiểm soát trạng thái, tác dụng phụ và cơ chế phục hồi.

Ví dụ về thao tác không lũy đẳng:

~~~text
Mỗi lần chạy:
    tạo thêm một firewall rule mới
~~~

Nếu chạy năm lần, hệ thống có thể có năm rule trùng lặp.

Ví dụ về thao tác hướng tới lũy đẳng:

~~~text
Mỗi lần chạy:
    tìm rule có định danh mong muốn
    nếu chưa có thì tạo
    nếu đã có nhưng sai cấu hình thì cập nhật
    nếu đã đúng thì không thay đổi
~~~

Khi thao tác thứ hai được thực hiện nhiều lần trong cùng điều kiện, kết quả vẫn là một rule đúng cấu hình.

## 5. Trạng thái ổn định và điểm hội tụ

Có thể xem hệ thống đã hội tụ khi các thuộc tính thuộc phạm vi quản lý khớp với desired state theo những quy tắc so sánh đã định nghĩa và không còn hành động điều chỉnh cần thiết.

Trong thực tế, không phải tất cả thuộc tính đều phải bằng nhau theo từng byte. Một số giá trị được chuẩn hóa hoặc sinh động, chẳng hạn thời điểm tạo, ID do cloud cấp, trạng thái sức khỏe thay đổi theo thời gian hoặc số lượng bản sao do autoscaler điều khiển.

Do đó, nhóm cần xác định:

- Thuộc tính nào là nguồn sự thật do IaC quản lý?
- Thuộc tính nào chỉ quan sát, không được ghi đè?
- Giá trị nào được phép thay đổi trong một khoảng hoặc theo chính sách?
- Điều kiện nào được coi là trạng thái đạt yêu cầu?
- Cần kiểm tra ở mức tài nguyên, dịch vụ hay toàn bộ ứng dụng?

Ví dụ, cấu hình mong muốn yêu cầu ba máy chủ ứng dụng. Nếu autoscaler được giao quyền quản lý số lượng máy theo tải, việc số lượng tạm thời là bốn có thể là trạng thái hợp lệ theo chính sách mở rộng. Nếu IaC đồng thời cố ép số lượng về ba trong mỗi lần chạy, hai bộ điều khiển có thể liên tục ghi đè nhau. Cần xác định rõ một nguồn quản lý số lượng hoặc định nghĩa chính sách phối hợp.

## 6. Các nguyên nhân khiến hệ thống không hội tụ

Một vòng lặp điều chỉnh có thể không đạt được trạng thái mong muốn. Những nguyên nhân thường gặp gồm:

### Nhiều nguồn cùng quản lý một thuộc tính

IaC đặt số bản sao là ba, trong khi autoscaler tăng lên năm. Nếu lần chạy IaC tiếp theo lại giảm xuống ba, autoscaler có thể tăng lên năm ở vòng sau. Hệ thống liên tục thay đổi và không có trạng thái ổn định.

Cách xử lý là xác định quyền sở hữu cho từng thuộc tính. Nếu autoscaler quản lý số lượng, IaC có thể quản lý cấu hình autoscaler, giới hạn min/max và chính sách thay vì áp đặt số lượng đang chạy.

### Thiếu quyền hoặc thiếu quota

Công cụ có thể phát hiện cần tạo thêm máy chủ nhưng tài khoản không có quyền hoặc vùng triển khai đã hết quota. Kế hoạch có thể đúng, nhưng hành động không thể hoàn thành.

Cần phân biệt lỗi do cấu hình, quyền hạn, quota hay dịch vụ nền tảng. Không nên lặp lại apply vô hạn khi nguyên nhân chưa được xử lý.

### Dependency chưa sẵn sàng

Máy chủ mới có thể cần subnet, DNS, secret, database hoặc quyền truy cập. Nếu phụ thuộc chưa tồn tại hoặc chưa sẵn sàng, việc tạo resource có thể thất bại hoặc tạo ra một tài nguyên chưa hoạt động.

Mô hình dependency cần phản ánh cả quan hệ tạo lập và điều kiện sẵn sàng. Việc một API trả về ID không nhất thiết có nghĩa dịch vụ đã sẵn sàng nhận lưu lượng.

### Thao tác có tác dụng phụ

Một lệnh có thể tạo resource mới, gửi thông báo, khởi tạo giao dịch hoặc ghi dữ liệu. Nếu chạy lại sau lỗi, tác dụng phụ có thể lặp lại. Cần thiết kế thao tác có khóa định danh, kiểm tra trước khi tạo hoặc cơ chế xử lý trùng lặp.

### Trạng thái thay đổi trong khi thực hiện

Một người vận hành hoặc pipeline khác có thể thay đổi tài nguyên sau khi plan được tính toán nhưng trước khi apply hoàn tất. Kế hoạch khi đó không còn phản ánh đầy đủ actual state. Với thay đổi quan trọng, cần giới hạn khoảng thời gian giữa plan và apply, khóa state dùng chung và tính toán lại nếu có thay đổi đồng thời.

### Giá trị động hoặc phụ thuộc bên ngoài

Một cấu hình có thể tham chiếu image tag thay đổi, gói phần mềm mới nhất hoặc một endpoint động. Hai lần chạy có cùng mã nhưng có thể cho kết quả khác nhau. Khóa phiên bản và kiểm soát đầu vào giúp quá trình lặp lại có thể dự đoán hơn.

## 7. Drift detection và cách xử lý sai lệch

Drift là khác biệt giữa cấu hình được chấp nhận và hạ tầng đang tồn tại. Phát hiện drift là một phần của vòng lặp hội tụ, nhưng phát hiện không đồng nghĩa với tự động sửa.

Ví dụ, một người vận hành mở cổng SSH từ Internet để xử lý sự cố. Mã IaC chỉ cho phép truy cập SSH qua mạng quản trị. Khi kiểm tra drift, công cụ phát hiện rule thực tế rộng hơn cấu hình mong muốn.

Trước khi sửa, nhóm cần xác định thay đổi ngoài mã có chủ đích hay không:

1. **Sai lệch ngoài ý muốn:** khôi phục hạ tầng về cấu hình đã được phê duyệt sau khi xác minh tác động.
2. **Thay đổi vận hành hợp lệ:** cập nhật mã hoặc chính sách để phản ánh quyết định mới, rồi lập kế hoạch áp dụng.
3. **Thay đổi khẩn cấp chưa được đánh giá:** giữ lại bằng chứng, xác minh với người sở hữu và xử lý theo quy trình break-glass trước khi đồng bộ.

Không nên mặc định mọi drift đều phải bị ghi đè ngay. Một thay đổi có thể là biện pháp ứng phó sự cố, trong khi việc tự động hoàn nguyên có thể làm mất khả năng truy cập hoặc gây gián đoạn. Quy trình hội tụ cần kết hợp phát hiện, đánh giá và quyền phê duyệt phù hợp với mức độ ảnh hưởng.

## 8. Hội tụ trong công cụ IaC và hệ thống điều khiển liên tục

Các công cụ IaC không nhất thiết vận hành theo cùng một kiểu vòng lặp.

Với công cụ như Terraform, người vận hành hoặc pipeline thường chạy một chu trình có chủ đích: đọc cấu hình, quan sát tài nguyên, tạo plan, rà soát rồi apply. Sau khi apply, nhóm có thể chạy lại plan hoặc thiết lập kiểm tra định kỳ để phát hiện drift. Đây là vòng lặp do người vận hành hoặc pipeline khởi tạo.

Với các hệ thống điều khiển liên tục như Kubernetes controllers, một controller thường lặp lại việc đọc desired state từ API, quan sát actual state và thực hiện hành động để đưa đối tượng về gần mục tiêu. Controller có thể tiếp tục hoạt động khi tài nguyên bị xóa hoặc thay đổi ngoài hệ thống.

Ví dụ, một Deployment khai báo ba replica. Nếu một Pod bị lỗi và biến mất, controller quan sát số Pod sẵn sàng thấp hơn mong muốn rồi tạo Pod thay thế. Khi Pod mới sẵn sàng, trạng thái thực tế tiến gần desired state.

| Đặc điểm | Vòng lặp IaC theo lần chạy | Controller liên tục |
|---|---|---|
| Khi nào quan sát? | Khi người vận hành hoặc pipeline chạy | Lặp lại theo cơ chế điều khiển |
| Cách quyết định thay đổi | Plan được tạo và có thể review trước apply | Controller tự thực hiện trong phạm vi quyền hạn |
| Phê duyệt | Thường có bước review tùy quy trình | Thường dựa trên quyền và policy đã cấu hình |
| Trọng tâm | Quản lý tài nguyên hạ tầng và thay đổi có kiểm soát | Duy trì trạng thái dịch vụ/tài nguyên trong runtime |
| Rủi ro cần quản lý | Plan cũ, thay đổi đồng thời, apply một phần | Dao động, retry liên tục, nhiều controller cùng sở hữu |

Hai mô hình có thể cùng xuất hiện trong một hệ thống. Ví dụ, IaC tạo cluster, mạng và quyền; controller bên trong cluster quản lý số Pod, rollout và phục hồi workload. Cần phân định ranh giới để tránh IaC và controller cùng ghi đè một thuộc tính.

## 9. Xử lý apply thất bại một phần

Một lần thực thi có thể hoàn tất một số thay đổi rồi thất bại ở bước tiếp theo. Ví dụ, mạng và subnet đã được tạo, nhưng tạo máy chủ thất bại do hết quota. Hạ tầng khi đó ở trạng thái trung gian.

Khi gặp lỗi một phần:

1. Giữ lại thông tin lỗi, log và plan đã dùng.
2. Quan sát actual state và state của công cụ sau lần chạy.
3. Xác định thao tác nào đã thành công, thao tác nào chưa chạy và thao tác nào có kết quả không rõ.
4. Kiểm tra resource được tạo một phần có cần giữ lại, sửa hoặc thu hồi không.
5. Xử lý nguyên nhân gốc như quyền, quota, dependency hoặc lỗi cấu hình.
6. Tính toán lại plan dựa trên trạng thái mới nhất.
7. Rà soát lại tác động rồi mới tiếp tục apply.
8. Xác minh cuối cùng rằng resource và dịch vụ đạt điều kiện mong muốn.

Không nên mặc định chạy lại cùng một lệnh sẽ luôn an toàn. Với thao tác lũy đẳng, chạy lại có thể tiếp tục đưa hệ thống về trạng thái mong muốn. Nhưng nếu có tác dụng phụ không lũy đẳng, tạo tài nguyên ngoài state hoặc ghi dữ liệu, cần kiểm tra kỹ trước khi retry.

Nếu state bị sai lệch sau một lần chạy, dùng các cơ chế refresh, import hoặc state management được công cụ hỗ trợ. Không xóa state để che lỗi hoặc ép công cụ tạo lại toàn bộ tài nguyên.

## 10. Ví dụ tổng hợp: đưa môi trường web về trạng thái mong muốn

Giả sử nhóm khai báo môi trường web có:

- Một mạng riêng và hai subnet ứng dụng.
- Ba máy chủ ứng dụng trong nhóm đích của load balancer.
- Chỉ cho phép HTTPS từ load balancer tới máy chủ.
- Một database dùng mạng riêng.
- Image ứng dụng được khóa theo phiên bản phát hành.

Sau một lần triển khai, môi trường chạy ổn định. Vài ngày sau, một người vận hành sửa rule mạng trực tiếp và một máy chủ bị xóa do sự cố nền tảng.

### Quan sát

Công cụ hoặc quy trình kiểm tra lấy thông tin thực tế. Nhóm phát hiện:

- Rule mạng cho phép thêm một nguồn truy cập ngoài cấu hình.
- Nhóm máy chủ chỉ còn hai máy.
- Database và các thành phần khác vẫn hoạt động.

### So sánh và lập kế hoạch

Cấu hình mong muốn vẫn yêu cầu ba máy chủ và rule mạng giới hạn nguồn truy cập. Plan dự kiến tạo máy chủ thay thế và thu hẹp rule. Người vận hành rà soát xem máy mới có đủ dependency, image, secret và quyền truy cập hay không; đồng thời xác minh việc thu hẹp rule không chặn luồng quản trị hợp lệ.

### Thực hiện và xác minh

Sau khi plan được chấp thuận, nhóm apply thay đổi. Máy chủ mới được tạo và đưa vào nhóm đích sau khi health check thành công. Rule mạng được cập nhật. Nhóm kiểm tra lại số máy, nguồn truy cập, kết nối database, log và trạng thái ứng dụng.

### Lặp lại

Một lần kiểm tra tiếp theo không còn phát hiện hành động thay đổi cần thiết. Khi đó, các thuộc tính thuộc phạm vi quản lý đã hội tụ. Nếu có drift mới, vòng lặp bắt đầu lại sau khi xác định nguyên nhân và quyền xử lý.

Ví dụ cho thấy hội tụ không chỉ là chạy apply. Nó gồm quan sát, hiểu sai lệch, chọn hành động đúng, kiểm tra tác động và xác nhận kết quả.

## 11. Thiết kế quy trình hội tụ an toàn

Để vòng lặp hội tụ đáng tin cậy, nhóm nên áp dụng các nguyên tắc sau:

- **Một nguồn sở hữu rõ ràng cho mỗi thuộc tính:** tránh nhiều công cụ cùng điều khiển một giá trị.
- **Mô tả mục tiêu rõ ràng:** chỉ khai báo những thuộc tính nhóm thực sự muốn quản lý.
- **Dùng thao tác có thể lặp lại:** hạn chế hành động tạo trùng lặp hoặc có tác dụng phụ không được kiểm soát.
- **Khóa phiên bản và đầu vào:** cố định module, provider, image và gói phụ thuộc cần thiết.
- **Quan sát trước khi sửa:** phát hiện drift và hiểu nguyên nhân trước khi áp dụng điều chỉnh.
- **Rà soát plan theo mức rủi ro:** đặc biệt chú ý hành động xóa, thay thế, thay đổi quyền và dữ liệu.
- **Quản lý state dùng chung:** kiểm soát quyền truy cập, khóa đồng thời và sao lưu.
- **Giới hạn retry:** đặt số lần thử, thời gian chờ và điều kiện dừng; không lặp vô hạn khi lỗi mang tính cấu hình hoặc quyền.
- **Kiểm tra kết quả ở nhiều lớp:** resource có thể đã tồn tại nhưng ứng dụng chưa sẵn sàng.
- **Ghi nhận lịch sử:** lưu plan, người phê duyệt, phiên bản cấu hình, kết quả và nguyên nhân của thay đổi khẩn cấp.

Một quy trình có thể dùng các ngưỡng hoặc điều kiện dừng để tránh lặp vô hạn. Ví dụ, nếu ba lần liên tiếp không thể tạo máy chủ vì quota, hệ thống cần báo lỗi và chờ xử lý thay vì tiếp tục gửi yêu cầu. Nếu mỗi lần chạy đều phát hiện cùng một drift do hai controller tranh quyền, cần sửa ranh giới sở hữu thay vì tăng tần suất chạy.

## 12. Những hiểu lầm thường gặp

**“Apply thành công nghĩa là đã hội tụ.”** Apply thành công chỉ cho biết các thao tác được báo cáo là hoàn tất. Cần quan sát lại và kiểm tra điều kiện sẵn sàng ở mức phù hợp.

**“State chính là trạng thái thực tế.”** State là dữ liệu công cụ theo dõi; nó có thể chưa phản ánh thay đổi ngoài công cụ hoặc trạng thái mới nhất trên nền tảng.

**“Phát hiện drift thì phải sửa ngay.”** Cần xác định thay đổi có chủ đích, tác động và quyền sở hữu trước khi hoàn nguyên.

**“Chạy lại liên tục sẽ tự sửa mọi lỗi.”** Lặp lại không giải quyết được thiếu quyền, hết quota, dependency sai hoặc xung đột giữa nhiều controller. Retry vô hạn còn có thể làm tăng tải và tạo thêm tác dụng phụ.

**“Idempotence và convergence là một.”** Idempotence là thuộc tính của thao tác; convergence là quá trình đưa hệ thống về trạng thái mục tiêu.

**“Desired state phải cố định mọi giá trị.”** Một số thuộc tính cần được giao cho autoscaler hoặc controller chuyên trách. Desired state cũng có thể mô tả chính sách hoặc giới hạn, thay vì ép giá trị runtime tại một thời điểm.

## 13. Câu hỏi tự kiểm tra

Khi đánh giá một quy trình IaC hoặc một hệ thống tự điều chỉnh, hãy thử trả lời:

- Desired state được khai báo ở đâu và ai có quyền thay đổi?
- Actual state được quan sát từ nguồn nào?
- State của công cụ ghi nhận những resource nào và có thể cũ trong trường hợp nào?
- Những khác biệt nào được xem là drift cần xử lý?
- Vòng lặp quan sát, so sánh, lập kế hoạch, thực hiện và xác minh diễn ra như thế nào?
- Thuộc tính nào có nhiều hơn một công cụ hoặc controller cùng quản lý?
- Thao tác có thể chạy lại an toàn sau khi thất bại một phần không?
- Có dependency hoặc giới hạn quota nào khiến hệ thống không thể hội tụ?
- Điều kiện nào xác nhận hệ thống đã ổn định?
- Khi nào cần dừng tự động sửa và yêu cầu người vận hành đánh giá?

Khi có thể trả lời những câu hỏi này, người học sẽ hiểu vì sao IaC cần theo dõi trạng thái thực tế qua thời gian. Hội tụ là kết quả của một vòng lặp phản hồi có kiểm soát: mô tả mục tiêu, quan sát, đánh giá khác biệt, điều chỉnh và xác minh. Thiết kế tốt giúp hạ tầng duy trì tính nhất quán, phục hồi sau sai lệch và có thể tái tạo theo cấu hình đã được chấp nhận.

