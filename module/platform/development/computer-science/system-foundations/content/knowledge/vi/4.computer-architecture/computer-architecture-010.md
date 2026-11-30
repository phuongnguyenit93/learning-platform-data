# Ranh giới giữa cơ chế phần cứng và chính sách phần mềm

Một hệ thống máy tính cần vừa có khả năng thực hiện công việc, vừa có quy tắc quyết định công việc nào được thực hiện, vào thời điểm nào và cho đối tượng nào. Phần cứng cung cấp nhiều khả năng thực thi trực tiếp như chuyển chế độ đặc quyền, phát sinh ngắt, dịch địa chỉ và thực hiện thao tác nguyên tử. Hệ điều hành và các phần mềm hệ thống sử dụng những khả năng đó để phân chia CPU, quản lý bộ nhớ, bảo vệ tiến trình và điều phối thiết bị.

Để hiểu kiến trúc máy tính, cần phân biệt hai khái niệm:

- **Cơ chế (mechanism)** trả lời câu hỏi *hệ thống có thể thực hiện một việc bằng cách nào?* Cơ chế cung cấp thao tác, trạng thái, giao diện và các bảo đảm cần thiết để thực hiện việc đó.
- **Chính sách (policy)** trả lời câu hỏi *hệ thống nên chọn việc gì, cho ai và khi nào?* Chính sách đặt ra tiêu chí và đưa ra quyết định sử dụng các cơ chế sẵn có.

Ranh giới này giúp ta nhận biết phần nào là năng lực nền tảng do kiến trúc phần cứng cung cấp, phần nào là lựa chọn có thể thay đổi theo mục tiêu của hệ điều hành, ứng dụng hoặc môi trường triển khai. Ranh giới không phải một đường phân chia tuyệt đối: một số quyết định được tích hợp trong phần cứng, trong khi phần mềm cũng có thể mô phỏng hoặc bổ sung cơ chế.

## 1. Cơ chế và chính sách khác nhau như thế nào?

Hãy xét việc chia sẻ CPU giữa nhiều tiến trình. Bộ xử lý có thể phát sinh ngắt từ bộ định thời, chuyển quyền điều khiển sang mã nhân hệ điều hành và tiếp tục thực thi một ngữ cảnh khác. Đây là những khả năng cơ chế. Hệ điều hành quyết định tiến trình nào được chạy tiếp, tiến trình nào phải chờ và mỗi tiến trình được sử dụng CPU trong bao lâu. Đó là chính sách lập lịch.

Một cơ chế tốt thường có các đặc điểm sau:

- Cung cấp thao tác hoặc giao diện có thể được nhiều chính sách sử dụng.
- Định nghĩa rõ trạng thái và điều kiện thực hiện, chẳng hạn điều kiện phát sinh ngoại lệ hoặc quy tắc truy cập bộ nhớ.
- Bảo đảm một số thuộc tính mà phần mềm có thể dựa vào, chẳng hạn không gian địa chỉ được bảo vệ hoặc thao tác nguyên tử không bị quan sát ở trạng thái dở dang.
- Hạn chế quyền thực hiện những thao tác nguy hiểm vào đúng chế độ hoặc thành phần được phép.

Một chính sách thường có các đặc điểm sau:

- Chọn giữa nhiều hành động hợp lệ mà cơ chế cho phép.
- Phụ thuộc vào mục tiêu và bối cảnh, chẳng hạn độ trễ, thông lượng, công bằng, mức tiêu thụ năng lượng hoặc mức độ ưu tiên.
- Có thể thay đổi mà không cần thay đổi toàn bộ cơ chế nền tảng.
- Có thể sử dụng số liệu quan sát được từ hệ thống để điều chỉnh quyết định.

Ví dụ, bộ định thời phần cứng có thể báo rằng một khoảng thời gian đã trôi qua. Nó không tự quyết định tiến trình nào xứng đáng được chạy tiếp. Bộ định thời cung cấp tín hiệu; bộ lập lịch của hệ điều hành diễn giải tín hiệu đó và áp dụng chính sách.

Có thể ghi nhớ bằng một cặp câu hỏi: **cơ chế xác định những thao tác nào có thể thực hiện và cách thực hiện chúng; chính sách lựa chọn thao tác nào sẽ được sử dụng trong tình huống cụ thể.**

