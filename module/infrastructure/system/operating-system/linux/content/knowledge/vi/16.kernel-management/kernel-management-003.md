# Phân biệt kernel GA, HWE và các biến thể phù hợp khối lượng công việc

Một máy Ubuntu có thể chạy kernel mang hậu tố `generic` nhưng vẫn đang theo nhánh HWE. Một máy chủ dùng kernel dành cho cloud cũng có thể nhận các lần chuyển nền kernel theo lịch riêng của image. Vì vậy, chỉ nhìn một hậu tố hoặc số phiên bản lớn hơn chưa đủ để chọn kernel.

Bài học này tách ba câu hỏi: kernel được cung cấp theo vòng đời nào, nó được cấu hình/điều chỉnh cho nền tảng nào, và nó có đáp ứng khối lượng công việc của máy hay không. Cách phân biệt đó giúp bạn chọn hướng kiểm tra có căn cứ trước khi cài hoặc chuyển kernel.

## Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Giải thích GA và HWE trong một bản Ubuntu LTS.
- Phân biệt hướng cung cấp kernel với flavor/biến thể theo cấu hình hoặc nền tảng.
- Nhận diện vai trò của generic, lowlatency, real-time, cloud và OEM.
- Đối chiếu kernel đang chạy, gói đã cài và metapackage theo dõi cập nhật.
- Đánh giá phần cứng, driver, vòng đời, độ trễ, thông lượng và yêu cầu vận hành.
- Lập một đề xuất kernel cùng phép kiểm thử và phương án quay lui phù hợp.

Môi trường minh họa là Ubuntu. Phần thực hành chỉ đọc trạng thái, metadata gói và mô phỏng khi được phép; không yêu cầu cài kernel, sửa bootloader, gỡ kernel hay khởi động lại.

Các ký hiệu `K_GA`, `K_HWE`, tên `module-demo` và số đo trong tình huống là dữ liệu giả. Không tải một kernel hoặc driver theo các ký hiệu đó. Với máy thật, tra tài liệu đúng bản Ubuntu, kiến trúc, image và nền tảng tại thời điểm quyết định.

## 1. Đừng xếp mọi tên kernel vào một hàng so sánh duy nhất

GA, HWE, generic và OEM không phải bốn mức “nhanh dần” của cùng một lựa chọn.

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| Bản hệ điều hành | Userspace và nguồn gói thuộc bản Ubuntu nào? | Một bản Ubuntu LTS cụ thể |
| Nhánh cung cấp/vòng đời | Kernel theo nền ban đầu hay nhận nền mới qua enablement? | GA, HWE/rolling theo sản phẩm |
| Flavor/cấu hình | Binary được xây với cấu hình phục vụ mục tiêu gì? | generic, lowlatency, realtime trong các bản có cung cấp |
| Nền tảng/sản phẩm | Có điều chỉnh cho cloud, thiết bị hoặc dự án không? | aws, azure, gcp, raspi, OEM |
| Trạng thái thực tế | Máy đang chạy bản nào và theo metapackage nào? | `uname -r`, dữ liệu dpkg và APT |

