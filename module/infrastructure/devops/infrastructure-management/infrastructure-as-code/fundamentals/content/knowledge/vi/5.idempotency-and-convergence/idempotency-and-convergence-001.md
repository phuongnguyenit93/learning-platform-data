# Tính lũy đẳng (idempotence) trong thao tác hạ tầng

Infrastructure as Code (IaC) thường được chạy nhiều lần: khi tạo môi trường, cập nhật cấu hình, khôi phục sau sự cố hoặc đưa thay đổi qua CI/CD. Một thao tác được thiết kế tốt cần có thể chạy lại mà không tạo ra thay đổi ngoài ý muốn. Tính chất đó được gọi là **tính lũy đẳng (idempotence)**.

Tính lũy đẳng giúp quy trình tự động hóa an toàn hơn khi một lần chạy bị gián đoạn, phản hồi từ API bị mất hoặc pipeline phải thử lại. Tuy nhiên, một thao tác lũy đẳng không tự động bảo đảm toàn bộ hệ thống đạt trạng thái mong muốn. Cần kết hợp tính lũy đẳng với mô tả trạng thái đích, khả năng đọc trạng thái thực tế và cơ chế hội tụ để hệ thống tiến về cấu hình đã khai báo.

## 1. Định nghĩa tính lũy đẳng

Một thao tác là lũy đẳng nếu thực hiện một lần hay nhiều lần liên tiếp trên cùng điều kiện đều cho cùng một kết quả quan sát được. Có thể biểu diễn bằng hàm biến đổi trạng thái \(f\):

\[
f(f(s)) = f(s)
\]

Trong đó:

- \(s\) là trạng thái ban đầu của tài nguyên.
- \(f(s)\) là trạng thái sau khi thực hiện thao tác một lần.
- \(f(f(s))\) là trạng thái sau khi thực hiện lại thao tác trên kết quả lần đầu.

Ví dụ, thao tác “đảm bảo gói Nginx đã được cài đặt” là lũy đẳng nếu:

- Khi Nginx chưa được cài, thao tác cài đặt gói.
- Khi Nginx đã được cài đúng phiên bản mong muốn, thao tác không làm thay đổi trạng thái.
- Chạy lại thao tác không cài thêm một bản sao hoặc tạo thêm cấu hình trùng lặp.

Điểm quan trọng là kết quả cần xét theo trạng thái mà thao tác có trách nhiệm quản lý. Một lệnh có thể ghi thêm dòng log ở mỗi lần chạy nhưng vẫn giữ nguyên cấu hình máy chủ; nếu log cũng nằm trong phạm vi đánh giá thì toàn bộ thao tác đó không hoàn toàn lũy đẳng.

Tính lũy đẳng không yêu cầu thao tác không làm gì. Lần đầu có thể tạo ra thay đổi lớn; những lần sau, khi trạng thái đã đạt yêu cầu, thao tác sẽ không tạo thêm thay đổi tương đương.

## 2. Ví dụ về thao tác lũy đẳng và không lũy đẳng

Hãy xem các thao tác cấu hình máy chủ sau:

| Mục tiêu | Cách thực hiện | Đặc tính khi chạy lặp |
|---|---|---|
| Đảm bảo thư mục tồn tại | Tạo thư mục nếu chưa có | Lũy đẳng nếu lần sau chỉ xác nhận thư mục đã tồn tại |
| Đảm bảo một gói đã cài | Kiểm tra trạng thái gói rồi cài nếu thiếu | Lũy đẳng khi trạng thái phiên bản được xác định |
| Đảm bảo nội dung file bằng cấu hình mong muốn | Ghi nội dung xác định vào file | Lũy đẳng nếu cùng đầu vào tạo cùng nội dung |
| Thêm một dòng vào cuối file mỗi lần chạy | Lệnh append không kiểm tra trước | Không lũy đẳng vì file dài thêm sau mỗi lần |
| Tăng số lượng máy thêm một đơn vị | Gọi thao tác scale up theo mức tăng | Không lũy đẳng vì mỗi lần chạy tiếp tục tăng |
| Đảm bảo số máy bằng ba | Đặt số bản sao mong muốn là ba | Lũy đẳng nếu công cụ áp dụng trạng thái đích và không phát sinh tác dụng phụ |

Ví dụ, lệnh sau thường không lũy đẳng:

~~~bash
echo "nameserver 10.0.0.2" >> /etc/resolv.conf
~~~

