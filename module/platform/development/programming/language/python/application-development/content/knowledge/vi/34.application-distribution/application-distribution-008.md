# Lựa chọn giữa package Python, tệp thực thi, container và dịch vụ được triển khai

> **Trọng tâm bài học:** chọn hình thức phân phối bằng cách xác định người nhận, phạm vi tương thích và trách nhiệm đối với ứng dụng Python, thay vì chỉ so sánh định dạng tệp. **Nguyên tắc cốt lõi:** loại phương án không đạt điều kiện bắt buộc trước khi chấm điểm, đồng thời tách lựa chọn thiết kế khỏi cam kết đã có bằng chứng hỗ trợ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **sản phẩm bàn giao** với **cách người dùng tiếp cận chức năng**.
- Giải thích package Python, bản ứng dụng tự chứa, container image và dịch vụ phù hợp với đối tượng nào.
- Loại phương án vi phạm điều kiện bắt buộc trước khi so sánh các ưu, nhược điểm.
- Lập ma trận tương thích và phân công người chịu trách nhiệm cho môi trường, dữ liệu, cập nhật và hỗ trợ.
- Viết một bản quyết định có bằng chứng, giả định và điều kiện xem xét lại.

## 1. Bối cảnh và phạm vi

Một ứng dụng Python có thể đúng về nghiệp vụ nhưng vẫn khó sử dụng nếu được giao sai hình thức. Một thư viện xử lý báo cáo cho lập trình viên, một tiện ích dùng ngoại tuyến tại văn phòng và một hệ thống nhiều người cùng cập nhật dữ liệu cần những cam kết phân phối khác nhau.

Trong chương **Phân phối ứng dụng** của module **PYTHON_APPLICATION_DEVELOPMENT**, bài này xem lựa chọn hình thức phân phối là một quyết định về người nhận, môi trường, dữ liệu và trách nhiệm bảo trì. Phạm vi ứng dụng bao gồm công cụ dòng lệnh, ứng dụng có cơ sở dữ liệu, API, tác vụ nền và dịch vụ web qua WSGI hoặc ASGI.

Bài học chỉ phân tích tài liệu và tình huống giả định ngoại tuyến. Không cần tạo sản phẩm đóng gói, cài phần mềm, phát hành lên kho hay thiết lập một dịch vụ thật.

Kiến thức nền cần có là khái niệm trình thông dịch Python, phụ thuộc của ứng dụng, hệ điều hành, cơ sở dữ liệu và yêu cầu/phản hồi HTTP. Không cần kinh nghiệm quản trị hạ tầng.

## 2. Hai trục quyết định thường bị trộn lẫn

### 2.1. Ta bàn giao thứ gì?

**Sản phẩm bàn giao**, còn gọi là artifact, là đơn vị có thể được nhận diện và quản lý như một bản phát hành cụ thể. Trong bài này, đó có thể là một package Python, một bản ứng dụng tự chứa hoặc một container image.

Mỗi đơn vị cần gắn với phạm vi hỗ trợ rõ ràng: phiên bản nào, dành cho môi trường nào, bao gồm thành phần nào và ai chịu trách nhiệm khi có lỗi.

### 2.2. Người dùng tiếp cận chức năng ở đâu?

Người dùng có thể làm việc trên máy của họ hoặc sử dụng chức năng từ một dịch vụ do một nhóm khác vận hành. **Dịch vụ được triển khai là mô hình cung cấp và vận hành**, không phải một định dạng tệp tương đương với wheel hay image.

Vì vậy, bốn lựa chọn trong tiêu đề không hoàn toàn loại trừ nhau:

| Quyết định | Ví dụ ở mức thiết kế |
| --- | --- |
| Đơn vị phần mềm dùng lại | Package chứa quy tắc tính toán dùng chung |
| Sản phẩm cho người dùng làm việc tại máy cá nhân | Bản ứng dụng tự chứa với giao diện phù hợp |
| Đơn vị bàn giao cho nhóm hạ tầng | Container image của một thành phần ứng dụng |
| Mô hình cung cấp chức năng | Dịch vụ dùng qua trình duyệt hoặc API |

Một dịch vụ có thể sử dụng package nội bộ; ứng dụng trong image cũng có thể cung cấp dịch vụ. Một image dành cho xử lý báo cáo theo đợt không tự động trở thành dịch vụ web. Khi ghi quyết định, nên tách câu hỏi **ai nhận artifact** khỏi câu hỏi **ai dùng chức năng**.

## 3. Hiểu từng lựa chọn qua hợp đồng bàn giao

### 3.1. Package Python: giao thành phần cho môi trường Python