Trong nghĩa kỹ thuật hẹp của tài liệu Ubuntu Kernel, các flavor từ cùng một source package khác nhau bởi cấu hình build. Những kernel có source package riêng có thể mang cả patch và điều chỉnh bổ sung. Từ “biến thể” trong bài được dùng rộng hơn để nói các lựa chọn phục vụ nền tảng/khối lượng công việc. [Phân loại kernel Ubuntu](https://ubuntu.com/kernel/docs/reference/ubuntu-kernels/).

Điều cần nhớ là không suy mọi khác biệt chỉ từ hậu tố. Cùng `generic` có thể xuất hiện ở các nhánh nền kernel khác nhau; một kernel cloud có lịch cung cấp không giống quy tắc bạn nhớ cho máy desktop.

### 1.1. Ví dụ tách hai trục

Giả định một bản LTS có:

~~~text
GA, hướng dùng chung  ---> kernel nền A, flavor generic
HWE, hướng dùng chung ---> kernel nền B, flavor generic
HWE, hướng độ trễ     ---> lựa chọn lowlatency nếu bản/kiến trúc có cung cấp
~~~

Sơ đồ chỉ minh họa cách đặt câu hỏi. Nó không cam kết mọi bản LTS hoặc mọi kiến trúc có đủ các ô.

Một câu như “máy đang chạy generic” chưa trả lời máy theo GA hay HWE. Câu “máy theo HWE” cũng chưa nói đầy đủ nó có tối ưu nền tảng, driver hay điều kiện hỗ trợ nào.

## 2. Kernel GA: nền ban đầu, vẫn nhận bảo trì phù hợp

GA là viết tắt của General Availability. Trong ngữ cảnh một Ubuntu LTS, nhánh GA thường giữ nền kernel được phát hành với bản LTS đó, rồi nhận các bản cập nhật do Ubuntu cung cấp trong phạm vi hỗ trợ.

“Giữ nền” không có nghĩa đóng băng mọi dòng mã hoặc giữ nguyên toàn bộ chuỗi phiên bản gói. Ubuntu có thể đưa bản sửa lỗi, bản vá bảo mật và các thay đổi được chấp nhận về nhánh được bảo trì.

Vì vậy, một số major/minor thấp hơn HWE chưa tự chứng minh kernel chưa được vá. Phải kiểm tra phiên bản gói Ubuntu, tình trạng hỗ trợ và bản sửa liên quan, không chỉ so với số upstream mới nhất.

### 2.1. Khi GA có thể phù hợp

- Phần cứng đã hoạt động đầy đủ với nhánh đang được hỗ trợ.
- Ứng dụng/driver đã được kiểm thử trên nền đó.
- Quy trình quản trị muốn giảm các lần chuyển nền kernel trong một chu kỳ triển khai.
- Không có yêu cầu enablement hoặc tính năng kernel mới chưa đáp ứng.

Đây là các điều kiện để cân nhắc, không là quy tắc “server bắt buộc GA”. Máy chủ cũng có thể cần HWE hoặc một kernel theo nền tảng; máy trạm cũng có thể phù hợp GA.

### 2.2. “Ít chuyển nền” khác với “không cần kiểm thử”

Một bản vá trong cùng nhánh vẫn có thể làm thay đổi hành vi quan sát. Gói module ngoài cây có thể cần được build/nạp lại; thiết bị và ứng dụng quan trọng vẫn cần kiểm tra sau cập nhật.

GA cũng không làm một driver bên thứ ba được hỗ trợ vô thời hạn. Nếu nhà cung cấp driver chỉ hỗ trợ một tập kernel cụ thể, đó là ràng buộc cần theo dõi cùng vòng đời Ubuntu.

## 3. Kernel HWE: đưa nền mới vào một LTS

HWE là Hardware Enablement. Nó cho phép một bản Ubuntu LTS nhận kernel nền mới hơn từ các chu kỳ Ubuntu sau, giúp hỗ trợ phần cứng hoặc năng lực hệ thống mới trong khi vẫn dùng bản LTS đó.

HWE là hướng cung cấp được Ubuntu đóng gói, tích hợp và bảo trì theo lịch của bản phát hành. Nó không đồng nghĩa với cài tùy ý kernel upstream mới nhất từ một kho tải xuống.

### 3.1. HWE không nâng toàn bộ bản Ubuntu

Một máy chuyển từ kernel GA sang HWE vẫn có thể giữ cùng bản Ubuntu LTS và nguồn userspace tương ứng. `uname -r` có thể đổi trong khi `/etc/os-release` vẫn mô tả cùng bản hệ điều hành.

Ngược lại, nâng bản Ubuntu là một quy trình khác, có thể đổi cả userspace, nguồn và nhiều gói. Không sửa tên mã nguồn Ubuntu để “lấy HWE”.

HWE có thể đi cùng các thành phần enablement khác tùy bản và image. Tuy nhiên bài này tập trung vào kernel; không coi một gói kernel mới là bằng chứng toàn bộ graphics stack đã được chuyển theo cùng một quy trình.

### 3.2. Rolling nghĩa là cần tiếp tục theo nhánh được cung cấp

Trong chu kỳ HWE, nền kernel có thể chuyển qua các đời kế tiếp. Một nền HWE trung gian có thời gian phục vụ riêng; không nên cài một image phiên bản cụ thể rồi bỏ cơ chế theo dõi và cho rằng nó nhận bảo trì mãi.

Cần giữ metapackage/phương thức cập nhật đúng và tra vòng đời của chính nhánh đang dùng. Các mốc thay đổi, hỗ trợ mở rộng và quyền sử dụng dịch vụ có thể khác theo bản/sản phẩm. [HWE kernels và vòng đời](https://ubuntu.com/kernel/docs/reference/hwe-kernels/).

Không học thuộc một bảng số kernel rồi dùng nó cho mọi thời điểm. Dữ liệu cần tra khi vận hành gồm bản Ubuntu, nhánh, nền hiện tại, gói theo dõi, thời điểm chuyển tiếp và trạng thái hỗ trợ.

### 3.3. HWE không đồng nghĩa thử nghiệm

Các kernel HWE đã phát hành trong kênh hỗ trợ phù hợp không phải bản mainline chẩn đoán. Nhưng nền mới có tập thay đổi rộng hơn một lần vá trên cùng nền; cần kiểm thử thiết bị, driver và tải công việc.

Các lựa chọn mang tên edge hoặc pre-release có mục đích nhận sớm khác với đường đang triển khai thông thường. Không dùng chúng làm mặc định chỉ vì số kernel lớn hơn.

### 3.4. Khi HWE có thể phù hợp

| Nhu cầu | Bằng chứng cần có |
|---|---|
| Phần cứng mới chưa hoạt động đầy đủ | Tài liệu/bug/driver cho thấy nền HWE được hỗ trợ có enablement cần thiết |
| Cần năng lực kernel mới | Tính năng thực sự có trong gói ứng viên và ứng dụng cần dùng nó |
| Image đã theo HWE | Metapackage, chính sách image và đường hỗ trợ hiện tại |
| Chẩn đoán khác biệt hành vi | Phép thử có kiểm soát giữa hai ứng viên được hỗ trợ |

Không hứa “HWE sửa mọi Wi-Fi/GPU” hoặc “HWE luôn nhanh hơn”. Firmware, userspace, phần cứng và cấu hình cũng có vai trò.

### 3.5. Mặc định cài đặt không thay bằng chứng máy

Tài liệu vòng đời Ubuntu mô tả các lựa chọn mặc định theo Desktop, Server, media và một số dự án OEM. Image tùy biến hoặc máy đã nâng nhiều lần có thể khác.

Hãy quan sát metapackage và kernel thực tế. Không suy từ chữ “Desktop” rằng máy chắc chắn đang chạy HWE, hoặc từ chữ “Server” rằng chắc chắn chạy GA. [Vòng đời và enablement stack Ubuntu](https://ubuntu.com/kernel/lifecycle).

## 4. Generic: lựa chọn dùng chung không có nghĩa thiếu năng lực

Generic hướng tới phạm vi desktop/server rộng. Đây thường là ứng viên đầu tiên cần đánh giá khi không có ràng buộc nền tảng hoặc độ trễ chuyên biệt.

Nó không có nghĩa “chỉ dành người mới”, “chạy chậm” hay “không phù hợp máy chủ”. Nhiều tải công việc cần một kernel được hỗ trợ, driver đúng và cấu hình hệ thống hợp lý hơn là một flavor đặc biệt.

### 4.1. Chọn theo nút thắt thật

Một ứng dụng chậm có thể bị giới hạn bởi truy vấn cơ sở dữ liệu, ổ đĩa, mạng, thiếu RAM hoặc cách dùng CPU. Đổi kernel không tự sửa các nguyên nhân đó.

Trước khi đề xuất flavor khác, cần có phép đo:

- Chỉ số nào không đạt?
- Điều kiện tải nào tạo ra vấn đề?
- Có bằng chứng liên quan kernel/scheduling/I/O/driver không?
- Điều kiện nào sẽ được giữ nguyên trong phép so sánh?

Không dùng tên kernel như một nhãn thay cho phân tích nút thắt.

## 5. Lowlatency và real-time: hai khái niệm cần tách

### 5.1. Lowlatency nhắm tới tải nhạy độ trễ

Các cấu hình/lựa chọn lowlatency nhắm tới phản hồi nhanh hơn cho tải như xử lý âm thanh, nơi một lần trễ có thể gây xrun hoặc gián đoạn.

Mục tiêu không chỉ là giảm thời gian hoàn tất một tác vụ dài. Nó có thể liên quan tới preemption, tần suất xử lý và các lựa chọn cấu hình/runtime của kernel.

Cách đóng gói và cấu hình lowlatency có thể thay đổi theo bản Ubuntu. Một số khả năng có thể được tích hợp hoặc điều khiển ở runtime; đừng dùng một bảng cấu hình cũ làm định nghĩa bất biến. Đọc gói, cấu hình và tài liệu đúng release.

### 5.2. Real-time hướng tới tính dự đoán của thời gian đáp ứng

Real-time Ubuntu sử dụng cấu hình/cơ chế PREEMPT_RT để tăng khả năng preemption và giảm độ trễ cần kiểm soát. Nó phục vụ các yêu cầu thời gian chặt hơn, không phải tên đồng nghĩa với “máy nhanh nhất”.

Cài một kernel realtime không tự bảo đảm mọi deadline của toàn hệ thống. Thiết kế ứng dụng, ưu tiên luồng, khóa, IRQ, bộ nhớ, firmware, phần cứng và môi trường ảo hóa đều có thể ảnh hưởng.

Phạm vi phát hành, kiến trúc, nền tảng và điều kiện sử dụng sản phẩm real-time cần được kiểm tra hiện hành. Không giả định gói cho mọi Ubuntu đều có tên hoặc quyền truy cập giống nhau. [Real-time Ubuntu](https://ubuntu.com/real-time/docs/).

### 5.3. Độ trễ khác thông lượng

| Chỉ số | Câu hỏi |
|---|---|
| Thông lượng | Hoàn thành bao nhiêu tác vụ trong một khoảng thời gian? |
| Độ trễ trung bình | Một yêu cầu điển hình mất bao lâu? |
| Độ trễ đuôi/cực đại quan sát | Các lần chậm nhất trong phép đo là bao lâu? |
| Jitter | Thời gian đáp ứng dao động ra sao? |
| Deadline miss | Có bao nhiêu lần không đáp ứng hạn yêu cầu? |

Một cấu hình giảm độ trễ đuôi có thể không tăng thông lượng; có thể có đánh đổi về điện năng hoặc chi phí xử lý. Chọn theo chỉ số bắt buộc của công việc.

Ví dụ, render video offline có thể ưu tiên thời gian hoàn tất. Thu âm trực tiếp lại quan tâm việc không trễ một chu kỳ buffer. Hai công việc cùng dùng âm thanh/video chưa chắc cần cùng lựa chọn kernel.

### 5.4. Đo được một giá trị Max chưa phải chứng minh giới hạn tuyệt đối

Công cụ như cyclictest hỗ trợ đo độ trễ scheduling trong điều kiện đã chọn. Giá trị cực đại quan sát trong một lần chạy không phải chứng minh toán học rằng hệ thống không bao giờ vượt giá trị đó.

Cần ghi tải nền, thời lượng, tham số, phần cứng và yêu cầu ứng dụng. Với bài này, chỉ thiết kế và đọc kết quả giả định; không chạy bài đo ưu tiên real-time trên máy đang làm việc. [Đo maximum latency](https://ubuntu.com/real-time/docs/how-to/measure-maximum-latency/).

## 6. Kernel cho cloud, VM và nền tảng chuyên biệt

### 6.1. Cloud kernel không phải generic chỉ đổi tên

Các kernel như `aws`, `azure` hoặc `gcp` hướng tới nền tảng tương ứng. Chúng có thể khác cấu hình, tập driver, patch hoặc nhịp cung cấp so với kernel dùng chung.

Tên một cloud không làm kernel đó trở thành lựa chọn tốt hơn cho mọi máy ảo. Trên image Ubuntu chính thức của một nền tảng, bắt đầu bằng kernel/metapackage và hướng dẫn được image đó hỗ trợ, rồi kiểm tra nhu cầu thực tế.

Không chuyển máy bare metal sang một kernel cloud chỉ vì mong “tối ưu server”. Cũng không thay cloud kernel của image bằng generic theo thói quen nếu chưa hiểu khả năng thiết bị, dịch vụ nền tảng và đường hỗ trợ.

### 6.2. Rolling và LTS trong cloud cần đọc đúng sản phẩm

Một image cloud có thể theo metapackage rolling, một dòng LTS cụ thể hoặc biến thể phục vụ sản phẩm như FIPS. Các lựa chọn có nền/vòng đời khác nhau.

Một phần tên gói có thể không có chữ `hwe` dù hướng cung cấp dùng mô hình rolling. Vì vậy quy tắc “không thấy hwe trong tên là GA” không đúng cho mọi kernel nền tảng. [Kernel trong Ubuntu cloud images](https://ubuntu.com/cloud/public-cloud/docs/all-clouds-explanation/kernels-on-the-cloud/).

Ghi chính xác loại image, nền tảng, metapackage và tài liệu áp dụng. Không áp ngày chuyển nền của cloud này cho cloud khác nếu tài liệu nêu nhịp khác nhau.

### 6.3. VM dùng chung và phạm vi phần cứng

Một môi trường VM có thể phù hợp một gói/hướng kernel dành cho máy ảo. Điều cần kiểm tra là các thiết bị ảo, driver lưu trữ/mạng và chức năng cần thiết trong image đó.

Không suy rằng mọi VM đều dùng được cùng một flavor tối giản. Một VM có passthrough thiết bị hoặc yêu cầu đặc biệt có thể cần tập module khác.

VM cũng không phải bằng chứng đầy đủ về hỗ trợ phần cứng vật lý của laptop hoặc máy chủ. Việc HWE boot được trong VM không kiểm thử Wi-Fi, suspend hoặc GPU thật của máy khác.

### 6.4. Nền tảng ARM và thiết bị

Các kernel dành cho Raspberry Pi hoặc một nền tảng silicon cụ thể có thể chứa hỗ trợ phần cứng mà generic chưa thay thế được trong image đó.

Kiến trúc `arm64` là điều kiện rộng, không đủ để kết luận một kernel boot được trên mọi board arm64. Device tree, boot chain, firmware và driver là những phần cần đối chiếu theo nền tảng.

Bài không cung cấp một lệnh cài kernel chung cho mọi board. Chọn image/hướng kernel theo tài liệu đúng thiết bị và trạng thái hỗ trợ.

## 7. Kernel OEM: enablement theo dự án/phần cứng

OEM kernel phục vụ các dự án phần cứng, thường để đưa hỗ trợ cần thiết theo thời điểm sản phẩm. Một phần thay đổi có thể được đưa vào nhánh generic/GA/HWE sau đó, rồi thiết bị có đường chuyển phù hợp.

OEM không có nghĩa phiên bản “cao cấp hơn” dành cho mọi laptop. Nó cũng không đồng nghĩa bản thử nghiệm không được dùng trên thiết bị đã có trong dự án.

Trên một máy cài sẵn Ubuntu hoặc có chứng nhận/hướng dẫn OEM, cần đọc đúng hồ sơ phần cứng và đường cập nhật trước khi chuyển kernel. Đổi sang GA/HWE có thể làm mất một phần enablement chưa có ở ứng viên đích. [OEM kernels](https://ubuntu.com/kernel/docs/reference/oem-kernels/).

### 7.1. Các đầu mối để điều tra

Có thể xem metapackage `linux-oem...` đang cài, thông tin image và công cụ Ubuntu drivers nếu nó có sẵn. Ví dụ:

~~~bash
ubuntu-drivers list-oem
~~~

Đây là truy vấn phục vụ đánh giá theo cơ chế của công cụ. Kết quả, khả năng lệnh tồn tại và ý nghĩa hỗ trợ phải được đọc cùng tài liệu của bản Ubuntu/máy.

Không coi một danh sách trống là chứng minh tuyệt đối máy chưa từng dùng OEM, hoặc một tên gói trong đầu ra là lý do cài ngay mọi ứng viên. Cần trạng thái gói và kernel đang chạy.

### 7.2. Đường chuyển OEM có thể là một phần của vòng đời

Nếu có metapackage chuyển tiếp, tên gói cũ còn tồn tại chưa chắc nghĩa máy vẫn dùng cùng binary OEM ban đầu. Đọc phụ thuộc hiện tại và kernel image đích.

Tương tự, một thông báo có kernel generic không tự chứng minh người dùng đã tự bỏ OEM. Có thể đó là đường chuyển được gói/phần cứng hỗ trợ. Ghi dữ liệu, không suy lịch sử từ một hậu tố đơn lẻ.

## 8. Mainline và kernel phát triển không phải nhánh thay thế mặc định

Bạn có thể thấy các bản kernel mainline đóng thành `.deb` để chẩn đoán một lỗi so với upstream. Định dạng `.deb` không biến chúng thành nhánh Ubuntu GA/HWE được bảo trì cho triển khai thông thường.

Tài liệu Ubuntu Kernel nêu mainline builds không được hỗ trợ, không nhận cập nhật bảo mật theo đường bảo trì đó và không phù hợp dùng production. Chúng có mục đích so sánh/chẩn đoán cụ thể. [Giới hạn mainline builds](https://ubuntu.com/kernel/docs/explanation/about-mainline-builds/).

Trong bài này không cài mainline, pre-release hay development PPA. Nếu một bug được thử trên mainline trong công việc chuyên biệt, phải có phạm vi, khả năng boot lại kernel hỗ trợ và kế hoạch kết thúc thử.

Không chọn “số lớn nhất tải được” làm phương pháp enablement. Trước hết xem một ứng viên Ubuntu được hỗ trợ có giải quyết yêu cầu hay không.

## 9. Kernel đang chạy, gói đã cài và nhánh theo dõi là ba lớp

### 9.1. Kernel đang chạy

~~~bash
uname -r
uname -m
cat /etc/os-release
~~~

`uname -r` mô tả kernel hiện đang chạy; `/etc/os-release` mô tả bản hệ điều hành/userspace. Hai thông tin có quan hệ nhưng không thay thế nhau.

Chuỗi minh họa:

~~~text
6.8.0-N-generic
~~~

`N` là ký hiệu ABI/build trong ví dụ, không phải chuỗi thật để cài. Đừng lấy riêng `generic` để kết luận GA; cũng không lấy `6.8` để kết luận nhánh của mọi bản Ubuntu. Cùng nền upstream có thể xuất hiện với vai trò khác ở hai bản LTS.

Không tách và so chuỗi phiên bản bằng quy tắc từ điển đơn giản. Khi cần xác định gói, giữ toàn bộ kernel release và dùng metadata của bản phân phối.

### 9.2. Kernel image đã cài

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' 'linux-image-*'
~~~

Mẫu được đặt trong dấu nháy để shell không mở rộng. Đầu ra có thể gồm bản ghi không ở trạng thái `installed`; giữ cột trạng thái khi đọc.

Một gói mới có trạng thái installed không chứng minh máy đã boot vào nó. Nếu chưa khởi động lại/chuyển boot theo quy trình phù hợp, `uname` có thể vẫn là bản trước.

Có thể tra đường dẫn image của kernel đang chạy khi đường dẫn đó tồn tại trong môi trường:

~~~bash
running_kernel=$(uname -r)
ls -l -- "/boot/vmlinuz-$running_kernel"
dpkg-query -S "/boot/vmlinuz-$running_kernel"
~~~

Nếu không tìm thấy, chưa đủ để gọi cơ sở dữ liệu hỏng. Có thể đang ở container, kernel được cung cấp ngoài cơ sở dữ liệu local, hoặc image đã thay đổi sau lúc boot. Xác định môi trường trước.

### 9.3. Metapackage theo dõi cập nhật

Metapackage thường nhỏ và dùng quan hệ phụ thuộc để kéo tập image/header/module mới của một nhánh. Nó không phải chính kernel binary đang chạy.

Ví dụ tên quen thuộc, chỉ áp dụng khi đúng release/kiến trúc/sản phẩm:

| Tên/nhóm ví dụ | Vai trò cần xác nhận bằng metadata |
|---|---|
| `linux-generic` | Theo dõi đường generic GA thông thường của bản Ubuntu |
| `linux-generic-hwe-24.04` | Ví dụ đường HWE generic dành riêng cho Ubuntu 24.04 |
| `linux-lowlatency...` | Theo dõi lựa chọn lowlatency theo cách đóng gói của release |
| `linux-aws`, `linux-azure`, `linux-gcp` | Theo dõi kernel cloud tương ứng |
| `linux-oem...` | Theo dõi đường OEM hoặc chuyển tiếp theo dự án |
| Gói image có ABI cụ thể | Một image phiên bản cụ thể, chưa nói đủ nhánh tương lai |

Không cài nguyên các ví dụ để “có đủ nhánh”. Nếu máy không phải Ubuntu 24.04, không dùng tên gói HWE của 24.04 làm ứng viên chỉ vì bài có ví dụ.

Một lần cài image cụ thể không tự thay thế việc giữ metapackage phù hợp. Ngược lại, chỉ thấy metapackage đã cài cũng chưa chứng minh image nó trỏ tới đang chạy.

### 9.4. Đọc nhánh bằng nhiều đầu mối

Trên máy Ubuntu 24.04 generic, ví dụ truy vấn:

~~~bash
apt-cache policy linux-generic linux-generic-hwe-24.04
apt-cache depends linux-generic
apt-cache depends linux-generic-hwe-24.04
~~~

Chỉ dùng ví dụ này trên đúng môi trường để đọc; các bản khác cần tên gói được tài liệu release đó cung cấp.

Đối chiếu:

- Metapackage nào ở trạng thái installed?
- Phiên bản cài và Candidate của metapackage là gì?
- Phụ thuộc hiện tại trỏ tới image/header/module nào?
- Kernel release đang chạy có tương ứng image đã cài không?
- Nguồn gói và chính sách có giữ một phiên bản khác không?

`apt-cache depends` mặc định phản ánh metadata được chọn trong cache, có thể là ứng viên khác phiên bản đã cài. Khi cần điều tra sâu, đọc đúng phiên bản và không coi một bảng Candidate là lịch sử chắc chắn của máy.

### 9.5. Container thường dùng kernel của host

Trong container Linux thông thường, `uname` phản ánh kernel host, còn dpkg trong container phản ánh gói userspace của container. Cài image kernel vào container không tự chuyển kernel host.

Do đó một container không có `linux-image` nhưng `uname` vẫn có release là tình huống có thể bình thường. Không dùng danh sách gói của container để quyết định host theo GA hay HWE.

Nếu thực hành ở container, kết quả đạt là nhận diện giới hạn đó và dùng tình huống trên giấy cho phần phân loại host.

## 10. Driver, module và Secure Boot có thể quyết định lựa chọn

### 10.1. Module ngoài cây cần tương thích với kernel đích

Một driver đi kèm kernel và một module ngoài cây có đường bảo trì khác nhau. DKMS có thể hỗ trợ build module theo kernel, nhưng không biến mã driver không tương thích thành tương thích.

Nếu công cụ có sẵn:

~~~bash
dkms status
~~~

Đầu ra giúp đọc module và kernel liên quan. Không thấy bản build cho kernel đích, hoặc thấy lỗi build, là điều cần xử lý trước khi dựa vào thiết bị đó sau reboot.

Không cần cài DKMS chỉ để có đầu ra cho bài. Nếu máy dùng module đã được đóng gói sẵn theo kernel, kiểm tra đúng đường cung cấp đó; không gọi mọi driver bên thứ ba là DKMS.

### 10.2. Secure Boot là một lớp riêng

Với Secure Boot, kernel/module cần phù hợp chuỗi tin cậy của hệ thống. Một module build thành công chưa tự chứng minh nó sẽ được phép nạp.

Có thể đọc trạng thái bằng `mokutil --sb-state` khi công cụ và môi trường UEFI hỗ trợ. Không tắt Secure Boot như bước mặc định để thử một flavor. Kiểm tra gói ký, module ký và quy trình MOK phù hợp thay vì bỏ lớp kiểm tra. [UEFI Secure Boot trên Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

### 10.3. Phần cứng hoạt động cần kiểm tra nhiều hơn boot thành công

Máy boot được chưa xác nhận:

- Mạng hoạt động ổn định sau tải và sau suspend.
- GPU/hiển thị, màn hình ngoài và tăng tốc cần dùng.
- Lưu trữ, mã hóa, filesystem và thiết bị ngoại vi.
- Module VPN, ảo hóa hoặc driver nghiệp vụ.
- Dịch vụ và tải ứng dụng sau thay đổi.

Chọn một danh sách phù hợp với máy, không thử mọi thiết bị ngẫu nhiên. Với máy từ xa, đường console/khôi phục là điều kiện vận hành quan trọng trước khi đổi kernel.

## 11. Lựa chọn theo yêu cầu, không theo danh tiếng của tên kernel

Trước khi so ứng viên, viết yêu cầu bắt buộc và tiêu chí ưu tiên.

| Nhóm | Câu hỏi cụ thể |
|---|---|
| Hỗ trợ | Kernel/release/kiến trúc có đường bảo trì được chấp nhận không? |
| Phần cứng | Những thiết bị bắt buộc có được hỗ trợ và đã kiểm thử không? |
| Driver ngoài cây | Có bản tương thích, build và nạp đúng trên kernel đích không? |
| Thời gian | Cần throughput, p99, jitter hay deadline nào? |
| Tích hợp nền tảng | Cloud/OEM/board có yêu cầu riêng không? |
| Vận hành | Có cửa sổ reboot, console và đường quay lui không? |
| Nguồn | Gói đến từ đâu, có đúng nguồn của môi trường không? |
| Theo dõi | Metapackage nào giữ máy tiếp tục nhận đúng dòng cập nhật? |

Một yêu cầu bắt buộc không được bù bằng một điểm benchmark đẹp. Nếu kernel cho throughput cao hơn nhưng driver lưu trữ bắt buộc chưa hỗ trợ, chưa đủ điều kiện triển khai.

### 11.1. Một số hướng cân nhắc

| Công việc | Điểm bắt đầu đánh giá | Điều không được suy tự động |
|---|---|---|
| Máy chủ dùng phần cứng đã ổn định | Đường kernel được hỗ trợ hiện tại, thường là generic GA hoặc dòng image đang dùng | GA luôn nhanh/an toàn hơn mọi HWE |
| Laptop phần cứng mới | Image/OEM/HWE được hỗ trợ cho thiết bị | Cứ nền mới nhất là mọi driver sẽ hoạt động |
| Thu âm trực tiếp | Kernel hiện tại và lựa chọn lowlatency phù hợp, đo xrun/độ trễ | Realtime chắc chắn cần cho mọi người dùng âm thanh |
| Điều khiển có deadline chặt | Đánh giá hệ thống real-time toàn diện | Chỉ cài kernel realtime là đủ chứng minh deadline |
| VM public cloud | Kernel/metapackage được image và nhà cung cấp hỗ trợ | Mọi cloud đều theo cùng nhịp hoặc dùng generic tốt hơn |
| Board chuyên biệt | Image/kernel được tài liệu board hỗ trợ | Cùng arm64 là đổi kernel tùy ý được |
| Xử lý batch | Đo throughput và thời gian hoàn tất trên các ứng viên phù hợp | Lowlatency/realtime là nâng cấp hiệu năng toàn diện |

Bảng là hướng bắt đầu thu thập bằng chứng, không phải lệnh chuyển kernel.

### 11.2. Đừng chọn chỉ theo nhãn “ổn định”

“Ổn định” có thể nói tới ít thay đổi nền, ít lỗi đã quan sát, vòng đời bảo trì, khả năng tái hiện hoặc độ trễ dự đoán. Nêu rõ nghĩa đang cần.

Một máy cần driver cho phần cứng mới có thể ổn định hơn về chức năng trên HWE đã kiểm thử so với GA không hỗ trợ thiết bị đó. Một máy có module nghiệp vụ nhạy kernel có thể cần giữ một dòng được nhà cung cấp xác nhận. Không có nghịch lý: yêu cầu của hai máy khác nhau.

## 12. Chuẩn bị một phép so sánh có thể kiểm chứng

### 12.1. Giữ rõ đối tượng và điều kiện

Ghi cho mỗi lượt:

~~~text
Bản Ubuntu / kiến trúc:
Kernel release đang chạy:
Gói image / nguồn / nhánh theo dõi:
Flavor / cấu hình đáng chú ý:
Firmware / driver:
Boot parameters:
Phần cứng hoặc loại instance:
Tải ứng dụng / dữ liệu thử:
Tải nền / thời lượng / công cụ đo:
Kết quả và lỗi:
~~~

Đổi cùng lúc kernel, firmware, driver và cấu hình ứng dụng rồi quy toàn bộ cải thiện cho HWE là cách thử khó giải thích. Khi không giữ được mọi điều kiện, ghi khác biệt như một giới hạn.

VM hữu ích để học gói và boot, nhưng không thay máy thật trong bài đánh giá thiết bị vật lý. Với số đo thời gian, hypervisor và mức tranh chấp tài nguyên cũng cần được ghi.

### 12.2. Chọn chỉ số gắn với công việc

- Dịch vụ web: throughput, độ trễ đuôi, lỗi và hành vi dưới tải đại diện.
- Thu âm: số xrun, cấu hình buffer/sample rate, tải plugin và thời gian phiên.
- Batch: thời gian hoàn tất, kết quả tính toán và tài nguyên.
- Thiết bị: chức năng, ổn định kết nối, suspend/resume hoặc tải kéo dài.
- Deadline: các lần trễ hạn, phân bố độ trễ và điều kiện hệ thống được kiểm soát.

Một giá trị trung bình thấp có thể che các lần trễ hiếm nhưng gây lỗi. Một giá trị Max thấp trong phép thử ngắn cũng chưa bảo đảm trong mọi tình huống.

Không cần chạy stress test hoặc tiến trình ưu tiên real-time trên máy làm việc để đạt bài này. Dùng phần thực hành đọc và dữ liệu tình huống để học lựa chọn; các phép đo thật cần môi trường chấp nhận được tải đó.

### 12.3. Hỗ trợ bảo mật là điều kiện tiếp tục, không chỉ điều kiện cài

Sau khi chọn, cần biết máy tiếp tục nhận bản vá qua gói nào và thời điểm nào cần chuyển nhánh. HWE trung gian, nhánh OEM hoặc cloud có thể có đường chuyển riêng.

Livepatch, nếu dùng, có phạm vi hỗ trợ kernel/sản phẩm và loại bản vá cụ thể. Không mặc định mọi flavor đều có cùng coverage, hoặc có Livepatch là không cần cập nhật/reboot theo quy trình nữa.

Không lấy việc máy vẫn boot và ứng dụng vẫn chạy làm bằng chứng kernel còn trong thời gian hỗ trợ. Tra đúng bảng vòng đời và điều kiện hỗ trợ của môi trường.

## 13. Từ đề xuất tới chuyển kernel thật

Bài này không yêu cầu chuyển. Khi công việc thật cần thực hiện, kết quả phân loại phải đi tới một kế hoạch cụ thể:

1. Xác định đúng gói đích cho bản Ubuntu, kiến trúc và sản phẩm.
2. Kiểm tra nguồn/Candidate, vòng đời và metapackage.
3. Đánh giá driver/module, firmware và Secure Boot.
4. Mô phỏng giao dịch và đọc image/header/module mới, gói bị gỡ.
5. Chuẩn bị dung lượng, dữ liệu và đường boot/console khôi phục.
6. Cài theo quy trình bảo trì được phép, đọc mọi lỗi.
7. Boot vào ứng viên theo kế hoạch rồi xác minh `uname -r`.
8. Kiểm thử thiết bị và tải công việc.
9. Chỉ xử lý kernel cũ sau khi có quyết định giữ/quay lui rõ ràng.

Đừng gỡ kernel đang chạy hoặc một bản đã kiểm thử chỉ để làm danh sách gọn trước khi thử ứng viên mới.

### 13.1. Mô phỏng là một lớp bằng chứng

Trên đúng máy Ubuntu 24.04 đang đánh giá đường HWE generic, ví dụ:

~~~bash
sudo apt-get -s install --install-recommends linux-generic-hwe-24.04
~~~

Đây là mô phỏng; không bỏ `-s` trong bài. Bản Ubuntu hoặc sản phẩm khác cần gói được tài liệu của chính môi trường đó chỉ định, không thay số tùy ý.

Mô phỏng dùng trạng thái/metadata hiện có và không khóa trạng thái. Chưa kiểm thử việc tải, build module, tạo initramfs hay boot. Nếu chạy tài khoản thường thiếu quyền đọc cấu hình, ghi giới hạn. [Mô phỏng giao dịch APT](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

### 13.2. Phân biệt cài, boot và đạt tác vụ

| Mốc | Bằng chứng |
|---|---|
| Gói được cài/cấu hình | Trạng thái dpkg và kết quả giao dịch |
| Kernel mới đang chạy | `uname -r` sau boot trong đúng môi trường |
| Driver cần thiết hoạt động | Module/thiết bị và phép kiểm tra liên quan |
| Đạt công việc | Tác vụ, số đo và tiêu chí đã định |
| Tiếp tục được bảo trì | Metapackage/nguồn/vòng đời được xác nhận |

Không gộp năm mốc thành “cài thành công nên kernel phù hợp”. Việc một ứng viên boot được có thể chỉ là bước đầu.

## 14. Thực hành: nhận diện nhánh và lập đề xuất

### 14.1. Phạm vi

Dùng một máy Ubuntu được phép quan sát. Không cài/gỡ kernel, sửa GRUB, đổi Secure Boot hoặc reboot.

Kết quả cần nộp gồm ngữ cảnh, kernel đang chạy, gói image/metapackage liên quan, các điều chưa xác định và một đề xuất kiểm thử dựa trên nhu cầu máy.

Nếu thực hành trong container, ghi giới hạn host/container. Không yêu cầu có đủ GA, HWE và mọi flavor được cài.

### 14.2. Bước 1 — Ghi ngữ cảnh

~~~bash
date -u '+%Y-%m-%d %H:%M:%S UTC'
cat /etc/os-release
uname -r
uname -m
dpkg --print-architecture
~~~

Ghi môi trường bare metal, VM, public cloud hay container theo thông tin bạn biết. Không suy nhà cung cấp cloud chỉ từ một hậu tố kernel nếu thiếu ngữ cảnh image.

Nếu `uname -m` và tên kiến trúc gói khác cách gọi, ghi cả hai; không tự coi khác chuỗi là khác phần cứng.

### 14.3. Bước 2 — Đọc bản ghi gói

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' 'linux-image-*'
~~~

Chọn các dòng installed liên quan. Nếu không có gói khớp, giữ thông báo và kiểm tra môi trường trước khi kết luận.

Có thể hỏi image kernel hiện tại:

~~~bash
running_kernel=$(uname -r)
dpkg-query -S "/boot/vmlinuz-$running_kernel"
~~~

Không đọc được hoặc không có đường dẫn là một kết quả cần giải thích, không phải lý do tạo tệp vào `/boot`.

### 14.4. Bước 3 — Xác định metapackage theo môi trường

Từ tài liệu của release/image, chọn đúng các tên ứng viên cần đọc. Trên Ubuntu 24.04 generic, ví dụ:

~~~bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' linux-generic linux-generic-hwe-24.04
apt-cache policy linux-generic linux-generic-hwe-24.04
~~~

Nếu một tên chưa cài, truy vấn có thể vừa có dòng hợp lệ vừa có thông báo thiếu. Đọc từng tên và mã/thông báo; không coi toàn bộ đầu ra là danh sách gói installed.

Với cloud/OEM, dùng metapackage thực tế và hướng dẫn đúng sản phẩm. Không cần truy vấn tất cả flavor trên mọi máy.

Điền:

| Trường | Kết quả |
|---|---|
| Kernel release đang chạy | ... |
| Flavor/hậu tố quan sát | ... |
| Gói image hiện tại xác định được | ... |
| Image khác đã cài nhưng chưa chạy | ... |
| Metapackage installed liên quan | ... |
| Nguồn/Candidate đang đọc | ... |
| Nhánh GA/HWE/platform đã xác nhận hay mới phỏng đoán | ... |
| Vòng đời đã tra cho nhánh đó | ... |
| Hạn chế metadata/quyền/môi trường | ... |

Không có đủ bằng chứng thì ghi “chưa xác định nhánh theo dõi”; không bắt buộc chọn một nhãn chỉ dựa trên `uname`.

### 14.5. Bước 4 — Ghi ràng buộc của máy

Chọn ba yêu cầu bắt buộc, chẳng hạn:

~~~text
1. Driver thiết bị A phải hoạt động.
2. Tác vụ B phải đáp ứng ngưỡng C dưới tải D.
3. Nhánh phải còn được hỗ trợ và có đường cập nhật rõ.
~~~

Bổ sung module ngoài cây/Secure Boot nếu có thông tin. Các công cụ `dkms status` hoặc `mokutil --sb-state` chỉ dùng khi có sẵn/phù hợp; nếu thiếu, ghi thiếu chứ không cài thêm để đủ bảng.

Không chạy load test hoặc sửa ưu tiên scheduling trong bước này.

### 14.6. Bước 5 — Lập hai ứng viên và phép thử

Ứng viên đầu có thể chính là đường kernel đang dùng; ứng viên còn lại chỉ được chọn nếu có lý do cụ thể. Nếu không có vấn đề hay yêu cầu mới, “giữ đường hiện tại và tiếp tục cập nhật được hỗ trợ” là một đề xuất hợp lệ.

| Mục | Ứng viên hiện tại | Ứng viên cần đánh giá |
|---|---|---|
| Nhánh/nền/flavor/nền tảng | ... | ... |
| Lý do cân nhắc | ... | ... |
| Hỗ trợ/phụ thuộc driver | ... | ... |
| Chỉ số/tác vụ cần kiểm | ... | ... |
| Điều chưa biết | ... | ... |
| Cách boot/quay lui dự kiến | ... | ... |

Có thể bổ sung mô phỏng đúng gói khi được phép và metadata đủ dùng. Không bắt buộc mô phỏng nếu tên gói hoặc hỗ trợ còn chưa được xác định.

### 14.7. Bước 6 — Viết kết luận ở đúng mức

Ví dụ:

> Đã xác nhận kernel đang chạy và metapackage trên máy M. Chưa đổi kernel. Cần đánh giá HWE được hỗ trợ vì thiết bị A chưa đạt trên nhánh hiện tại; trước thử cần xác minh driver ngoài cây và đường khôi phục. Chưa có bằng chứng về cải thiện thông lượng.

Một kết luận khác:

> Máy cloud đang theo kernel/metapackage của image. Chưa có yêu cầu hoặc số đo cho thấy cần thay sang generic. Giữ đường được hỗ trợ hiện tại và lập tiêu chí kiểm thử cho lần chuyển nền tiếp theo theo tài liệu image.

Đừng chép kết luận mẫu nếu nó không phản ánh dữ liệu máy bạn.

## 15. Mẫu hồ sơ lựa chọn kernel

~~~text
Máy / nền tảng / loại image:
Thời điểm / bản Ubuntu / kiến trúc:
Môi trường: bare metal / VM / cloud / container

Hiện trạng:
- Kernel release đang chạy:
- Image package / trạng thái:
- Metapackage theo dõi:
- Nguồn và nhánh:
- GA/HWE/flavor/platform đã xác nhận bằng:
- Vòng đời / điều kiện hỗ trợ:
- Driver/module ngoài cây:
- Secure Boot nếu liên quan:

Yêu cầu:
- Phần cứng bắt buộc:
- Tác vụ và chỉ số bắt buộc:
- Ràng buộc nhà cung cấp:
- Cửa sổ reboot/console/quay lui:

Ứng viên:
- Tên gói / nhánh / nền / flavor:
- Lý do chọn để đánh giá:
- Điều đã xác minh:
- Điều còn thiếu:
- Kế hoạch giao dịch nếu đã mô phỏng:

Phép thử:
- Phần cứng / firmware / driver / cấu hình:
- Tải / dữ liệu / thời lượng:
- Chỉ số / ngưỡng / cách ghi:
- Tiêu chí chức năng và ổn định:

Kết luận:
- Giữ hiện tại / tiếp tục thử / chấp nhận chuyển:
- Bằng chứng:
- Giới hạn:
- Đường cập nhật tiếp theo:
- Khi nào cần đánh giá lại:
~~~

Hồ sơ có thể kết thúc ở “tiếp tục thử”. Không cần triển khai một kernel mới để hoàn thành việc phân loại và đánh giá.

## 16. Bài tập tình huống

Làm trước khi đọc đáp án. Các ca độc lập; số liệu, tên máy và các ký hiệu kernel là giả định của đề. Không cộng các kết quả giữa các ca hoặc áp số đo giả cho máy thật.

### Bài 1 — Nhìn hậu tố generic

Máy dùng một bản Ubuntu LTS. `uname -r` kết thúc bằng `-generic`. Chưa xem gói hoặc metapackage.

a. Có đủ để kết luận máy theo GA không?

b. Vì sao HWE có thể cũng cho hậu tố generic?

c. Cần đọc thêm hai lớp dữ liệu nào?

### Bài 2 — HWE và phiên bản hệ điều hành

Trước thay đổi, máy có kernel GA của bản LTS X. Sau thử có kiểm soát, máy chạy HWE được cung cấp cho cùng LTS X. `/etc/os-release` vẫn ghi X.

a. Điều này có mâu thuẫn không?

b. HWE thay thế toàn bộ quy trình nâng bản Ubuntu không?

c. Có nên đổi suite nguồn sang bản Y chỉ vì muốn HWE cho X không?

### Bài 3 — Gói mới đã cài nhưng chưa boot

dpkg ghi image kernel B ở trạng thái installed. `uname -r` vẫn là kernel A. Không có thông tin về một lần boot sau cài.

a. Có thể kết luận máy đang chạy B không?

b. Hai phép đọc đang mô tả điều gì?

c. Bằng chứng nào cần để xác nhận B đang chạy?

### Bài 4 — Đã cài một image cụ thể

Một người tải/cài image HWE phiên bản N được hỗ trợ tại thời điểm đó, sau đó bỏ metapackage theo dõi. Sáu tháng sau họ nói: “Đã cài HWE nên chắc chắn tiếp tục nhận mọi nền HWE sau”.

a. Kết luận có đủ căn cứ không?

b. Metapackage đóng vai trò gì?

c. Cần kiểm tra điều gì về vòng đời và nguồn cập nhật?

### Bài 5 — Laptop phần cứng mới

Laptop dùng GA đang có vấn đề với thiết bị A. Tài liệu đúng model cho biết một đường OEM được hỗ trợ có driver cần thiết. Chưa kiểm thử HWE generic trên máy đó.

a. Có nên cài generic HWE ngay chỉ vì số nền mới hơn không?

b. Hướng đánh giá đầu tiên phù hợp theo dữ kiện là gì?

c. Có thể suy đường OEM đó phù hợp mọi laptop cùng kiến trúc không?

### Bài 6 — Server không có yêu cầu mới

Máy chủ hiện dùng một nhánh generic được hỗ trợ, driver bắt buộc hoạt động và các chỉ số công việc đạt ngưỡng. Chưa có lỗi hoặc tính năng kernel mới cần dùng. Một đề xuất nói “đổi sang realtime sẽ làm mọi truy vấn nhanh hơn”.

a. Đề xuất đã có bằng chứng chưa?

b. Chọn giữ đường hiện tại có hợp lý không?

c. Nếu vẫn muốn so sánh, cần xác định gì trước?

### Bài 7 — Độ trễ và deadline

Cùng một máy thử, cùng tải giả định, phép đo cung cấp:

| Ứng viên | Độ trễ trung bình quan sát | Max quan sát | Throughput quan sát |
|---|---:|---:|---:|
| Generic hiện tại | 30 µs | 1200 µs | 1000 tác vụ/giây |
| Lowlatency ứng viên | 35 µs | 380 µs | 980 tác vụ/giây |
| Realtime ứng viên | 40 µs | 110 µs | 930 tác vụ/giây |

Tác vụ có yêu cầu thời gian 200 µs theo phạm vi đo của đề. Các yêu cầu driver/hỗ trợ vẫn cần xác minh riêng.

a. Ứng viên nào chưa vượt 200 µs trong phép đo đã cho?

b. Ứng viên có trung bình thấp nhất có phải đáp ứng ngưỡng đó không?

c. Có thể từ bảng chứng minh kernel realtime sẽ luôn giữ mọi deadline của toàn hệ thống không?

d. Bảng có thể hiện đánh đổi thông lượng không?

### Bài 8 — Thu âm và render offline

Máy A thu âm trực tiếp với buffer nhỏ, đang bị xrun. Máy B render một dự án offline và quan tâm thời gian hoàn tất. Chưa có số đo kernel.

a. Hai máy có cùng tiêu chí chỉ vì cùng làm âm thanh không?

b. Mỗi máy nên đo những gì?

c. Có bắt buộc cả hai chuyển realtime không?

### Bài 9 — Cloud kernel

Một Ubuntu cloud image dùng kernel/metapackage dành cho nhà cung cấp đó. Người quản trị thấy tên metapackage không có `hwe` nên gọi chắc chắn nó là GA không rolling.

a. Cách suy đó có đủ không?

b. Cần đọc tài liệu/metadata nào?

c. Có nên thay sang generic như bước mặc định để “chuẩn hóa server” không?

### Bài 10 — Container

Trong container, `uname -r` cho release host nhưng dpkg không có gói image tương ứng. Người học kết luận kernel chưa được cài đúng trong container.

a. Có phải kết luận bắt buộc không?

b. Giải thích hai nguồn dữ liệu.

c. Cài image kernel trong container có tự đổi kernel host không?

### Bài 11 — Driver DKMS và chữ ký

Module driver ngoài cây build thành công cho ứng viên mới. Máy dùng Secure Boot; chưa kiểm tra module được ký/tin cậy hay nạp thành công.

a. Có đủ để xác nhận thiết bị sẽ hoạt động không?

b. Cần bổ sung kiểm tra gì?

c. Tắt Secure Boot có phải bước mặc định của bài lựa chọn flavor không?

### Bài 12 — Mainline số lớn hơn

Một mainline build có số upstream lớn hơn GA và HWE đang được Ubuntu cung cấp. Người dùng muốn chọn nó cho máy production chỉ vì “mới nhất”.

a. Số lớn hơn có chứng minh đường hỗ trợ phù hợp không?

b. Mainline build trong tài liệu Ubuntu phục vụ mục đích gì?

c. Định dạng `.deb` có làm nó tương đương nhánh GA/HWE không?

### Bài 13 — Hỗ trợ phần cứng chưa được kiểm thử

Ứng viên boot được trong VM. Người kiểm thử kết luận nó chắc chắn hỗ trợ suspend, Wi-Fi và GPU của laptop vật lý.

a. Phép thử đã bao phủ các thiết bị đó chưa?

b. Cần môi trường/phép thử nào?

c. VM vẫn hữu ích cho phần nào của bài?

### Bài 14 — Bỏ kernel cũ trước thử

Kế hoạch cài kernel B đồng thời gỡ mọi image A đã được kiểm thử. Máy từ xa chỉ có SSH, chưa có console khôi phục.

a. Kế hoạch đã đủ điều kiện vận hành chưa?

b. Cần xem lại những ràng buộc nào?

c. Có nên lấy dung lượng tiết kiệm làm lý do duy nhất gỡ các bản cũ?

### Bài 15 — Hai kernel cùng nền upstream

Hai máy thuộc hai bản Ubuntu LTS khác nhau cùng có major/minor upstream giống nhau. Một máy ghi nhánh GA, máy kia theo HWE được cung cấp cho LTS cũ hơn.

a. Có mâu thuẫn chỉ từ nền upstream giống nhau không?

b. Định danh nào cần giữ khi so sánh?

c. Có thể lấy bảng phiên bản của một LTS áp sang LTS khác không?

### Bài 16 — Sửa câu nhớ sai

Đánh dấu đúng/sai và sửa câu sai:

1. HWE là tên khác của kernel upstream mới nhất tải được.
2. GA không nhận bản sửa vì giữ nền ban đầu.
3. Generic là lựa chọn dùng chung có thể phù hợp nhiều máy chủ.
4. Lowlatency và realtime cùng nghĩa với throughput cao nhất.
5. Một image installed chưa chứng minh kernel đó đang chạy.
6. OEM chỉ là kernel cao cấp hơn cho mọi máy tính xách tay.
7. Flavor có thể khác cấu hình build; kernel nền tảng còn có thể có patch riêng.
8. DKMS build được nghĩa là mọi điều kiện nạp module đã đạt.
9. Vòng đời của một nền HWE trung gian cần được theo dõi.
10. Timer/cập nhật gói có thể cài kernel mới nhưng vẫn cần xác minh kernel sau boot.
11. Không có yêu cầu mới thì giữ đường kernel được hỗ trợ hiện tại có thể là quyết định đúng.
12. Một số đo Max quan sát là bằng chứng giới hạn tuyệt đối cho mọi tải tương lai.

## 17. Hướng dẫn đáp án

### Bài 1

a. Chưa đủ.

b. Generic mô tả flavor/hướng cấu hình; HWE mô tả đường cung cấp nền kernel. Một bản HWE generic vẫn có thể có hậu tố generic.

c. Danh sách image/version/trạng thái đã cài và metapackage/metadata nguồn theo dõi. Gắn chúng với đúng bản Ubuntu và kernel đang chạy.

### Bài 2

a. Không mâu thuẫn. Kernel và bản userspace có thể thay đổi theo các quy trình khác nhau.

b. Không. HWE đưa kernel/enablement phù hợp vào LTS, không thực hiện toàn bộ chuyển bản hệ điều hành.

c. Không. Dùng đường gói được cung cấp cho X theo tài liệu, không trộn suite Y để tự tạo “HWE”.

### Bài 3

a. Không.

b. dpkg mô tả image đã cài; uname mô tả kernel đang chạy.

c. Sau một lần boot được lên kế hoạch vào B, kiểm tra `uname -r` trong đúng môi trường và các trạng thái liên quan. Không reboot máy làm việc chỉ để đủ đáp án; bài này là suy luận trên dữ kiện.

### Bài 4

a. Chưa đủ. Một image cụ thể không tự chứng minh có cơ chế theo mọi nền tiếp theo.

b. Metapackage dùng phụ thuộc để kéo tập gói mới theo dòng được chọn, giúp tiếp tục theo nhánh cập nhật.

c. Metapackage còn cài/được cập nhật không, nguồn/policy đúng không, nền N còn hỗ trợ không và đường chuyển tiếp hiện hành là gì.

### Bài 5

a. Chưa đủ căn cứ từ số nền.

b. Đọc đường hỗ trợ OEM đúng model, các gói/driver, vòng đời và kế hoạch kiểm thử. HWE có thể là ứng viên sau khi xác minh tính phù hợp, không phải mặc định thay thế.

c. Không. Dự án/model và các điều kiện phần cứng cụ thể là phần quan trọng của dữ kiện.

### Bài 6

a. Chưa. Realtime nhắm kiểm soát độ trễ/determinism, không bảo đảm tăng tốc mọi truy vấn.

b. Có, theo dữ kiện nhánh còn được hỗ trợ và đáp ứng công việc. Tiếp tục cập nhật và theo dõi vẫn cần thực hiện.

c. Nút thắt, chỉ số/ngưỡng, tải, điều kiện driver/hỗ trợ và cách so sánh có kiểm soát. Chưa cần đổi kernel chỉ vì tên khác nghe chuyên biệt hơn.

### Bài 7

a. Chỉ realtime có Max quan sát 110 µs nhỏ hơn 200 µs trong bảng.

b. Không. Generic có trung bình 30 µs nhưng Max quan sát 1200 µs đã vượt ngưỡng.

c. Không. Phép đo có thời lượng và điều kiện hữu hạn; còn thiết kế ứng dụng, phần cứng, firmware, driver và các tải khác. Cần đánh giá toàn hệ thống và yêu cầu chứng minh phù hợp.

d. Có. Throughput quan sát giảm trong hai ứng viên độ trễ, đặc biệt realtime trong dữ liệu giả này. Không suy đánh đổi y hệt cho mọi máy; nó chỉ cho thấy vì sao cần nhiều chỉ số.

### Bài 8

a. Không. A cần tránh trễ chu kỳ trong tương tác trực tiếp; B ưu tiên thời gian hoàn tất/throughput.

b. A đo xrun, buffer, sample rate, plugin và độ trễ dưới tải đại diện. B đo thời gian render, kết quả và tài nguyên, giữ điều kiện có thể so sánh.

c. Không. Chọn ứng viên cần bằng chứng và kiểm tra đường hỗ trợ. Lowlatency hoặc ngay kernel hiện tại sau chẩn đoán đúng cũng có thể đủ cho một công việc cụ thể.

### Bài 9

a. Không. Quy tắc đặt tên/rolling cloud khác nhau và không bắt buộc chữ hwe xuất hiện theo cùng cách.

b. Tài liệu loại image/nhà cung cấp, metapackage installed, Candidate, phụ thuộc và vòng đời/nhịp cập nhật của sản phẩm.

c. Không mặc định. Cần hiểu hỗ trợ thiết bị ảo, tính năng cloud và đường hỗ trợ trước khi thay.

### Bài 10

a. Không.

b. Container thông thường chia sẻ kernel host; dpkg local mô tả gói userspace/container. Hai nguồn không phải cùng một hệ quản lý kernel host.

c. Không. Nó chỉ thêm gói vào filesystem/container theo phạm vi đó, không tự boot lại host vào image mới.

### Bài 11

a. Chưa đủ.

b. Tương thích kernel/driver, trạng thái module cho đúng kernel, chữ ký/khóa tin cậy và nạp module/thiết bị sau boot trong kế hoạch thử.

c. Không. Kiểm tra chuỗi ký và quy trình hỗ trợ; không bỏ lớp bảo vệ chỉ để loại một điều kiện khỏi phép thử.

### Bài 12

a. Không. Nguồn, tích hợp và bảo trì không được xác định chỉ bằng số upstream.

b. So sánh/chẩn đoán vấn đề với upstream theo phạm vi tài liệu, không làm kernel production thay thế mặc định.

c. Không. Định dạng archive không quyết định chính sách hỗ trợ/bản vá.

### Bài 13

a. Chưa.

b. Kiểm thử đúng laptop hoặc phần cứng tương đương trong phạm vi được phép, với firmware/driver và tác vụ suspend/Wi-Fi/GPU liên quan.

c. Học cách đọc/cài gói trong môi trường thử, quan sát boot và thiết kế phép thử. Phải ghi giới hạn với phần cứng và số đo.

### Bài 14

a. Chưa đủ. Đường phục hồi từ xa và kernel đã kiểm thử chưa được bảo vệ theo một kế hoạch rõ.

b. Console/khôi phục, khả năng chọn boot lại, dung lượng, nguồn image/driver và điều kiện xác minh sau reboot.

c. Không. Dung lượng là một ràng buộc, cần giải quyết cùng khả năng khởi động/quay lui. Không xóa hàng loạt để bỏ qua ràng buộc vận hành.

### Bài 15

a. Không. Cùng nền có thể đóng vai trò GA cho một release và HWE cho release khác.

b. Bản Ubuntu, phiên bản gói đầy đủ, kiến trúc, nguồn/nhánh, flavor và trạng thái đang chạy/theo dõi.

c. Không. Tra đúng vòng đời và mapping của từng release/sản phẩm, không chỉ nền upstream.

### Bài 16

| Câu | Đáp án | Giải thích |
|---|---|---|
| 1 | Sai | HWE là đường enablement được Ubuntu cung cấp cho LTS |
| 2 | Sai | Giữ nền không loại trừ cập nhật/bản vá được bảo trì |
| 3 | Đúng | Chuyên biệt hơn không tự nghĩa phù hợp hơn |
| 4 | Sai | Độ trễ/determinism khác throughput |
| 5 | Đúng | Cài và boot là hai mốc |
| 6 | Sai | OEM gắn với dự án/phần cứng và đường hỗ trợ cụ thể |
| 7 | Đúng | Cần phân biệt nghĩa hẹp flavor với kernel nguồn riêng |
| 8 | Sai | Còn chữ ký, nạp và chức năng thiết bị |
| 9 | Đúng | Theo đúng đường chuyển tiếp/vòng đời |
| 10 | Đúng | Trạng thái kernel chạy cần được kiểm chứng riêng |
| 11 | Đúng | Giữ hiện tại vẫn cần bảo trì và theo dõi |
| 12 | Sai | Max của phép đo không là chứng minh tuyệt đối mọi điều kiện |

## 18. Tự đánh giá kết quả

Trước khi kết thúc, bạn cần trả lời được:

- Đang phân biệt nhánh cung cấp, flavor hay nền tảng?
- Kernel chạy và metapackage hiện tại được xác định bằng bằng chứng nào?
- Ứng viên có đường hỗ trợ/nhận bản vá phù hợp không?
- Yêu cầu bắt buộc thuộc phần cứng, driver hay thời gian đáp ứng?
- Đã tách throughput, độ trễ trung bình và các lần trễ đuôi chưa?
- Phép thử có giữ đủ điều kiện để giải thích khác biệt không?
- Có đường boot/khôi phục và kiểm tra sau thay đổi không?

Lựa chọn kernel phù hợp là lựa chọn theo bản Ubuntu, nền tảng và công việc cụ thể. Khi các dữ kiện đó đổi, hồ sơ giúp xác định phần cần đánh giá lại; không cần biến GA, HWE hay một hậu tố chuyên biệt thành câu trả lời mặc định cho mọi máy.