## 2. Ranh giới xuất hiện ở những lớp nào?

Phần cứng và phần mềm phối hợp thông qua các giao diện kiến trúc. Giao diện này thường bao gồm tập lệnh, chế độ đặc quyền, mô hình bộ nhớ, cơ chế ngắt, bộ quản lý bộ nhớ và giao diện thiết bị.

Ở phía phần cứng, cần phân biệt kiến trúc được công bố với cách hiện thực bên trong:

- **Kiến trúc tập lệnh (ISA)** quy định các lệnh, thanh ghi, chế độ thực thi, ngoại lệ và một số bảo đảm mà phần mềm có thể dựa vào.
- **Vi kiến trúc (microarchitecture)** là cách một bộ xử lý cụ thể hiện thực ISA, ví dụ đường ống lệnh, bộ nhớ đệm, bộ dự đoán nhánh và cách thực hiện lệnh nội bộ.
- **Thiết bị và bộ điều khiển** cung cấp thanh ghi, hàng đợi, tín hiệu ngắt, DMA hoặc các giao diện trao đổi dữ liệu.
- **Firmware** khởi tạo phần cứng và có thể tham gia quản lý nguồn, cấu hình thiết bị hoặc cung cấp dịch vụ nền tảng.

Ở phía phần mềm, các lớp thường đảm nhận những vai trò khác nhau:

- **Hệ điều hành** thiết lập không gian địa chỉ, quản lý quyền, lập lịch tiến trình và luồng, phân phối bộ nhớ và điều phối I/O.
- **Trình điều khiển thiết bị** chuyển yêu cầu của hệ điều hành thành thao tác cụ thể trên bộ điều khiển.
- **Hypervisor** sử dụng các cơ chế ảo hóa để phân chia tài nguyên cho máy ảo và áp dụng chính sách giữa các máy ảo.
- **Ứng dụng và runtime** chọn cách sử dụng API, luồng, bộ nhớ đệm và tài nguyên theo mục tiêu riêng.

Sơ đồ dưới đây mô tả một vòng phối hợp phổ biến giữa ứng dụng, nhân hệ điều hành và phần cứng:

~~~mermaid
flowchart TB
    A["Ứng dụng"] -->|"API hoặc system call"| K["Nhân hệ điều hành"]
    K -->|"Thiết lập trạng thái, cấu hình tài nguyên"| H["Cơ chế phần cứng"]
    H -->|"Ngắt, ngoại lệ hoặc hoàn tất I/O"| K
    K -->|"Trả kết quả hoặc lập lịch lại"| A
~~~

Ứng dụng thường không trực tiếp điều khiển các thao tác đặc quyền. Nó yêu cầu dịch vụ thông qua API hoặc system call. Nhân hệ điều hành kiểm tra yêu cầu, quyết định có chấp nhận hay không và sử dụng cơ chế phần cứng phù hợp. Khi phần cứng phát sinh ngắt hoặc ngoại lệ, quyền điều khiển có thể quay lại nhân để xử lý sự kiện.

## 3. Các ví dụ tiêu biểu

| Lĩnh vực | Cơ chế phần cứng cung cấp | Chính sách phần mềm quyết định |
|---|---|---|
| Bảo vệ CPU | Chế độ đặc quyền, lệnh chuyển vào nhân, ngoại lệ và cơ chế kiểm tra quyền | Tiến trình nào được phép gọi dịch vụ, tài nguyên nào được cấp và thao tác nào bị từ chối |
| Lập lịch CPU | Bộ định thời, ngắt, thanh ghi và thao tác lưu/khôi phục trạng thái | Chọn tiến trình hoặc luồng tiếp theo, mức ưu tiên, thời lượng CPU và tiêu chí công bằng |
| Bộ nhớ ảo | MMU, TLB, bảng trang và bit quyền truy cập | Không gian địa chỉ nào được cấp, trang nào được nạp, trang nào bị thu hồi hoặc đưa ra thiết bị lưu trữ |
| Đồng bộ | Lệnh nguyên tử, phép đọc/ghi có thứ tự và các bảo đảm của mô hình bộ nhớ | Dùng mutex, semaphore, spinlock hay cấu trúc không khóa; chọn cách xử lý tranh chấp |
| I/O | Bộ điều khiển, thanh ghi thiết bị, DMA và ngắt | Chọn polling hay interrupt, kích thước hàng đợi, thứ tự yêu cầu và mức ưu tiên I/O |
| Năng lượng | Bộ đếm nhiệt độ, trạng thái nguồn và khả năng điều chỉnh tần số/điện áp | Ưu tiên hiệu năng hay tiết kiệm điện, thời điểm chuyển trạng thái và mức hiệu năng yêu cầu |