Trong ngữ cảnh phân phối, package là đơn vị phần mềm có metadata và phiên bản. Hai dạng phổ biến là **sdist**, chứa nguồn cùng metadata, và **wheel**, chứa các tệp đã được chuẩn bị cho việc đưa vào môi trường Python. Wheel có thể chứa mã Python hoặc thành phần nhị phân, nên đuôi `.whl` không có nghĩa là tương thích với mọi máy. Xem [PyPA: Package Formats](https://packaging.python.org/en/latest/discussions/package-formats/).

Package thường đáng cân nhắc khi bên nhận là:

- Nhóm phát triển muốn dùng lại logic nghiệp vụ trong ứng dụng khác.
- Nhóm phân tích đã có môi trường Python được quản lý.
- Nhóm kỹ thuật cần công cụ dòng lệnh trong hệ sinh thái Python của họ.

**Giá trị chính:** bên nhận có thể kết hợp phần mềm với các thành phần khác thay vì phải tiếp nhận toàn bộ một ứng dụng độc lập.

**Đổi lại:** cần thống nhất ai quản lý môi trường và ai giải quyết xung đột giữa yêu cầu của ứng dụng với phần mềm khác. Phụ thuộc của một package chỉ là một phần của môi trường hoàn chỉnh; tài liệu mô tả phạm vi phiên bản được hỗ trợ chưa phải bằng chứng rằng mọi tổ hợp đều đã được xác nhận.

Câu hỏi cần trả lời trước khi chọn: “Nếu môi trường Python của người nhận thay đổi, bên nào tiếp nhận yêu cầu hỗ trợ?” Nếu câu trả lời là “người dùng tự biết”, trong khi họ không phải người dùng kỹ thuật, quyết định còn thiếu một phần quan trọng.

### 3.2. Tệp thực thi: giao trải nghiệm ứng dụng tự chứa

Ở đây, “tệp thực thi” được dùng theo nghĩa bản ứng dụng cho người dùng cuối, có thể gồm một tệp hoặc cả một thư mục ứng dụng. Ví dụ, tài liệu **PyInstaller 6.22.3** mô tả bundle có cả trình thông dịch và phụ thuộc, để người dùng không cần có Python riêng. Kết quả gắn với nền tảng đích; không nên suy rộng thành một tệp dùng cho mọi hệ điều hành. Xem [PyInstaller: What PyInstaller Does](https://pyinstaller.org/en/stable/operating-mode.html).

**Giá trị chính:** ranh giới hỗ trợ có thể tập trung vào một bản ứng dụng thay vì yêu cầu người dùng tự hiểu hệ sinh thái Python.

**Đổi lại:** nhóm sản phẩm cần chịu trách nhiệm về các thành phần được đưa vào bản ứng dụng, những nền tảng đã cam kết hỗ trợ và việc thay thế các bản cũ. Khi một thư viện bên trong cần cập nhật, không thể coi trách nhiệm đã kết thúc chỉ vì người dùng không nhìn thấy thư viện đó.

Lựa chọn này phù hợp với tiện ích cục bộ có nhóm máy đích được xác định. Tuy nhiên, “tệp thực thi” không nói lên chất lượng giao diện: một công cụ dòng lệnh vẫn có thể khó dùng đối với người không quen dòng lệnh. Cần đánh giá trải nghiệm sử dụng riêng với hình thức đóng gói.

Không xem bản ứng dụng tự chứa là cam kết che giấu mã nguồn, không còn lỗi phụ thuộc hoặc không cần bảo trì. Đây là quyết định về cách giao và hỗ trợ phần mềm.

### 3.3. Container: giao đơn vị môi trường cho bên vận hành

Cần phân biệt **image**, mẫu chứa các thành phần ứng dụng, với **container**, thể hiện của môi trường đó khi hoạt động. Container chia sẻ kernel của môi trường chủ thích hợp, thay vì mang một hệ điều hành độc lập đầy đủ như máy ảo. Vì vậy vẫn có các điều kiện bên ngoài image cần được bên vận hành đáp ứng. Xem [Docker: What is a container?](https://docs.docker.com/learn/content/what-is-a-container/).

**Giá trị chính:** bên phát triển và bên vận hành có thể thống nhất một đơn vị phần mềm rõ ràng, thay vì mô tả môi trường bằng những ghi chú rời rạc.

**Đổi lại:** phía tiếp nhận phải có năng lực quản lý nền tảng container, tài nguyên và vòng đời của thành phần. Sự nhất quán của image không thay thế trách nhiệm đối với dữ liệu, cấu hình và các dịch vụ phụ thuộc.

Container đáng cân nhắc cho nhóm hạ tầng đã chấp nhận mô hình này, kể cả thành phần API hoặc xử lý nền. Nó có thể là gánh nặng không cần thiết nếu người nhận chỉ muốn dùng một tiện ích cục bộ và tổ chức không có người quản lý nền tảng tương ứng.

Không đánh đồng “có image” với “đã có hệ thống hoàn chỉnh”. Cơ sở dữ liệu, lịch xử lý nghiệp vụ, danh sách phiên bản được hỗ trợ và đầu mối xử lý sự cố vẫn cần quyết định riêng.

### 3.4. Dịch vụ được triển khai: giao khả năng sử dụng thay vì bản sao ứng dụng

Trong mô hình này, nhóm cung cấp chịu trách nhiệm duy trì chức năng tại một môi trường chung. Người dùng tiếp cận qua giao diện hoặc API đã thỏa thuận, thay vì tiếp nhận toàn bộ ứng dụng tại máy cá nhân.

**Giá trị chính:** có thể tập trung quy tắc nghiệp vụ, dữ liệu dùng chung và việc thay đổi phiên bản ở phía cung cấp.

**Đổi lại:** người dùng phụ thuộc vào khả năng tiếp cận dịch vụ. Nhóm cung cấp phải có chủ sở hữu cho tính sẵn sàng, hỗ trợ, dữ liệu, chi phí và vòng đời hợp đồng API. Đây là trách nhiệm liên tục, không kết thúc sau khi giao một bản phần mềm.

Với ứng dụng Python, WSGI và ASGI là giao diện giữa ứng dụng và máy chủ, không phải định dạng phân phối. **PEP 3333** mô tả WSGI v1.0.1; **đặc tả ASGI 3.0** mô tả giao diện dựa trên sự kiện, hỗ trợ mô hình tương tác bất đồng bộ. Chọn mô hình dịch vụ vẫn cần xác nhận sự phù hợp giữa ứng dụng và giao diện máy chủ. Xem [PEP 3333](https://peps.python.org/pep-3333/) và [ASGI Specification](https://asgi.readthedocs.io/en/stable/specs/main.html).

Ứng dụng có tác vụ nền còn cần người chịu trách nhiệm cho kết quả hoàn thành của tác vụ, không chỉ cho việc API chấp nhận yêu cầu. Một phản hồi “đã nhận” không chứng minh báo cáo đã được tạo hoặc dữ liệu đã được cập nhật.

## 4. Ma trận so sánh để mở đầu cuộc thảo luận

Bảng dưới đây là khung phân tích tổ chức, không phải xếp hạng công nghệ. Các nhận định cần được điều chỉnh theo dữ kiện của từng nhóm.

| Khía cạnh | Package Python | Bản ứng dụng tự chứa | Container image | Dịch vụ được triển khai |
| --- | --- | --- | --- | --- |
| Bên nhận trực tiếp thường gặp | Nhóm phát triển hoặc người dùng Python | Người dùng cuối, đội quản lý máy trạm | Nhóm hạ tầng hoặc vận hành | Người dùng chức năng hoặc bên tích hợp API |
| Câu hỏi tương thích chính | Môi trường Python nào được hỗ trợ? | Những nhóm máy đích nào được hỗ trợ? | Nền tảng tiếp nhận nào đã được chấp thuận? | Giao diện phía người dùng và hợp đồng tích hợp nào được hỗ trợ? |
| Trách nhiệm dễ bị bỏ sót | Người quản lý môi trường bên nhận | Người thay các bản cũ trên máy người dùng | Người sở hữu nền tảng bên ngoài image | Người duy trì dịch vụ và phản hồi sự cố |
| Sử dụng ngoại tuyến | Cần đủ thành phần và dữ liệu tại chỗ | Cần toàn bộ chức năng thiết yếu ở tại chỗ | Cần cả nền tảng tiếp nhận tại chỗ | Không đáp ứng nếu dịch vụ bắt buộc nằm ngoài mạng có thể tiếp cận |
| Dữ liệu dùng chung | Cần thiết kế riêng | Cần thiết kế riêng | Cần thiết kế riêng | Có thể tập trung, nhưng vẫn cần chủ sở hữu dữ liệu |
| Thách thức cập nhật | Các bên nhận có thể nâng cấp khác thời điểm | Có thể tồn tại nhiều bản ứng dụng cũ | Cần biết image nào đang được bên nhận sử dụng | Một thay đổi có thể ảnh hưởng nhiều người cùng lúc |
| Đơn vị cần theo dõi khi hỗ trợ | Phiên bản package và môi trường | Phiên bản ứng dụng và nhóm máy | Danh tính image và nền tảng tiếp nhận | Phiên bản dịch vụ, hợp đồng API và trạng thái dữ liệu |

“Dùng ngoại tuyến” phải được hiểu cho **toàn bộ luồng nghiệp vụ**. Một ứng dụng có giao diện cục bộ nhưng cần tra cứu dữ liệu bắt buộc từ hệ thống ngoài không phải phương án ngoại tuyến hoàn chỉnh. Ngược lại, dịch vụ trong mạng nội bộ có thể dùng được khi mất Internet công cộng, nếu mạng nội bộ và các phụ thuộc vẫn đáp ứng yêu cầu.

## 5. Tương thích: viết phạm vi hỗ trợ thay vì hứa chung chung

### 5.1. Xác định từng lớp tương thích

Có ít nhất bốn lớp cần phân biệt:

1. **Môi trường:** hệ điều hành, kiến trúc CPU, Python hoặc nền tảng tiếp nhận.
2. **Ứng dụng:** thư viện, thành phần nhị phân và tính năng được sử dụng.
3. **Tích hợp:** cấu trúc yêu cầu/phản hồi API, định dạng tệp và hợp đồng tác vụ nền.
4. **Dữ liệu:** phiên bản lược đồ, quy tắc đọc dữ liệu cũ và quyền sở hữu bản ghi.

Một quyết định có thể đúng ở lớp môi trường nhưng sai ở lớp dữ liệu. Ví dụ giả định: ứng dụng mới đọc được trên cùng nhóm máy nhưng tạo tệp mà bản cũ không hiểu. Việc quay về bản cũ khi đó còn phụ thuộc định dạng dữ liệu, không chỉ phụ thuộc việc giữ lại phần mềm.

### 5.2. Đọc bằng chứng kỹ thuật đúng mức

Wheel sử dụng bộ tag `{python tag}-{abi tag}-{platform tag}`. ABI là giao diện nhị phân giữa các thành phần. Tag giúp mô tả tương thích nền tảng, nhưng không thay cho bằng chứng chức năng của ứng dụng. Xem [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/).

Metadata `Requires-Python` mô tả phiên bản Python phù hợp; `Requires-Dist` mô tả phụ thuộc vào các distribution khác. Hai trường này trả lời các câu hỏi khác nhau. Xem [PyPA: Core metadata](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-python) và [Requires-Dist](https://packaging.python.org/en/latest/specifications/core-metadata/#requires-dist-multiple-use).

Với container, hệ điều hành và kiến trúc CPU vẫn là các chiều tương thích. Một tham chiếu image đa nền tảng có thể đại diện cho nhiều biến thể, không phải bằng chứng rằng cùng một biến thể phù hợp mọi môi trường. Xem [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/). Bài học chỉ dùng tài liệu này để xác nhận khái niệm tương thích, không thực hiện quy trình tạo image.

Với dịch vụ, cần phân biệt giao diện người dùng với API tích hợp. Một thay đổi nội bộ có thể không ảnh hưởng người dùng trình duyệt nhưng làm bên tích hợp không đọc được phản hồi. Số phiên bản ứng dụng tự nó chưa mô tả đủ tác động đó.

### 5.3. Biểu mẫu hợp đồng tương thích

Bảng dưới đây chỉ chứa ví dụ giả định, không phải tuyên bố hỗ trợ của bất kỳ sản phẩm thật nào.

| Nội dung cần ghi | Ví dụ về cách ghi có thể kiểm chứng |
| --- | --- |
| Phạm vi môi trường | Nhóm máy trạm do IT quản lý theo danh sách đã được phê duyệt |
| Phạm vi tính năng | Đọc bảng dữ liệu và tạo báo cáo cục bộ; không có đồng bộ nhiều máy |
| Thành phần ngoài | Danh sách thư viện, bộ dữ liệu và tích hợp bắt buộc đã được lập hồ sơ |
| Phạm vi tích hợp | Định dạng báo cáo nội bộ phiên bản A; trường bắt buộc được mô tả riêng |
| Bằng chứng | Biên bản đánh giá có mã bản ứng dụng, nhóm môi trường và người xác nhận |
| Khoảng trống | Chưa có bằng chứng cho nhóm máy ngoài danh sách; chưa cam kết hỗ trợ |
| Điều kiện xem xét lại | Hệ điều hành thay đổi hoặc có yêu cầu chia sẻ dữ liệu tức thời |

Ghi “chưa xác nhận” tốt hơn tự suy diễn “chắc sẽ dùng được”. Một nhãn “đa nền tảng” trong tài liệu giới thiệu không thay thế danh sách môi trường mà nhóm thật sự nhận trách nhiệm hỗ trợ.

## 6. Quyền sở hữu và bảo trì là một phần của phương án

### 6.1. Phân công theo công việc, không chỉ theo tên nhóm

Mỗi công việc cần một đầu mối chịu trách nhiệm cuối cùng, kể cả khi có nhà cung cấp hỗ trợ. Bảng sau là mẫu điền cho cuộc họp thiết kế:

| Công việc | Câu hỏi cần chốt |
| --- | --- |
| Sửa logic ứng dụng | Ai quyết định bản nào sửa đúng nghiệp vụ? |
| Quản lý môi trường | Ai theo dõi Python, thành phần hệ thống hoặc nền tảng tiếp nhận? |
| Cập nhật phụ thuộc | Ai tiếp nhận thông tin thay đổi và quyết định khi nào cần thay phiên bản? |
| Quản lý các bản đang được dùng | Ai biết bên nhận còn phụ thuộc bản cũ nào? |
| Bảo toàn dữ liệu | Ai sở hữu dữ liệu gốc, định dạng lưu trữ và chính sách lưu giữ? |
| Hỗ trợ người dùng | Ai nhận vấn đề đầu tiên và chuyển đúng người xử lý? |
| Kết thúc hỗ trợ | Ai thông báo phạm vi và thời điểm ngừng duy trì bản cũ? |

Với package, trách nhiệm thường nằm ở ranh giới giữa bên cung cấp logic và bên quản lý môi trường. Với bản ứng dụng tự chứa, việc đóng gói nhiều thành phần làm trách nhiệm bảo trì tập trung hơn vào bên cung cấp ứng dụng. Với container, cần phân rõ phần ứng dụng với nền tảng tiếp nhận. Với dịch vụ, cần thêm người nhận trách nhiệm vận hành liên tục.

Đó là các điểm cần thương lượng, không phải quy tắc buộc mọi tổ chức phân công giống nhau.

### 6.2. Đừng nhầm tập trung cập nhật với giảm mọi chi phí

Một dịch vụ có thể giảm số bản phần mềm phải hỗ trợ tại máy người dùng, nhưng làm phát sinh công việc duy trì dịch vụ chung. Bản ứng dụng cục bộ giảm một số phụ thuộc vào kết nối, nhưng có thể làm tăng số phiên bản cùng tồn tại.

Khi so sánh chi phí trong cùng một khoảng thời gian, hãy lập danh sách:

- Công sức chuẩn bị và duy trì các biến thể được hỗ trợ.
- Thời gian quản lý môi trường, cập nhật và trả lời yêu cầu hỗ trợ.
- Chi phí tài nguyên, lưu trữ dữ liệu và dịch vụ bên ngoài nếu có.
- Công sức duy trì hợp đồng tích hợp và dữ liệu qua các phiên bản.
- Chi phí chậm công việc khi người dùng không tiếp cận được chức năng.

Không có dữ kiện thì ghi khoảng trống, không gán con số tiết kiệm. “Không có hóa đơn máy chủ riêng” cũng không có nghĩa là không tốn thời gian IT.

### 6.3. Cơ sở dữ liệu và tác vụ nền cần quyết định riêng

Chọn hình thức phân phối không tự giải quyết chuyện nhiều người cùng sửa dữ liệu. Cần biết dữ liệu thuộc từng máy hay được quản lý tập trung, có cần đồng bộ hay không và ai quyết định bản ghi nào là nguồn chính thức.

Tương tự, ứng dụng có API và thành phần xử lý nền có thể chia sẻ quy tắc nghiệp vụ nhưng có vòng đời khác nhau. Hồ sơ quyết định nên ghi ai chịu trách nhiệm khi yêu cầu đã được nhận mà kết quả chưa có, và cách người dùng biết kết quả cuối cùng. Không cần mô tả cấu hình máy chủ để làm rõ trách nhiệm này.

Khi xem xét quay về phiên bản trước, phải đánh giá cả phần mềm lẫn dữ liệu đã thay đổi. Giữ một artifact cũ không bảo đảm dữ liệu mới còn được bản cũ hiểu đúng.

## 7. Quy trình lựa chọn trên giấy

Sơ đồ mô tả luồng lập hồ sơ, không phải quy trình tạo hoặc đưa phần mềm vào sử dụng:

```mermaid
flowchart TD
    A["Mô tả người nhận và công việc"] --> B["Ghi điều kiện bắt buộc"]
    B --> C{"Đủ dữ kiện về môi trường và chủ sở hữu?"}
    C -->|Chưa| D["Ghi câu hỏi còn thiếu, chưa chọn"]
    D --> B
    C -->|Đủ| E["Loại phương án vi phạm điều kiện"]
    E --> F{"Còn phương án khả thi?"}
    F -->|Không| G["Ghi chưa có phương án đáp ứng"]
    F -->|Có| H["So sánh ưu tiên mềm và giả định"]
    H --> I["Lập hồ sơ lựa chọn và trách nhiệm"]
    I --> J{"Đủ bằng chứng trong phạm vi đã nêu?"}
    J -->|Chưa| K["Giữ quyết định có điều kiện"]
    J -->|Đủ| L["Ghi phạm vi được xác nhận và điều kiện xem xét lại"]
```

### Bước 1: Mô tả người nhận và công việc

Viết một đoạn ngắn về ai sử dụng, họ làm việc ở đâu, có chuyên môn gì và kết quả cần đạt là gì. “Cần dễ dùng” quá rộng; “nhân viên không dùng dòng lệnh, cần tạo báo cáo tại máy khi không có kết nối” hữu ích hơn.

### Bước 2: Ghi điều kiện bắt buộc

Ví dụ về điều kiện loại trừ:

- Chức năng thiết yếu phải hoàn thành khi mất kết nối với hệ thống ngoài.
- Dữ liệu chỉ được xử lý trong phạm vi đã được tổ chức chấp thuận.
- Bên nhận không có nền tảng container và không có nhóm nhận trách nhiệm cho nền tảng đó.
- Ứng dụng phải dùng chung dữ liệu tức thời giữa nhiều người.
- Có nhóm máy đích hoặc giao diện tích hợp bắt buộc phải hỗ trợ.

Một phương án không đáp ứng điều kiện bắt buộc phải được loại hoặc được ghi rõ là chưa đủ bằng chứng. Không dùng điểm số cao ở tiêu chí khác để che điều kiện không đạt.

### Bước 3: Xác định các phương án thật sự khả thi

Mỗi phương án cần kèm chủ sở hữu và giả định. “Container” chưa phải một phương án hoàn chỉnh nếu không ai nhận quản lý nền tảng. “Dịch vụ” chưa đủ nếu chưa có nhóm chịu trách nhiệm duy trì và hỗ trợ.

Ở bước này cũng có thể xác định phương án kết hợp, chẳng hạn package logic nghiệp vụ dùng trong ứng dụng cục bộ và một dịch vụ riêng. Chỉ giữ tổ hợp đó nếu lợi ích đủ rõ để chấp nhận thêm trách nhiệm.

### Bước 4: So sánh ưu tiên mềm bằng ma trận

Sau khi qua điều kiện bắt buộc, có thể so sánh trải nghiệm người dùng, mức phù hợp với tổ chức và công sức bảo trì. Nếu dùng điểm, cần ghi thang điểm và lý do của từng điểm. Điểm số là cách làm rõ ý kiến, không biến giả định thành dữ kiện đo được.

### Bước 5: Chốt bằng chứng còn thiếu và điều kiện xem xét lại

Một quyết định tốt có thể là “ưu tiên phương án A, chưa chấp thuận bàn giao vì thiếu bằng chứng B”. Cần phân biệt việc chọn hướng với việc xác nhận sản phẩm đã sẵn sàng.

Ghi thêm điều gì có thể làm thay đổi lựa chọn: xuất hiện yêu cầu ngoại tuyến, thêm hệ điều hành, tăng nhu cầu dùng chung dữ liệu hoặc thay đổi nhóm chịu trách nhiệm hỗ trợ.

## 8. Sản phẩm mẫu: hồ sơ quyết định cho tiện ích báo cáo ngoại tuyến

### 8.1. Dữ kiện giả định

Một phòng nghiệp vụ có **60 máy Windows x86-64** thuộc một cấu hình do IT quản lý. Nhân viên dùng tiện ích tạo báo cáo từ tệp dữ liệu tổng hợp nội bộ, không sửa dữ liệu dùng chung. Công việc phải hoàn thành khi không có kết nối mạng.

Các dữ kiện tổ chức đã được xác nhận trong tình huống:

- Người dùng không tự quản lý Python hoặc phụ thuộc.
- IT đã nhận trách nhiệm cho cả phương án môi trường Python được quản lý và phương án ứng dụng tự chứa.
- Tổ chức không có nền tảng container được phê duyệt cho nhóm máy này.
- Dịch vụ đặt ngoài mạng có thể tiếp cận khi ngoại tuyến không đáp ứng yêu cầu.
- Hai phương án cục bộ đều dự kiến có cùng giao diện nghiệp vụ; chưa có biên bản tương thích cho bản sản phẩm cụ thể.

Đây là bài tập lựa chọn hình thức bàn giao, không phải hướng dẫn tạo hoặc sử dụng một tệp thực thi.

### 8.2. Lọc điều kiện bắt buộc

| Phương án | Kết quả sơ bộ | Lý do |
| --- | --- | --- |
| Package trong môi trường Python do IT quản lý | Giữ lại để so sánh | Đã có chủ sở hữu môi trường; cần hồ sơ đầy đủ của phương án ngoại tuyến |
| Ứng dụng tự chứa | Giữ lại để so sánh | Phù hợp mô hình cục bộ; cần hồ sơ tương thích của bản cụ thể |
| Container cho máy người dùng | Loại trong tình huống này | Không có nền tảng được phê duyệt và người nhận trách nhiệm tương ứng |
| Dịch vụ ngoài mạng có thể tiếp cận khi ngoại tuyến | Loại trong tình huống này | Không đáp ứng điều kiện làm việc không kết nối |

Kết quả “giữ lại” chưa phải chấp thuận sử dụng. Cả hai phương án vẫn cần bằng chứng về toàn bộ chức năng ngoại tuyến và nhóm máy đã nêu.

### 8.3. So sánh hai phương án còn lại

Quy ước minh họa: điểm từ 1 đến 5, điểm cao hơn là phù hợp hơn; tổng bằng tổng của **trọng số × điểm**. Các điểm dưới đây là đánh giá tạm thời của cuộc thảo luận giả định, không phải kết quả đo hiệu năng hoặc công sức thực tế.

| Tiêu chí | Trọng số | Package do IT quản lý | Ứng dụng tự chứa | Cơ sở đánh giá tạm thời |
| --- | --- | ---: | ---: | --- |
| Phù hợp nhóm máy đích | 0,30 | 4 | 4 | Cùng hướng tới một cấu hình, chưa có bằng chứng đầy đủ nên chưa chấm mức cao nhất |
| Đơn giản hóa bàn giao và hỗ trợ người dùng | 0,25 | 2 | 5 | Nhóm giả định bản tự chứa giảm số khái niệm môi trường cần giải thích khi hỗ trợ |
| Phù hợp cách bảo trì của IT | 0,20 | 4 | 3 | IT đang có quy trình quản lý môi trường Python; phương án còn lại cần nhận thêm trách nhiệm với bundle |
| Phù hợp dữ liệu cục bộ | 0,15 | 5 | 5 | Cả hai cùng đáp ứng thiết kế không chia sẻ dữ liệu của đề bài |
| Công sức trong kỳ bảo trì đầu | 0,10 | 4 | 3 | Dự đoán dựa vào năng lực sẵn có, cần được xác nhận lại |

Tổng trọng số là **1,00**.

- Package: `0,30 × 4 + 0,25 × 2 + 0,20 × 4 + 0,15 × 5 + 0,10 × 4 = 3,65`.
- Ứng dụng tự chứa: `0,30 × 4 + 0,25 × 5 + 0,20 × 3 + 0,15 × 5 + 0,10 × 3 = 4,10`.

**Kết luận có điều kiện:** ưu tiên khảo sát phương án ứng dụng tự chứa. Chưa chấp thuận bàn giao vì chưa có bằng chứng tương thích cho bản sản phẩm cụ thể.

### 8.4. Kiểm tra xem điều gì có thể đảo lựa chọn

Chênh lệch **0,45 điểm** phụ thuộc đáng kể vào giả định hỗ trợ người dùng. Nếu IT chứng minh phương án package được quản lý có mức đơn giản tương đương, điểm tiêu chí đó của package đổi từ 2 lên 5. Tổng của package khi ấy tăng **0,75**, thành **4,40**, cao hơn 4,10.

Vì vậy, cuộc thảo luận nên tập trung xác nhận giả định có ảnh hưởng lớn này, thay vì coi tổng điểm đầu tiên là kết luận khách quan. Nếu thay đổi trọng số, cũng phải giải thích vì sao ưu tiên nghiệp vụ đã thay đổi, không đổi trọng số chỉ để phương án yêu thích thắng.

### 8.5. Hồ sơ đầu ra hoàn chỉnh trên giấy

Sản phẩm của tình huống là **bản ghi quyết định đã điền**, không phải một bản ứng dụng. Mã `QĐ-60` dưới đây chỉ định danh hồ sơ giả định, không định danh bản phần mềm đã tồn tại.

| Trường hồ sơ QĐ-60 | Nội dung quyết định |
| --- | --- |
| Người nhận và công việc | Nhân viên trên 60 máy Windows x86-64 do IT quản lý, tạo báo cáo từ tệp tổng hợp nội bộ; không sửa dữ liệu dùng chung |
| Điều kiện không đánh đổi | Toàn bộ luồng tạo báo cáo phải dùng được khi không có kết nối; người dùng không tự quản lý Python hoặc phụ thuộc |
| Phương án giữ lại | Package trong môi trường do IT quản lý và ứng dụng tự chứa; cả hai còn thiếu bằng chứng tương thích của bản cụ thể |
| Phương án loại | Container cho máy người dùng vì chưa có nền tảng được phê duyệt; dịch vụ bắt buộc ở ngoài mạng có thể tiếp cận khi ngoại tuyến vì vi phạm yêu cầu kết nối |
| Hướng ưu tiên | Khảo sát ứng dụng tự chứa: 4,10 điểm so với 3,65 của package theo trọng số và đánh giá tạm thời tại mục 8.3 |
| Trạng thái | Chưa chấp thuận bàn giao; không được ghi đã hỗ trợ 60 máy khi chưa có hồ sơ bằng chứng gắn với bản ứng dụng cụ thể |
| Trách nhiệm đã biết | IT nhận trách nhiệm cho môi trường Python được quản lý hoặc bản ứng dụng tự chứa, tùy phương án cuối cùng |
| Trách nhiệm cần xác nhận | Phòng nghiệp vụ cần xác nhận đầu mối dữ liệu và tiêu chí báo cáo; IT cần ghi rõ đầu mối tiếp nhận hỗ trợ và thay bản cũ; đây là đề xuất phân công, chưa phải cam kết đã được chấp nhận |
| Bằng chứng còn thiếu | Danh tính bản ứng dụng, danh mục thành phần, phạm vi tính năng ngoại tuyến và biên bản tương thích của nhóm máy; chưa có thì giữ trạng thái chưa xác nhận |
| Điều kiện xem xét lại | Package có mức hỗ trợ đơn giản tương đương; thay nhóm máy; phát sinh dữ liệu dùng chung hoặc thay đổi yêu cầu kết nối |

Ba điểm thiết kế đáng chú ý:

1. **Lọc trước, chấm sau:** container và dịch vụ không phù hợp không được đưa trở lại chỉ vì có điểm ưu tiên mềm cao; điều kiện bắt buộc bảo vệ công việc ngoại tuyến.
2. **Không buộc người dùng quản lý môi trường:** cả hai phương án cục bộ chỉ được giữ lại vì IT đã nhận trách nhiệm tương ứng; thiếu đầu mối này thì lựa chọn chưa hoàn chỉnh.
3. **Giữ trạng thái có điều kiện:** điểm 4,10 là lập luận ưu tiên, không phải bằng chứng tương thích. Việc tách hai loại thông tin ngăn hồ sơ đánh giá bị dùng nhầm như biên bản chấp thuận.

**Nhánh biên:** nếu xuất hiện một máy có kiến trúc khác danh sách ban đầu, không mở rộng cam kết từ 60 máy sang máy mới. Ghi máy đó ngoài phạm vi và yêu cầu đánh giá lại hồ sơ; chưa có bằng chứng thì chưa xác nhận hỗ trợ. Nếu thay đổi định dạng dữ liệu, cũng phải xem lại khả năng đọc của bản cũ trước khi kết luận có thể quay về.

Tiêu chí chấp nhận **hồ sơ trên giấy**, không yêu cầu thao tác phần mềm:

- **Cho trước** dữ kiện 60 máy và điều kiện ngoại tuyến, **khi** rà bảng loại trừ, **thì** mỗi phương án bị loại có lý do gắn với một điều kiện cụ thể.
- **Cho trước** chưa có biên bản tương thích, **khi** đọc phần kết luận, **thì** trạng thái vẫn là chưa chấp thuận bàn giao dù một phương án có điểm cao hơn.
- **Cho trước** máy ngoài phạm vi hoặc dữ liệu thay đổi, **khi** rà điều kiện xem xét lại, **thì** hồ sơ chỉ rõ phần chưa xác nhận, không tự suy rộng cam kết.

## 9. Ba trường hợp khác để tránh áp dụng máy móc

Các trường hợp dưới đây độc lập với ví dụ 60 máy, không cộng dồn người dùng hoặc yêu cầu.

### 9.1. Nhóm phát triển cần dùng lại quy tắc nghiệp vụ

Tám lập trình viên muốn cùng dùng một bộ quy tắc kiểm tra báo cáo trong các chương trình Python khác nhau. Mỗi nhóm đã chịu trách nhiệm cho môi trường của họ.

**Hướng ưu tiên:** package Python, với giao diện sử dụng và phạm vi hỗ trợ được mô tả rõ. Lý do là nhu cầu dùng lại thành phần, không phải giao một ứng dụng hoàn chỉnh. Cần thỏa thuận ai xử lý khi thay đổi package ảnh hưởng chương trình bên nhận.

### 9.2. Nhóm hạ tầng tiếp nhận một thành phần xử lý theo đợt

Nhóm hạ tầng có nền tảng container được phê duyệt, cần tiếp nhận một thành phần tạo báo cáo định kỳ. Không có yêu cầu người dùng gọi trực tiếp qua web.

**Hướng ưu tiên:** xem xét image như đơn vị bàn giao cho bên vận hành. Không cần thêm mô hình dịch vụ chỉ vì đã chọn container. Chủ sở hữu phải bao gồm kết quả xử lý theo đợt và dữ liệu đầu ra.

### 9.3. Nhiều phòng ban cùng dùng một nguồn dữ liệu

Ba trăm người dùng trong mạng nội bộ cần cùng xem trạng thái nghiệp vụ hiện hành. Có nhóm được giao quản lý dịch vụ và dữ liệu; không có yêu cầu làm việc khi mất kết nối với mạng nội bộ.

**Hướng ưu tiên:** xem xét dịch vụ tập trung. Hình thức phần mềm bên trong được quyết định ở bước riêng. Điều cần xác nhận là khả năng tiếp cận, hợp đồng tích hợp, người hỗ trợ và trách nhiệm dữ liệu, không chỉ số lượng người dùng.

## 10. Bằng chứng cần có trong hồ sơ quyết định

Một hồ sơ hữu ích nên trả lời được “dựa vào đâu” cho từng kết luận. Không cần chứa dữ liệu thật hoặc thông tin bí mật để hoàn thành bài học này.

| Nhóm bằng chứng | Nội dung nên ghi | Điều chưa được phép suy ra |
| --- | --- | --- |
| Người dùng và công việc | Vai trò, luồng công việc, điều kiện kết nối | Mọi người dùng đều có cùng trình độ |
| Môi trường | Danh sách nhóm môi trường, phạm vi đã được xác nhận | Một môi trường đại diện cho mọi hệ điều hành |
| Danh tính phần mềm | Mã bản phát hành và danh mục thành phần tương ứng | Tên “bản mới nhất” đủ để truy nguyên |
| Tương thích | Phạm vi đã có bằng chứng và giới hạn chưa xác nhận | Có metadata nghĩa là mọi chức năng đều phù hợp |
| Tích hợp và dữ liệu | Giao diện, định dạng dữ liệu, chủ sở hữu và giới hạn thay đổi | Đổi phiên bản phần mềm sẽ tự giải quyết dữ liệu cũ |
| Bảo trì | Nhóm tiếp nhận hỗ trợ, chính sách phiên bản và thời hạn xem xét lại | Có người viết phần mềm thì tự khắc có người vận hành |
| Pháp lý và thành phần bên thứ ba | Danh mục thành phần, giấy phép và người rà soát nghĩa vụ liên quan | Đổi cách đóng gói làm mất nghĩa vụ sử dụng lại |

Mẫu ghi ngắn có thể là:

> **Quyết định dự kiến:** chọn hình thức nào cho bên nhận nào.  
> **Điều kiện bắt buộc:** những yêu cầu không được đánh đổi.  
> **Phương án bị loại:** lý do cụ thể gắn với dữ kiện.  
> **Cơ sở lựa chọn:** các ưu tiên và bằng chứng hiện có.  
> **Điểm chưa xác nhận:** người chịu trách nhiệm làm rõ và ảnh hưởng đến kết luận.  
> **Quyền sở hữu:** ai quản lý ứng dụng, môi trường, dữ liệu và hỗ trợ.  
> **Xem xét lại khi:** điều kiện làm thay đổi quyết định.

Đây là bản ghi quyết định, không phải bằng chứng một ứng dụng đã được tạo, bàn giao hay đưa vào sử dụng.

## Bài thực hành

Các bài độc lập, theo thứ tự từ làm rõ yêu cầu đến xử lý phạm vi, so sánh định lượng và tổng hợp trách nhiệm. Chỉ viết hồ sơ hoặc bảng trên giấy, không tạo, cài đặt, thực thi hay đưa phần mềm vào sử dụng.

### Bài 1. Phát hiện giả định trước khi chọn

Một nhóm đang cân nhắc ứng dụng xem báo cáo cho người không chuyên kỹ thuật. Người đề xuất nói: “Hãy dùng container vì ứng dụng sẽ giống nhau ở mọi nơi; người dùng có thể tự xử lý phần còn lại”. Đề bài chưa cung cấp danh sách máy đích, yêu cầu ngoại tuyến, nền tảng được chấp thuận hoặc người quản lý dữ liệu.

Không mở dịch vụ thật hoặc thao tác với artifact. Trên giấy, hãy:

1. Nêu bốn câu hỏi cần làm rõ trước khi chọn phương án.
2. Chỉ ra hai giả định chưa có bằng chứng trong lời đề xuất.
3. Chọn một điều kiện bắt buộc có thể loại một phương án và giải thích.
4. Viết hai câu quyết định tạm thời, không biến thông tin chưa biết thành cam kết.
5. Kể tên ba trách nhiệm vẫn cần phân công dù chọn hình thức nào.

### Bài 2. Giới hạn bằng chứng tương thích

Một đơn vị cần tiện ích báo cáo cục bộ cho **22 máy Linux ARM64**, làm việc khi mất kết nối. Người đề xuất đưa một hồ sơ ứng dụng tự chứa chỉ xác nhận phạm vi **Windows x86-64**. Hồ sơ chưa ghi chức năng có cần tra cứu dữ liệu ngoài hay không và chưa mô tả phiên bản định dạng báo cáo. Không có bằng chứng nào khác.

Lập bảng ba dòng cho **môi trường, chức năng ngoại tuyến, định dạng dữ liệu**, mỗi dòng nêu điều đã biết, điều chưa xác nhận và thông tin cần bổ sung. Viết kết luận hai câu phân biệt “chưa có bằng chứng cho phạm vi yêu cầu” với “đã chứng minh không thể hỗ trợ”. Không cộng số máy với tình huống khác trong bài.

### Bài 3. So sánh ưu tiên khi hai phương án ngang điểm

Một nhóm đã xác nhận cả package do IT quản lý và ứng dụng tự chứa đều qua điều kiện bắt buộc. Dùng thang 1–5, điểm cao là phù hợp hơn, với trọng số và điểm giả định độc lập sau:

| Tiêu chí | Trọng số | Package do IT quản lý | Ứng dụng tự chứa |
| --- | ---: | ---: | ---: |
| Phù hợp nhóm máy | 0,50 | 4 | 4 |
| Phù hợp bảo trì | 0,30 | 5 | 3 |
| Đơn giản hỗ trợ người dùng | 0,20 | 2 | 5 |

Tính tổng hai phương án. Sau đó chỉ thay điểm bảo trì của ứng dụng tự chứa từ 3 thành 4, giữ mọi dữ kiện khác, và tính lại. Nộp hai tổng ban đầu, tổng sau thay đổi và một đoạn ngắn giải thích cách ghi quyết định khi ngang điểm cũng như khi giả định mới chưa được xác nhận.

### Bài 4. Tách hình thức bàn giao khỏi trách nhiệm dịch vụ

Một tổ chức có **120 người dùng** cùng xem dữ liệu nghiệp vụ trong mạng nội bộ ổn định; không yêu cầu dùng khi mất kết nối nội bộ. Nhóm vận hành đã nhận trách nhiệm duy trì dịch vụ và nền tảng container được phê duyệt. Nhóm ứng dụng nhận trách nhiệm logic nghiệp vụ; nhóm dữ liệu nhận trách nhiệm dữ liệu dùng chung. Chưa có danh sách bên tích hợp API, phạm vi phiên bản API hoặc đầu mối hỗ trợ tuyến đầu.

Viết hồ sơ ngắn gồm: (a) lựa chọn trên hai trục artifact và mô hình cung cấp chức năng; (b) bảng ít nhất năm trách nhiệm, phân biệt đầu mối đã có với đầu mối còn thiếu; (c) hai điều kiện thông tin cần hoàn thiện trước khi xác nhận phạm vi hỗ trợ. Không suy ra đã sẵn sàng chỉ vì có nền tảng container, không mô tả cấu hình hoặc thao tác dịch vụ thật.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

### Bài 1

1. Có thể hỏi về nhóm máy đích, mức độ cần ngoại tuyến, ai quản lý môi trường tiếp nhận và dữ liệu có dùng chung hay không. Câu hỏi về người hỗ trợ cũng phù hợp nếu làm rõ được trách nhiệm.
2. Chưa có bằng chứng rằng nền tảng tiếp nhận phù hợp ở mọi nơi; chưa có cơ sở cho rằng người dùng có kỹ năng hoặc trách nhiệm quản lý môi trường.
3. Ví dụ: nếu toàn bộ chức năng phải dùng được khi không tiếp cận hệ thống ngoài, dịch vụ chỉ ở hệ thống ngoài đó không đạt. Đây là lý do gắn với yêu cầu, không phải nhận xét rằng mọi dịch vụ đều không dùng được trong mạng nội bộ.
4. Có thể viết: “Chưa chọn hình thức bàn giao vì thiếu thông tin về môi trường và người nhận trách nhiệm. Nếu người dùng cần làm việc tại máy và IT nhận quản lý ứng dụng, sẽ so sánh các phương án cục bộ sau khi xác nhận phạm vi tương thích”.
5. Sửa logic nghiệp vụ, bảo toàn dữ liệu và tiếp nhận hỗ trợ đều cần đầu mối rõ ràng. Cách phân công có thể khác nhau giữa các phương án.

Không có một công nghệ bắt buộc thắng trong bài tập. Một câu trả lời tốt phải phân biệt dữ kiện, giả định và bằng chứng cần bổ sung.

### Bài 2

| Lớp | Điều đã biết | Chưa xác nhận | Thông tin cần bổ sung |
| --- | --- | --- | --- |
| Môi trường | Nhu cầu là Linux ARM64; hồ sơ hiện có chỉ cho Windows x86-64 | Phạm vi yêu cầu có được hỗ trợ không | Hồ sơ gắn bản ứng dụng cụ thể với Linux ARM64; không dùng hồ sơ Windows thay thế |
| Chức năng ngoại tuyến | Công việc phải hoàn thành khi mất kết nối | Toàn bộ luồng có phụ thuộc dữ liệu ngoài không | Danh sách chức năng thiết yếu, phụ thuộc dữ liệu và phạm vi ngoại tuyến được xác nhận |
| Định dạng dữ liệu | Tiện ích tạo báo cáo; chưa ghi phiên bản định dạng | Bên nhận và các bản ứng dụng liên quan có đọc đúng không | Hợp đồng định dạng và phạm vi phiên bản đọc/ghi được xác nhận |

Kết luận: “Chưa xác nhận hỗ trợ nhu cầu 22 máy Linux ARM64 do bằng chứng hiện có chỉ thuộc phạm vi Windows x86-64 và còn thiếu thông tin về ngoại tuyến, định dạng dữ liệu. Khoảng trống này chưa chứng minh phương án ứng dụng tự chứa không thể đáp ứng; quyết định phải giữ có điều kiện đến khi có hồ sơ đúng phạm vi”. Cách viết không biến sự thiếu bằng chứng thành khẳng định kỹ thuật về mọi sản phẩm.

### Bài 3

- Package: `0,50 × 4 + 0,30 × 5 + 0,20 × 2 = 3,90`.
- Ứng dụng tự chứa ban đầu: `0,50 × 4 + 0,30 × 3 + 0,20 × 5 = 3,90`.
- Ứng dụng tự chứa sau thay đổi: `0,50 × 4 + 0,30 × 4 + 0,20 × 5 = 4,20`.

Khi ngang điểm, ghi hai phương án ngang nhau theo mô hình hiện tại và chỉ ra ưu tiên hoặc bằng chứng cần làm rõ, không tự thêm một tiêu chí chỉ để chọn bên yêu thích. Khi giả định bảo trì đổi nhưng chưa được xác nhận, ghi ứng dụng tự chứa dẫn 0,30 điểm **trong nhánh giả định đó**; đây là độ nhạy của quyết định, không phải bằng chứng phương án đã tốt hơn trong thực tế.

### Bài 4

Trục cung cấp chức năng ưu tiên **dịch vụ nội bộ** vì cần dữ liệu chung và có nhóm nhận vận hành. Trục artifact có thể chọn **container image** làm hướng bàn giao cho nhóm vận hành vì nền tảng đã được phê duyệt; hai lựa chọn bổ sung nhau, chưa xác nhận một bản image cụ thể phù hợp.

| Trách nhiệm | Đầu mối theo dữ kiện | Giới hạn cần ghi |
| --- | --- | --- |
| Logic nghiệp vụ | Nhóm ứng dụng | Cần ghi phạm vi phiên bản ứng dụng trong hồ sơ |
| Duy trì dịch vụ | Nhóm vận hành | Không suy ra API đã có hợp đồng hỗ trợ |
| Nền tảng container | Nhóm vận hành | Có nền tảng không chứng minh tương thích của mọi image |
| Dữ liệu dùng chung | Nhóm dữ liệu | Cần ghi định dạng và giới hạn thay đổi dữ liệu |
| Hỗ trợ tuyến đầu | Chưa xác nhận | Phải có đầu mối và cách chuyển vấn đề đến nhóm phù hợp |
| Hợp đồng API với bên tích hợp | Chưa xác nhận đầu mối phối hợp | Cần danh sách bên dùng API và phiên bản họ phụ thuộc |

Hai điều kiện thông tin: hoàn thiện danh sách bên tích hợp cùng phạm vi API và ghi đầu mối hỗ trợ tuyến đầu cùng cách chuyển tiếp. Các điều kiện này bổ sung cho hồ sơ tương thích của bản ứng dụng cụ thể; bài toán chưa cung cấp hồ sơ đó nên không kết luận đã sẵn sàng cung cấp dịch vụ.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa lập luận |
| --- | --- | --- |
| Wheel nào cũng dùng được ở mọi nơi | Chỉ nhìn đuôi tệp, bỏ qua tag và thành phần nhị phân; hứa hỗ trợ môi trường chưa phù hợp | Đọc phạm vi môi trường và bằng chứng của toàn bộ phụ thuộc; ghi Python, ABI và nền tảng đích vào bảng tương thích |
| Người dùng không có Python nên chỉ có thể dùng dịch vụ | Bỏ sót khả năng IT quản lý ứng dụng cục bộ; chọn nhầm dịch vụ khi cần ngoại tuyến | Xem xét cả phương án ứng dụng cục bộ do tổ chức quản lý; so sánh package do IT quản lý và bản tự chứa theo cùng yêu cầu kết nối |
| Một tệp đồng nghĩa với không còn trách nhiệm môi trường | Thành phần nằm trong bundle bị bỏ khỏi kế hoạch cập nhật; bản ứng dụng cũ tồn tại mà không ai duy trì | Xác định thành phần nằm trong bản ứng dụng và ai bảo trì chúng; ghi đầu mối cập nhật thành phần và thay bản cũ |
| Container đồng nghĩa với dịch vụ web | Trộn artifact với mô hình cung cấp chức năng; thêm trách nhiệm dịch vụ không cần thiết cho xử lý theo đợt | Tách đơn vị bàn giao khỏi mô hình cung cấp chức năng; viết hai dòng riêng: image giao cho ai, người dùng nhận kết quả bằng cách nào |
| Có nền tảng chung thì không cần xem tương thích | Bỏ qua khác biệt hệ điều hành, CPU và phụ thuộc ngoài; suy rộng một biến thể thành mọi môi trường | Ghi rõ môi trường tiếp nhận và phạm vi đã được xác nhận; đánh dấu biến thể OS/CPU ngoài hồ sơ là chưa xác nhận |
| Dịch vụ tập trung luôn rẻ hơn | Chỉ nhìn công việc cập nhật tại máy người dùng; bỏ sót công sức vận hành và chi phí gián đoạn | So sánh cùng thời gian và tính cả công sức vận hành, hỗ trợ; ghi phần chưa có dữ kiện thay vì tự gán mức tiết kiệm |
| Có bản phần mềm cũ là quay lại được mọi lúc | Quên dữ liệu hoặc API đã đổi; bản cũ có thể không đọc đúng dữ liệu mới | Xem cả dữ liệu, định dạng và hợp đồng tích hợp; ghi phiên bản đọc/ghi được và phần chưa có bằng chứng trước khi kết luận quay về được |
| Tổng điểm cao có thể bù việc vi phạm yêu cầu | Đánh đổi điều kiện bắt buộc với ưu tiên mềm; phương án thắng điểm nhưng không làm được công việc | Lọc điều kiện bắt buộc trước khi chấm điểm; dùng cột đạt/không đạt/chưa xác nhận riêng, không cộng điều kiện này vào tổng điểm |
| Chưa có bằng chứng vẫn có thể ghi “đã hỗ trợ” | Nhầm dự đoán với xác nhận; người nhận dựa vào cam kết vượt phạm vi thực tế | Ghi “chưa xác nhận” và giới hạn quyết định tương ứng; chỉ rõ bằng chứng còn thiếu và đầu mối cần làm rõ |

## Câu hỏi tự kiểm tra

1. Một ứng dụng HTTP được bàn giao dưới dạng image nhưng người dùng tiếp cận qua trình duyệt. Hai mô tả có mâu thuẫn không? Vì sao?
2. Một wheel có tag phù hợp môi trường đích đã chứng minh toàn bộ chức năng ứng dụng đáp ứng yêu cầu chưa? Tag chưa trả lời phần nào?
3. Vì sao đưa trình thông dịch vào bundle không làm mất trách nhiệm cập nhật phụ thuộc?
4. Một dịch vụ nội bộ có nhất thiết ngừng dùng được khi mất Internet công cộng không? Cần phân biệt những điều kiện kết nối nào?
5. WSGI và ASGI thuộc câu hỏi về định dạng bàn giao hay giao diện ứng dụng với máy chủ? Vì sao chọn một giao diện chưa hoàn thành quyết định phân phối?
6. API trả lời đã nhận yêu cầu tác vụ nền đã chứng minh kết quả nghiệp vụ hoàn tất chưa? Hồ sơ cần nêu thêm trách nhiệm nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không mâu thuẫn: image là đơn vị bàn giao cho bên vận hành, còn trình duyệt tiếp cận chức năng qua mô hình dịch vụ. Hai mô tả thuộc hai trục khác nhau.
2. Không. Tag mô tả một phần tương thích môi trường, không chứng minh chức năng, dữ liệu, mọi phụ thuộc và hợp đồng tích hợp đều đáp ứng yêu cầu; cần bằng chứng của ứng dụng cụ thể.
3. Các thành phần vẫn tồn tại trong bundle và vẫn có vòng đời riêng. Bên cung cấp phải biết bản ứng dụng chứa thành phần nào và ai nhận việc thay bản khi cần cập nhật.
4. Không nhất thiết. Phải phân biệt mất Internet công cộng với mất kết nối mạng nội bộ và xem các phụ thuộc có nằm ngoài mạng còn tiếp cận được không; toàn bộ luồng nghiệp vụ mới quyết định khả năng ngoại tuyến.
5. Đây là giao diện giữa ứng dụng và máy chủ, không phải định dạng artifact. Vẫn cần chốt người nhận, môi trường được hỗ trợ, dữ liệu, khả năng tiếp cận và chủ sở hữu duy trì.
6. Chưa. Tiếp nhận yêu cầu khác hoàn thành kết quả; cần chỉ rõ đầu mối chịu trách nhiệm kết quả cuối cùng, cách người dùng biết kết quả và bên tiếp nhận vấn đề khi yêu cầu chưa hoàn tất.

</details>

## Checklist nghiệm thu

Áp dụng cho hồ sơ lựa chọn trên giấy, không phải xác nhận đã đưa phần mềm vào sử dụng:

- [ ] Ghi rõ người dùng, công việc cần hoàn thành và bên nhận artifact nếu có.
- [ ] Tách đơn vị bàn giao khỏi mô hình cung cấp chức năng trong kết luận.
- [ ] Liệt kê điều kiện bắt buộc; mỗi phương án bị loại có lý do đối chiếu với điều kiện đó.
- [ ] Mô tả yêu cầu kết nối cho toàn bộ luồng, kể cả dữ liệu và thành phần ngoài.
- [ ] Nêu nhóm môi trường đích, các lớp tương thích và giới hạn chưa được xác nhận.
- [ ] Nếu dùng ma trận điểm, tổng trọng số bằng 1 và mỗi điểm có cơ sở hoặc được ghi là giả định.
- [ ] Ghi ảnh hưởng của ít nhất một giả định có thể đảo lựa chọn, không đổi trọng số tùy tiện để tạo bên thắng.
- [ ] Ghi đầu mối cho ứng dụng, môi trường, dữ liệu và hỗ trợ; đánh dấu rõ phần chưa được nhận trách nhiệm.
- [ ] Phân biệt lựa chọn ưu tiên với phạm vi đã có bằng chứng; không ghi “đã hỗ trợ” cho phần chưa xác nhận.
- [ ] Ghi điều kiện xem xét lại khi thay máy đích, dữ liệu, API hoặc người quản lý; xem cả dữ liệu khi bàn về quay về bản cũ.
- [ ] Hồ sơ chỉ dùng dữ kiện giả định của bài, không chứa dữ liệu thật hoặc yêu cầu thao tác phần mềm, công bố hay thiết lập dịch vụ.

## Ghi nhớ

**Điểm cần nhớ:** hãy chọn ranh giới trách nhiệm mà tổ chức có thể duy trì. Người dùng nhận gì, môi trường nào được hỗ trợ, dữ liệu thuộc về ai và bằng chứng nào xác nhận các cam kết đó quan trọng hơn việc chọn công nghệ trông thuận tiện nhất ở thời điểm đầu.

## Tài liệu tham khảo

Các liên kết đã được đối chiếu cho những khái niệm kỹ thuật trong bài. Tài liệu theo nhánh `stable` hoặc `latest` có thể thay đổi; các kết luận hỗ trợ cho một sản phẩm cụ thể cần gắn với phiên bản và bằng chứng của sản phẩm đó.

- [PyPA: Package Formats](https://packaging.python.org/en/latest/discussions/package-formats/): phân biệt sdist và wheel.
- [PyPA: Platform compatibility tags](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/): ý nghĩa các chiều tương thích của wheel.
- [PyPA: Core metadata specifications](https://packaging.python.org/en/latest/specifications/core-metadata/): thông tin yêu cầu về Python và phụ thuộc.
- [PyInstaller: What PyInstaller Does and How It Does It](https://pyinstaller.org/en/stable/operating-mode.html): ví dụ về bundle và ranh giới nền tảng; tài liệu được đối chiếu hiển thị phiên bản 6.22.3.
- [Docker: What is a container?](https://docs.docker.com/learn/content/what-is-a-container/): phân biệt image, container và môi trường chủ.
- [Docker: Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): khái niệm các biến thể nền tảng, chỉ đọc phần giải thích cho bài này.
- [PEP 3333](https://peps.python.org/pep-3333/): giao diện WSGI v1.0.1 giữa ứng dụng và máy chủ.
- [ASGI Specification](https://asgi.readthedocs.io/en/stable/specs/main.html): đặc tả giao diện ASGI 3.0.

Các ma trận, trọng số và tình huống là công cụ phân tích minh họa của bài học, không phải kết luận đo lường hay khuyến nghị do các tài liệu nguồn đưa ra.