Mỗi lần chạy sẽ thêm một dòng mới, kể cả khi nội dung đó đã có. Một cách làm an toàn hơn là quản lý toàn bộ nội dung file hoặc kiểm tra sự tồn tại của dòng trước khi thêm. Trong hệ thống cấu hình, nên dùng module chuyên biệt để quản lý nội dung file nếu công cụ hỗ trợ.

Một ví dụ khác là thao tác tạo tài nguyên với tên mới ngẫu nhiên mỗi lần. Dù mục tiêu ban đầu chỉ là “có một máy chủ”, mỗi lần chạy có thể tạo thêm một máy khác. Thay vào đó, cần xác định danh tính tài nguyên, kiểm tra tài nguyên đã tồn tại và cập nhật hoặc giữ nguyên tài nguyên tương ứng.

## 3. Tính lũy đẳng trong công cụ IaC

### Công cụ khai báo và đối chiếu trạng thái

Các công cụ như Terraform và OpenTofu nhận mô tả trạng thái mong muốn, so sánh với state và thông tin đọc được từ nền tảng, rồi lập kế hoạch thay đổi. Nếu mã nguồn, state và hệ thống đích đã nhất quán, một lần áp dụng tiếp theo thường không cần thay đổi tài nguyên.

Ví dụ, nếu cấu hình khai báo một bucket với các thuộc tính cố định và lần áp dụng trước đã tạo bucket đúng yêu cầu, lần chạy tiếp theo có thể cho kế hoạch không có thay đổi. Nếu người vận hành sửa thủ công một thuộc tính, công cụ có thể phát hiện sai lệch và đề xuất cập nhật để đưa tài nguyên về trạng thái khai báo.

Tính lũy đẳng ở đây phụ thuộc vào:

- Mã nguồn và các đầu vào có ổn định hay không.
- Provider có đọc và ghi trạng thái tài nguyên chính xác hay không.
- State có ánh xạ đúng tài nguyên và được bảo vệ khỏi ghi đè hay không.
- Các thao tác phụ hoặc script bên ngoài có tạo thay đổi lặp hay không.

Không nên hiểu rằng mọi câu lệnh hoặc mọi phần của một dự án Terraform đều tự động lũy đẳng. Ví dụ, provisioner gọi shell script có thể thêm dòng vào file mỗi lần thực thi. Một provider hoặc API cũng có thể có hành vi riêng. Cần đánh giá từng tài nguyên, thuộc tính và tác vụ bên ngoài.

### Công cụ quản lý cấu hình

Các công cụ như Ansible cung cấp module có khả năng mô tả trạng thái mong muốn. Ví dụ, module file có thể đảm bảo thư mục tồn tại và module package có thể đảm bảo một gói được cài đặt. Khi trạng thái đã đạt yêu cầu, module thường báo không có thay đổi.

Ví dụ Ansible:

~~~yaml
- name: Ensure web service is installed and enabled
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx package is present
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx service is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

Hai task trên mô tả trạng thái cần đạt: gói Nginx hiện diện và dịch vụ được bật, đang chạy. Khi máy chủ đã đạt trạng thái đó, chạy playbook lại thường không cần cài lại gói hoặc khởi động lại dịch vụ.

Ngược lại, các task dùng module command hoặc shell không tự có tính lũy đẳng. Người viết phải bổ sung cách kiểm tra trạng thái trước khi chạy; với các module này, thuộc tính creates hoặc removes có thể giúp bỏ qua lệnh khi đường dẫn đã ở trạng thái phù hợp. changed_when dùng để mô tả chính xác khi nào task được xem là đã thay đổi, nhưng chỉ điều chỉnh báo cáo trạng thái chứ không tự ngăn lệnh chạy lặp. Cần tuân theo tài liệu và phiên bản công cụ khi chọn cơ chế kiểm tra.

## 4. Phân biệt lũy đẳng, hội tụ và khả năng lặp lại

Ba khái niệm có liên quan nhưng mô tả các đặc tính khác nhau:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Lũy đẳng (idempotence) | Chạy lại cùng thao tác có tạo thêm thay đổi không? | Đảm bảo thư mục tồn tại; chạy lần hai không tạo thêm thư mục |
| Hội tụ (convergence) | Quá trình có đưa trạng thái thực tế về trạng thái mong muốn không? | Công cụ phát hiện máy chủ thiếu cấu hình và sửa để đạt cấu hình khai báo |
| Khả năng lặp lại (repeatability) | Chạy lại trong cùng điều kiện có cho kết quả nhất quán không? | Cùng mã nguồn, biến và phiên bản provider tạo ra cùng mô hình hạ tầng dự kiến |