### 3.1. Chế độ đặc quyền và bảo vệ hệ thống

Bộ xử lý thường hỗ trợ các mức đặc quyền hoặc chế độ thực thi khác nhau. Một số lệnh chỉ được phép chạy ở chế độ đặc quyền. Khi ứng dụng cần đọc tệp, tạo tiến trình hoặc gửi dữ liệu qua mạng, nó gọi dịch vụ hệ điều hành. Lệnh gọi hệ thống tạo một điểm chuyển quyền điều khiển có kiểm soát để CPU chuyển sang mã nhân.

Cơ chế phần cứng giúp ngăn mã ứng dụng tùy ý thực hiện lệnh đặc quyền. Tuy nhiên, cơ chế đó không tự xác định người dùng nào được đọc một tệp cụ thể. Nhân hệ điều hành phải kiểm tra danh tính, quyền truy cập, chính sách bảo mật và trạng thái của đối tượng trước khi thực hiện yêu cầu.

Vì vậy, phần cứng cung cấp ranh giới thực thi và phương thức chuyển quyền; phần mềm xác định quyền cụ thể trong từng tình huống. Nếu phần mềm cấu hình sai quyền trang hoặc bỏ qua kiểm tra quyền ở cấp hệ điều hành, các cơ chế phần cứng dù hoạt động đúng vẫn không thể tự tạo ra một chính sách truy cập hoàn chỉnh.

### 3.2. Ngắt bộ định thời và chính sách lập lịch

Bộ định thời có thể phát sinh ngắt sau một khoảng thời gian được cấu hình. CPU tạm dừng luồng thực thi hiện tại ở một điểm được kiến trúc cho phép và chuyển đến trình xử lý ngắt. Nhân hệ điều hành có thể dùng sự kiện này để kiểm tra hàng đợi tiến trình và quyết định có cần chuyển ngữ cảnh hay không.

Ví dụ, một hệ thống dùng lập lịch vòng tròn có thể chia CPU thành các lát thời gian. Khi lát thời gian của tiến trình hiện tại kết thúc, hệ điều hành đưa tiến trình đó về cuối hàng đợi sẵn sàng và chọn tiến trình tiếp theo. Một hệ thống khác có thể ưu tiên tiến trình tương tác để giảm thời gian phản hồi.

Cả hai chính sách đều có thể sử dụng cùng cơ chế ngắt bộ định thời và chuyển ngữ cảnh. Điều thay đổi là thuật toán lựa chọn, dữ liệu hệ điều hành theo dõi và mục tiêu mà thuật toán ưu tiên.

~~~text
Khi bộ định thời phát sinh ngắt:
    lưu trạng thái cần thiết của luồng hiện tại
    cập nhật thông tin thời gian và trạng thái tiến trình
    nếu cần lập lịch lại:
        chọn luồng tiếp theo theo chính sách lập lịch
        khôi phục trạng thái của luồng được chọn
    tiếp tục thực thi
~~~

Các thao tác lưu và khôi phục trạng thái phụ thuộc vào kiến trúc CPU và cách nhân hệ điều hành triển khai. Dòng chọn luồng tiếp theo thể hiện quyết định chính sách. Trong thực tế, một số bước được tối ưu hoặc kết hợp với nhau, nhưng sự phân biệt về trách nhiệm vẫn hữu ích khi phân tích hệ thống.

### 3.3. MMU và chính sách quản lý bộ nhớ

Bộ quản lý bộ nhớ (MMU) hỗ trợ dịch địa chỉ ảo thành địa chỉ vật lý và kiểm tra quyền truy cập. TLB lưu các kết quả dịch gần đây để giảm chi phí tra cứu bảng trang. Khi một địa chỉ không có ánh xạ phù hợp hoặc vi phạm quyền, CPU có thể phát sinh page fault hoặc ngoại lệ tương ứng.