Một thao tác lũy đẳng có thể không hội tụ nếu nó luôn giữ một trạng thái sai. Ví dụ, “đảm bảo firewall rule A tồn tại” có thể lũy đẳng, nhưng nếu trạng thái mong muốn thực sự là rule B thì thao tác đó không đưa hệ thống đến mục tiêu.

Ngược lại, một quy trình có thể hội tụ qua nhiều bước nhưng chứa một bước không lũy đẳng. Ví dụ, script triển khai có thể tăng số phiên bản triển khai mỗi lần chạy, dù cuối cùng dịch vụ vẫn được cập nhật. Khi retry, script có thể tạo thêm bản triển khai hoặc tác dụng phụ không cần thiết.

Mục tiêu của IaC là thường xuyên kiểm tra và đưa trạng thái thực tế tiến về trạng thái khai báo. Một mô hình hội tụ tốt cần biết trạng thái hiện tại, trạng thái đích và cách xử lý chênh lệch. Tính lũy đẳng giúp việc chạy lại quá trình đó an toàn và có thể dự đoán hơn.

## 5. Vòng lặp hội tụ trạng thái hạ tầng

Quá trình hội tụ có thể được mô tả như sau:

~~~mermaid
flowchart TD
    A["Mô tả trạng thái mong muốn"] --> B["Đọc trạng thái hiện tại"]
    B --> C["So sánh và xác định sai lệch"]
    C --> D{"Đã đạt trạng thái đích?"}
    D -->|Có| E["Không cần thay đổi"]
    D -->|Chưa| F["Lập kế hoạch sửa đổi"]
    F --> G["Thực thi thao tác"]
    G --> H["Đọc lại trạng thái"]
    H --> C
~~~

Một vòng lặp hội tụ thường gồm:

1. **Khai báo mục tiêu:** xác định tài nguyên và thuộc tính mong muốn trong mã nguồn hoặc cấu hình.
2. **Quan sát trạng thái hiện tại:** đọc thông tin từ state, API nền tảng hoặc máy chủ.
3. **Đánh giá sai lệch:** xác định thuộc tính nào thiếu, thừa hoặc khác với mục tiêu.
4. **Lập kế hoạch:** chọn thao tác cần thực hiện và xem xét tác động đến tài nguyên phụ thuộc.
5. **Thực thi:** áp dụng thay đổi theo thứ tự thích hợp.
6. **Xác minh:** đọc lại trạng thái để biết hệ thống đã tiến gần hoặc đạt mục tiêu hay chưa.
7. **Lặp lại khi cần:** tiếp tục xử lý các sai lệch còn lại theo giới hạn retry và chính sách vận hành.

Không phải lúc nào hệ thống cũng hội tụ ngay sau một lần chạy. Một API có thể xử lý bất đồng bộ; tài nguyên có thể mất thời gian khởi tạo; dịch vụ phụ thuộc có thể tạm thời chưa sẵn sàng. Khi đó, công cụ cần chờ theo điều kiện, đọc lại trạng thái và xử lý lỗi có kiểm soát thay vì gửi lệnh tạo mới liên tục.

## 6. Thiết kế thao tác lũy đẳng

Để thao tác hạ tầng có thể chạy lại an toàn, hãy thiết kế theo hướng xác định trạng thái cần có và kiểm tra trước khi thay đổi.

### Dùng thao tác “đảm bảo trạng thái”

Ưu tiên mô tả mục tiêu như:

- Đảm bảo gói đã cài với phiên bản yêu cầu.
- Đảm bảo thư mục tồn tại với owner và permission xác định.
- Đảm bảo dịch vụ được bật và đang chạy.
- Đảm bảo số lượng replica bằng một giá trị cụ thể.
- Đảm bảo bản ghi DNS có giá trị mong muốn.

Các mục tiêu này thể hiện trạng thái cuối cần đạt. Chúng thường an toàn hơn các chỉ thị tăng/giảm hoặc thêm/xóa một lượng tùy theo mỗi lần gọi.

### Dùng định danh ổn định

Một thao tác tạo tài nguyên cần biết tài nguyên nào đang được quản lý. Hãy dùng tên, khóa nghiệp vụ hoặc ID ổn định trong phạm vi phù hợp; kiểm tra tài nguyên trước khi tạo; và lưu ánh xạ giữa cấu hình với ID thực tế. Tránh sinh tên ngẫu nhiên ở mỗi lần chạy nếu không có chủ đích tạo tài nguyên mới.

### Thay thế nội dung theo trạng thái đích

Khi quản lý file cấu hình, hãy định nghĩa nội dung hoặc các dòng cần có theo cách không tạo bản sao sau mỗi lần chạy. Có thể quản lý toàn bộ file, quản lý block có dấu mốc hoặc dùng module chuyên biệt để bảo đảm một cấu hình chỉ xuất hiện một lần.

### Kiểm soát tác dụng phụ

Các thao tác gửi thông báo, tạo ticket, tăng bộ đếm, phát hành phiên bản hoặc gửi email thường không tự lũy đẳng. Nếu cần retry, hãy sử dụng mã yêu cầu duy nhất, khóa chống trùng (idempotency key), kiểm tra trạng thái đã xử lý hoặc ghi nhận kết quả để tránh thực hiện tác dụng phụ nhiều lần.

### Giới hạn phạm vi thay đổi

Một thao tác nên chỉ quản lý các thuộc tính thuộc trách nhiệm của nó. Ví dụ, module mạng quản lý route và subnet; module ứng dụng quản lý cấu hình dịch vụ. Phạm vi quá rộng có thể làm một lần hội tụ sửa các thuộc tính mà nhóm khác đang sở hữu.

## 7. Retry an toàn và xử lý lỗi giữa chừng

Trong hệ thống phân tán, client có thể gửi yêu cầu đến API nhưng không nhận được phản hồi vì timeout hoặc mất kết nối. Khi đó, client không biết chắc thao tác đã thất bại hay đã thành công nhưng phản hồi bị mất. Gửi lại yêu cầu có thể tạo tác dụng phụ lần thứ hai nếu thao tác không lũy đẳng.

Một quy trình retry an toàn cần:

- Phân loại lỗi có thể thử lại và lỗi cần dừng để xử lý, ví dụ lỗi mạng tạm thời khác với lỗi cấu hình hoặc quyền truy cập.
- Dùng backoff có giới hạn để tránh gửi quá nhiều yêu cầu trong thời gian ngắn.
- Đọc lại trạng thái trước khi quyết định tạo mới hoặc lặp tác vụ.
- Sử dụng idempotency key nếu API hỗ trợ để các yêu cầu lặp được nhận diện là cùng một thao tác logic.
- Ghi nhận mã định danh, đầu vào và kết quả của lần chạy để hỗ trợ điều tra.
- Có giới hạn retry và thông báo rõ khi hệ thống không thể hội tụ.

Ví dụ, một API tạo máy ảo có thể nhận một client token để nhận diện yêu cầu. Nếu client timeout rồi gửi lại cùng yêu cầu với cùng token trong thời hạn API hỗ trợ, nền tảng có thể tránh tạo hai máy ảo cho cùng một thao tác logic. Hành vi cụ thể phụ thuộc API; không nên tự giả định mọi dịch vụ đều hỗ trợ cơ chế này.

HTTP cũng định nghĩa một số phương thức có ngữ nghĩa lũy đẳng theo chuẩn, như PUT và DELETE. Điều đó mô tả hiệu ứng dự kiến trên trạng thái tài nguyên của máy chủ khi gửi cùng yêu cầu nhiều lần; nó không có nghĩa mọi log, thông báo hoặc tác dụng phụ nội bộ của ứng dụng đều chỉ xảy ra một lần. POST thường không được bảo đảm lũy đẳng theo ngữ nghĩa chung, trừ khi API cung cấp cơ chế bổ sung.

## 8. Những nguyên nhân khiến thao tác mất tính lũy đẳng

| Nguyên nhân | Biểu hiện | Hướng xử lý |
|---|---|---|
| Tạo tài nguyên không kiểm tra tồn tại | Mỗi lần chạy tạo thêm đối tượng | Dùng định danh ổn định, truy vấn trước hoặc API đảm bảo duy nhất |
| Thêm nội dung không kiểm tra | File hoặc danh sách có phần tử trùng lặp | Quản lý nội dung đích hoặc kiểm tra trước khi thêm |
| Dùng giá trị ngẫu nhiên hoặc thời gian hiện tại | Mỗi lần chạy tạo cấu hình khác | Chuyển giá trị thành đầu vào ổn định hoặc chỉ tạo một lần có chủ đích |
| Dùng lệnh tăng/giảm tương đối | Số lượng thay đổi sau mỗi lần retry | Đặt giá trị tuyệt đối mong muốn |
| Script có tác dụng phụ bên ngoài | Gửi thông báo hoặc tạo ticket lặp | Dùng khóa chống trùng và lưu trạng thái xử lý |
| Hai tiến trình chạy đồng thời | Cùng kiểm tra chưa tồn tại rồi cùng tạo | Dùng state lock, khóa phân tán hoặc API có tính duy nhất |
| State không đồng bộ với nền tảng | Công cụ hiểu sai tài nguyên hiện có | Đọc lại, refresh hoặc import theo quy trình hỗ trợ |
| Provider/API có hành vi không ổn định | Cùng đầu vào nhưng kết quả khác nhau | Cố định phiên bản, kiểm tra API và xử lý sai lệch có chủ đích |