Hệ điều hành xây dựng và cập nhật bảng trang, quyết định vùng địa chỉ nào thuộc về tiến trình, trang nào được đưa vào RAM và trang nào có thể bị thu hồi. Khi RAM chịu áp lực, hệ điều hành có thể chọn trang ít được sử dụng để đưa ra thiết bị lưu trữ hoặc giải phóng theo một chính sách khác.

MMU thực hiện dịch địa chỉ và kiểm tra các quyền được mã hóa trong cấu trúc mà phần mềm thiết lập. MMU không tự hiểu trang nào chứa dữ liệu quan trọng với ứng dụng, trang nào nên được giữ lại lâu hơn hoặc tiến trình nào cần thêm bộ nhớ. Những quyết định đó thuộc về hệ điều hành và có thể phụ thuộc vào tải thực tế.

Ví dụ, cùng một cơ chế bảng trang có thể hỗ trợ nhiều chính sách cấp phát và thu hồi trang. Một hệ thống máy chủ ưu tiên thông lượng có thể đưa ra quyết định khác với thiết bị nhúng có RAM hạn chế và yêu cầu tiêu thụ điện thấp.

### 3.4. Lệnh nguyên tử và chính sách đồng bộ

Các luồng có thể cùng truy cập một biến hoặc cấu trúc dữ liệu. Nếu hai luồng cập nhật đồng thời mà không có đồng bộ phù hợp, kết quả có thể phụ thuộc vào thứ tự xen kẽ của các thao tác.

CPU cung cấp các lệnh nguyên tử như compare-and-swap hoặc các thao tác đọc-sửa-ghi nguyên tử. Kiến trúc cũng quy định các bảo đảm về thứ tự bộ nhớ để phần mềm có thể phối hợp giữa các lõi.

Những lệnh này là cơ chế. Phần mềm quyết định dùng chúng để xây dựng mutex, semaphore, spinlock, bộ đếm nguyên tử hay cấu trúc dữ liệu không khóa. Phần mềm cũng quyết định chiến lược khi tranh chấp xảy ra: chờ bận, đưa luồng vào trạng thái ngủ, thử lại hay chuyển sang hàng đợi công bằng.

Một lệnh nguyên tử đúng không tự làm cho thuật toán đồng bộ trở nên đúng. Lập trình viên vẫn phải xác định vùng dữ liệu được bảo vệ, quan hệ thứ tự cần thiết và cách tránh deadlock hoặc starvation.

### 3.5. DMA, ngắt và chính sách I/O

DMA cho phép bộ điều khiển thiết bị trao đổi dữ liệu với bộ nhớ mà CPU không phải trực tiếp sao chép từng byte. Khi hoàn thành một yêu cầu, thiết bị có thể phát sinh ngắt để báo cho CPU. IOMMU có thể kiểm soát những vùng bộ nhớ mà thiết bị được phép truy cập thông qua DMA.

Các cơ chế này giúp giảm tải CPU và tăng hiệu quả I/O. Trình điều khiển và hệ điều hành vẫn phải quyết định cách gửi yêu cầu, cách quản lý bộ đệm, kích thước hàng đợi, thứ tự xử lý và cách phân bổ băng thông giữa các ứng dụng. Với một số thiết bị, phần mềm có thể chọn polling để giảm độ trễ trong tải cao; với tải khác, interrupt giúp tránh lãng phí CPU khi thiết bị ít hoạt động.

Như vậy, DMA và ngắt là phương tiện thực hiện trao đổi dữ liệu; chính sách I/O quyết định cách hệ thống sử dụng phương tiện đó.

## 4. Ranh giới không phải lúc nào cũng tuyệt đối

Không nên hiểu rằng phần cứng chỉ thực hiện cơ chế còn phần mềm luôn nắm giữ mọi chính sách. Nhiều thiết kế tích hợp cả quyết định lựa chọn vào phần cứng để đạt hiệu năng hoặc đáp ứng giới hạn thời gian.

Ví dụ:

- Bộ nhớ đệm CPU có thể tự chọn dòng dữ liệu cần thay thế bằng một thuật toán như pseudo-LRU. Đây là một chính sách được thực hiện bên trong phần cứng.
- Bộ dự đoán nhánh lựa chọn hướng dự đoán dựa trên lịch sử thực thi. Quy tắc dự đoán là chính sách vi kiến trúc; phần cứng thực hiện quy tắc đó.
- Bộ điều khiển bộ nhớ hoặc bus có thể quyết định thứ tự phục vụ các yêu cầu đang chờ.
- Phần cứng quản lý năng lượng có thể tự giảm tần số khi nhiệt độ vượt ngưỡng, theo các giới hạn do firmware hoặc hệ điều hành cấu hình.

Ở chiều ngược lại, phần mềm có thể cung cấp cơ chế khi phần cứng không có hỗ trợ trực tiếp. Hệ điều hành có thể mô phỏng một tính năng, hypervisor có thể mô phỏng thiết bị cho máy ảo, hoặc runtime có thể triển khai bộ lập lịch luồng ở cấp người dùng. Cơ chế phần mềm thường có chi phí và giới hạn khác với cơ chế phần cứng, nhưng vẫn có thể cung cấp giao diện tương tự cho lớp phía trên.

Firmware, hypervisor và hệ điều hành cũng có thể cùng tham gia một quyết định. Chẳng hạn, phần cứng công bố các trạng thái nguồn có thể hỗ trợ; firmware mô tả giới hạn nền tảng; hệ điều hành chọn trạng thái phù hợp với tải và yêu cầu phản hồi. Do đó, khi phân tích một tính năng, cần xác định chính xác thành phần nào cung cấp thao tác, thành phần nào đưa ra quyết định và thành phần nào thực thi quyết định đó.

## 5. Vì sao cần tách cơ chế khỏi chính sách?

Tách cơ chế và chính sách giúp hệ thống thích nghi với nhiều môi trường sử dụng. Một cơ chế ngắt và chuyển ngữ cảnh có thể phục vụ hệ điều hành máy chủ, máy tính cá nhân hoặc thiết bị nhúng, dù mỗi hệ thống áp dụng chính sách lập lịch khác nhau.

Việc tách này đem lại một số lợi ích:

- **Linh hoạt:** có thể thay đổi thuật toán lập lịch, cấp phát bộ nhớ hoặc điều phối I/O mà không cần thay đổi toàn bộ phần cứng.
- **Tái sử dụng:** cùng một cơ chế có thể hỗ trợ nhiều chính sách và nhiều loại ứng dụng.
- **Dễ kiểm soát:** cơ chế bảo vệ được định nghĩa ở tầng kiến trúc, còn chính sách có thể được kiểm tra và điều chỉnh ở tầng phần mềm.
- **Dễ tiến hóa:** hệ điều hành có thể cập nhật cách phân phối tài nguyên khi tải và mục tiêu vận hành thay đổi.
- **Phân chia trách nhiệm:** nhà thiết kế phần cứng tập trung vào thao tác và bảo đảm nền tảng; nhà phát triển phần mềm tập trung vào lựa chọn phù hợp với workload.

Tuy nhiên, sự phân chia cũng tạo ra chi phí phối hợp. Mỗi lần chuyển từ ứng dụng vào nhân, xử lý ngắt hoặc cập nhật trạng thái phần cứng đều có thể phát sinh độ trễ. Nếu cơ chế cung cấp quá ít thông tin hoặc không đủ thao tác, phần mềm phải làm thêm nhiều việc. Nếu phần cứng tích hợp quá nhiều chính sách cố định, hệ thống có thể khó thích nghi với workload mới.

Thiết kế kiến trúc vì thế cần cân bằng giữa khả năng cấu hình, hiệu năng, mức tiêu thụ năng lượng, độ phức tạp và khả năng bảo vệ. Một cơ chế nên cung cấp đủ năng lực để nhiều chính sách hữu ích có thể được triển khai, đồng thời giữ các bảo đảm cần thiết ở nơi có thể thực thi đáng tin cậy.

## 6. Cách phân tích một tính năng trong hệ thống

Khi gặp một tính năng như lập lịch, quản lý bộ nhớ, bảo vệ thiết bị hoặc đồng bộ, có thể phân tích theo các câu hỏi sau:

1. **Thao tác nền tảng là gì?** Xác định lệnh CPU, thanh ghi, bộ định thời, ngắt, bộ điều khiển hoặc giao diện kiến trúc liên quan.
2. **Ai đưa ra quyết định?** Xác định phần cứng, firmware, hypervisor, nhân hệ điều hành, trình điều khiển hay ứng dụng chọn hành động.
3. **Ai thực thi quyết định?** Thành phần đưa ra quyết định có thể khác thành phần trực tiếp thực hiện thao tác.
4. **Trạng thái được lưu ở đâu?** Trạng thái có thể nằm trong thanh ghi CPU, bảng trang, bộ nhớ nhân, thanh ghi thiết bị hoặc cấu trúc dữ liệu của ứng dụng.
5. **Bảo đảm nào được cung cấp?** Làm rõ quyền truy cập, thứ tự bộ nhớ, tính nguyên tử, thời hạn phản hồi hoặc điều kiện phát sinh lỗi.
6. **Có thể thay đổi chính sách đến mức nào?** Xác định tham số nào cấu hình được, thuật toán nào có thể thay thế và giới hạn nào do phần cứng áp đặt.

Ví dụ, khi phân tích cơ chế bảo vệ bộ nhớ, không nên chỉ nói “MMU bảo vệ bộ nhớ”. Cần chỉ ra MMU kiểm tra quyền dựa trên thông tin nào, hệ điều hành tạo và cập nhật thông tin đó ra sao, lỗi truy cập được chuyển thành ngoại lệ như thế nào và hệ điều hành quyết định xử lý tiến trình vi phạm ra sao. Cách phân tích này làm rõ cả cơ chế lẫn chính sách và mối liên hệ giữa chúng.

## 7. Kết nối với hiệu năng, độ tin cậy và an toàn

Sự phối hợp giữa cơ chế và chính sách ảnh hưởng trực tiếp đến chất lượng hệ thống.

Về **hiệu năng**, cơ chế phần cứng có thể giảm số thao tác mà CPU phải thực hiện, chẳng hạn dùng DMA để chuyển dữ liệu hoặc TLB để tăng tốc dịch địa chỉ. Chính sách phần mềm quyết định cách khai thác các cơ chế đó. Một hàng đợi I/O quá dài có thể tăng thông lượng nhưng làm tăng thời gian chờ; một lát thời gian CPU quá ngắn có thể cải thiện khả năng phản hồi nhưng tăng chi phí chuyển ngữ cảnh.

Về **độ tin cậy**, cơ chế phát hiện lỗi và chuyển quyền điều khiển giúp hệ điều hành phản ứng với sự cố. Chính sách xác định cách phục hồi, ghi log, khởi động lại tiến trình hoặc cô lập thành phần lỗi. Cơ chế phát hiện lỗi chỉ hữu ích khi phần mềm có cách xử lý trạng thái lỗi phù hợp.

Về **an toàn và bảo mật**, cơ chế đặc quyền, phân trang và IOMMU tạo ra ranh giới thực thi hoặc truy cập. Chính sách phần mềm gắn ranh giới đó với danh tính, quyền và mục tiêu bảo vệ. Nếu chính sách cấp quyền quá rộng hoặc cấu hình sai, cơ chế có thể vẫn vận hành chính xác nhưng kết quả tổng thể không an toàn.

Vì vậy, khi đánh giá một thiết kế máy tính, cần xem xét đồng thời năng lực mà phần cứng cung cấp, quyết định mà phần mềm đưa ra và cách hai phía phối hợp trong các tình huống bình thường lẫn khi có lỗi.

## Kết luận

Cơ chế phần cứng tạo ra các thao tác và bảo đảm nền tảng để hệ thống máy tính thực thi, bảo vệ và phối hợp tài nguyên. Chính sách phần mềm lựa chọn cách sử dụng những khả năng đó theo mục tiêu cụ thể như công bằng, hiệu năng, độ trễ, năng lượng và an toàn. Hai phần gắn bó chặt chẽ: chính sách chỉ có thể hoạt động trong giới hạn cơ chế cho phép, còn giá trị của cơ chế phụ thuộc vào cách hệ thống cấu hình và sử dụng nó.

Khi đọc một sơ đồ kiến trúc hoặc phân tích một tính năng hệ thống, hãy xác định thao tác nào được phần cứng hỗ trợ, quyết định nào do phần mềm hoặc firmware đưa ra, và bảo đảm nào được duy trì qua giao diện giữa chúng. Đó là cách nhận diện đúng ranh giới giữa cơ chế và chính sách trong kiến trúc máy tính.