Một lỗi phổ biến là dùng mẫu “kiểm tra rồi tạo” nhưng không có cơ chế nguyên tử. Hai tiến trình có thể cùng đọc thấy tài nguyên chưa tồn tại và cùng gửi yêu cầu tạo. Việc kiểm tra trước không đủ để bảo đảm duy nhất khi có chạy đồng thời. Cần dùng khóa hoặc ràng buộc duy nhất ở nền tảng nếu có.

## 9. Đánh giá tính lũy đẳng trong quy trình IaC

Có thể đánh giá thao tác bằng các tình huống kiểm thử:

1. **Chạy lần đầu:** bắt đầu từ môi trường chưa có tài nguyên và xác minh thao tác tạo đúng trạng thái mong muốn.
2. **Chạy lần hai:** chạy lại cùng cấu hình khi môi trường đã đúng và kiểm tra không có thay đổi ngoài dự kiến.
3. **Tạo sai lệch có kiểm soát:** thay đổi một thuộc tính ngoài IaC, sau đó kiểm tra công cụ có phát hiện và đưa tài nguyên về mục tiêu theo chính sách không.
4. **Gián đoạn giữa chừng:** mô phỏng timeout hoặc lỗi ở một bước rồi chạy lại để xác minh không tạo trùng hoặc mất dữ liệu.
5. **Chạy đồng thời:** nếu hệ thống cho phép nhiều pipeline, kiểm tra cơ chế khóa và hành vi khi hai lần áp dụng cùng tác động một state.
6. **Kiểm tra tác dụng phụ:** xác minh thông báo, bản ghi, file, ticket hoặc tài nguyên phụ không bị nhân đôi sau retry.

Trong Terraform, lệnh plan sau một lần apply thành công là cách hữu ích để kiểm tra xem cấu hình còn tạo ra thay đổi dự kiến nào hay không. Nếu môi trường ổn định và không có drift, kế hoạch thường không có thay đổi. Kết quả này không chứng minh mọi script hoặc hệ thống bên ngoài là lũy đẳng; cần kiểm thử riêng các tác vụ đó.

Với Ansible, có thể chạy playbook lần đầu rồi chạy lại và quan sát số task báo changed. Một playbook được thiết kế idempotent thường có ít hoặc không có task thay đổi ở lần chạy sau nếu máy chủ không bị can thiệp. Task dùng shell hoặc command cần được xem xét riêng.

## 10. Nguyên tắc vận hành

- Mô tả trạng thái mong muốn bằng giá trị cụ thể và ổn định.
- Ưu tiên thao tác “đảm bảo trạng thái” thay cho thao tác tăng/giảm tương đối.
- Kiểm tra trạng thái hiện tại và dùng định danh ổn định trước khi tạo tài nguyên.
- Thiết kế API, script và job có cơ chế chống lặp khi có tác dụng phụ.
- Quản lý state dùng chung bằng backend, khóa và quyền truy cập phù hợp.
- Xử lý retry theo loại lỗi, có backoff và giới hạn số lần thử.
- Xác minh trạng thái sau thực thi thay vì chỉ dựa vào mã thoát của lệnh.
- Kiểm thử lần chạy thứ hai, lỗi giữa chừng và các lần chạy đồng thời có thể xảy ra.
- Ghi nhận sai lệch và nguồn thay đổi để quyết định cách hội tụ phù hợp.

Tính lũy đẳng làm cho thao tác hạ tầng có thể chạy lại mà không tích lũy thay đổi ngoài ý muốn. Khi kết hợp với mô hình trạng thái mong muốn, khả năng quan sát và vòng lặp hội tụ, IaC có thể xử lý retry, khôi phục và triển khai lặp lại một cách nhất quán hơn.
