# Phân biệt khoa học máy tính, lập trình, công nghệ thông tin và kỹ nghệ phần mềm

Một ứng dụng đặt hàng có thể chỉ hiện ra một nút **Mua hàng**, nhưng để nút đó hoạt động đúng, nhanh, an toàn và liên tục, người ta phải giải quyết nhiều loại vấn đề khác nhau. Có người nghiên cứu cách tìm và xử lý dữ liệu hiệu quả; có người viết chương trình thực thi các bước; có người thiết kế, kiểm thử và duy trì sản phẩm phần mềm; có người quản lý máy chủ, mạng, tài khoản và khả năng khôi phục khi hệ thống gặp sự cố.

Bốn khái niệm **khoa học máy tính (computer science)**, **lập trình (programming)**, **công nghệ thông tin (information technology, IT)** và **kỹ nghệ phần mềm (software engineering)** mô tả những góc nhìn liên quan nhưng không đồng nhất. Hiểu ranh giới và vùng giao nhau của chúng giúp học đúng kiến thức nền tảng, chọn cách giải quyết vấn đề và cộng tác hiệu quả.

## 1. Bản đồ khái niệm

| Khái niệm | Bản chất | Câu hỏi tiêu biểu | Kết quả thường gặp |
| --- | --- | --- | --- |
| **Khoa học máy tính (CS)** | Ngành nghiên cứu tính toán, thông tin, thuật toán và các hệ thống tính toán | Bài toán có giải được không? Giải thế nào là đúng và hiệu quả? | Mô hình, thuật toán, cấu trúc dữ liệu, chứng minh, kết quả thực nghiệm, cơ chế hệ thống |
| **Lập trình** | Hoạt động diễn đạt giải pháp bằng mã để máy tính thực hiện | Viết chỉ dẫn nào để chương trình xử lý đầu vào và cho ra kết quả mong muốn? | Mã nguồn, chương trình, script, hàm, bản sửa lỗi |
| **Công nghệ thông tin (IT)** | Lĩnh vực ứng dụng, triển khai, tích hợp, quản trị và vận hành hệ thống thông tin | Làm sao để người dùng và tổ chức sử dụng hệ thống ổn định, an toàn, có hỗ trợ? | Hạ tầng, dịch vụ, cấu hình, quyền truy cập, sao lưu, giám sát, quy trình vận hành |
| **Kỹ nghệ phần mềm (SE)** | Ngành áp dụng nguyên lý kỹ thuật để tạo ra và duy trì phần mềm có chất lượng | Làm sao xây dựng sản phẩm đáp ứng yêu cầu, có thể kiểm thử, vận hành, mở rộng và bảo trì? | Thiết kế, mã nguồn, kiểm thử, kiến trúc, pipeline phát hành, tài liệu và sản phẩm được duy trì |

Có thể hình dung:

~~~text
             KHOA HỌC MÁY TÍNH
       Mô hình, logic, dữ liệu, thuật toán
                       |
             Cơ sở để lựa chọn giải pháp
                       v
   LẬP TRÌNH <----> KỸ NGHỆ PHẦN MỀM
   Hiện thực          Thiết kế, kiểm chứng,
   bằng mã            tích hợp, phát hành,
                      bảo trì trong dài hạn
                       |
                       v
             PHẦN MỀM ĐƯỢC VẬN HÀNH
                       ^
                       |
              CÔNG NGHỆ THÔNG TIN
         Hạ tầng, tài khoản, mạng, dữ liệu,
         hỗ trợ, giám sát và khôi phục
~~~

Sơ đồ chỉ thể hiện một cách nhìn. Trên thực tế, CS cũng nghiên cứu hệ điều hành, mạng, cơ sở dữ liệu và bảo mật; SE cũng bao gồm lập trình; IT có thể bao gồm phát triển phần mềm, tự động hóa và thiết kế hệ thống. Một kỹ sư có thể đảm nhận công việc thuộc nhiều nhóm.

**Phân biệt quan trọng:** CS, IT và SE thường được gọi là *lĩnh vực/ngành*, còn lập trình là một *hoạt động/kỹ năng* xuất hiện trong cả ba lĩnh vực ấy. Không nên ép chúng thành bốn nghề tách rời với ranh giới cứng.

## 2. Khoa học máy tính: hiểu bản chất của việc tính toán

CS nghiên cứu cách biểu diễn, biến đổi, lưu trữ và truyền thông tin bằng những quy trình có thể mô tả chính xác. Các câu hỏi cốt lõi không phụ thuộc vào một ngôn ngữ lập trình cụ thể:

- **Bài toán:** Đầu vào là gì, cần đầu ra nào, giả định và ràng buộc nào phải đúng?
- **Tính đúng đắn:** Vì sao một thuật toán luôn cho kết quả hợp lệ trong các trường hợp đã định nghĩa?
- **Hiệu quả:** Khi lượng dữ liệu tăng, thời gian xử lý và bộ nhớ thay đổi ra sao?
- **Giới hạn:** Có vấn đề nào không thể giải bằng thuật toán tổng quát, hoặc chưa biết cách giải hiệu quả?
- **Cơ chế thực thi:** Lệnh và dữ liệu được mã hóa, lưu trong bộ nhớ, chạy trên bộ xử lý và trao đổi qua mạng như thế nào?

### 2.1. Sáu nhóm kiến thức nền tảng

**Tư duy tính toán** giúp phân rã vấn đề lớn thành các phần nhỏ, nhận diện mẫu, trừu tượng hóa chi tiết không cần thiết rồi mô tả các bước giải. Chẳng hạn, muốn tìm sách trong thư viện số, ta xác định khóa tìm kiếm, điều kiện khớp, cách sắp xếp và xử lý trường hợp không có kết quả trước khi bắt tay viết mã.

**Biểu diễn thông tin** trả lời câu hỏi máy tính lưu nội dung dưới dạng gì. Bit có giá trị 0 hoặc 1; byte là nhóm 8 bit; số nguyên, số thực, văn bản Unicode, hình ảnh và âm thanh được biểu diễn theo những quy ước khác nhau. Việc chọn biểu diễn ảnh hưởng trực tiếp đến tính đúng: tiền tệ nên được lưu bằng đơn vị nguyên nhỏ nhất (ví dụ số đồng hoặc số xu, tùy hệ tiền tệ và bài toán), tránh tùy tiện cộng trừ số thực nhị phân khi cần độ chính xác kế toán.

**Logic và tính đúng đắn** dùng mệnh đề, điều kiện, bất biến và suy luận. Ví dụ, một đơn hàng chỉ được xác nhận khi thanh toán hợp lệ và hàng còn khả dụng; các kiểm tra phải được thực hiện tại thời điểm thích hợp để tránh xung đột giữa nhiều yêu cầu đồng thời.

**Thuật toán** là quy trình hữu hạn, có các bước xác định nhằm giải một lớp bài toán. Cùng một yêu cầu tìm kiếm, sắp xếp hoặc phân phối công việc có thể có nhiều thuật toán với đặc tính khác nhau.

**Cấu trúc dữ liệu** tổ chức thông tin cho những thao tác cần thiết: mảng/danh sách phục vụ duyệt theo thứ tự; tập hợp phục vụ kiểm tra thành viên; bảng băm phục vụ ánh xạ khóa; cây và đồ thị mô hình hóa quan hệ; hàng đợi phục vụ xử lý theo thứ tự.

**Độ phức tạp** phân tích tốc độ tăng chi phí theo kích thước đầu vào, thường dùng ký hiệu Big-O. Đây là cách so sánh xu hướng khi dữ liệu lớn, không phải một phép đo thời gian chạy chính xác tính bằng giây.

### 2.2. Ví dụ: tìm một mã sinh viên

Giả sử một hệ thống liên tục phải kiểm tra một mã sinh viên có nằm trong danh sách đã đăng ký hay không.

~~~python
registered_ids = ["SV001", "SV002", "SV003", "SV004"]
target_id = "SV003"

# Duyệt danh sách: chi phí tìm kiếm O(n) trong trường hợp xấu.
found_in_list = target_id in registered_ids

# Tạo tập hợp: chi phí xây dựng O(n) trung bình.
registered_set = set(registered_ids)

# Kiểm tra thành viên: O(1) trung bình với bảng băm.
found_in_set = target_id in registered_set

assert found_in_list == found_in_set
~~~

Nếu chỉ kiểm tra **một lần** trên tập dữ liệu rất nhỏ, việc tạo tập hợp trước có thể tốn công hơn. Nếu phải kiểm tra **rất nhiều lần** trên cùng tập mã, cấu trúc tập hợp thường có lợi hơn, đổi lại cần thêm bộ nhớ. Hiệu năng thực tế còn tùy kích thước dữ liệu, cách băm, chi phí tạo cấu trúc và môi trường chạy.

Đây là tư duy CS: đặt mô hình chi phí, cân nhắc dữ liệu và giải thích lựa chọn. Người lập trình triển khai lựa chọn ấy trong mã; kỹ nghệ phần mềm bổ sung kiểm thử, giám sát và đảm bảo toàn bộ sản phẩm xử lý trường hợp sai; IT giúp môi trường chạy đáp ứng tài nguyên và nhu cầu sử dụng.

### 2.3. CS rộng hơn thuật toán

CS còn nghiên cứu kiến trúc máy tính, trình biên dịch, hệ điều hành, mạng máy tính, cơ sở dữ liệu, an toàn thông tin, tương tác người–máy, trí tuệ nhân tạo và nhiều chủ đề khác. Vì vậy, quan niệm “học CS chỉ là học toán và giải thuật” là thiếu đầy đủ. Phân tích lý thuyết, xây dựng nguyên mẫu, thực nghiệm và nghiên cứu hệ thống đều có chỗ đứng trong ngành.

## 3. Lập trình: chuyển giải pháp thành chỉ dẫn chạy được

Lập trình là quá trình viết, đọc, kiểm tra, chạy và sửa mã nguồn bằng các ngôn ngữ như Python, Java, JavaScript, C hoặc SQL. Một chương trình thường kết hợp **dữ liệu đầu vào**, **quy tắc xử lý**, **trạng thái** và **đầu ra**, đồng thời xử lý những tình huống ngoài luồng thành công.

Ví dụ, yêu cầu: “Tính tổng các khoản tiền của một giỏ hàng và không chấp nhận giá âm.” Một cách hiện thực bằng Python:

~~~python
def total_amount_vnd(prices_vnd: list[int]) -> int:
    """Tính tổng giá theo đơn vị đồng nguyên."""
    if any(price < 0 for price in prices_vnd):
        raise ValueError("Giá tiền không được âm")
    return sum(prices_vnd)


assert total_amount_vnd([12000, 8000, 5000]) == 25000
assert total_amount_vnd([]) == 0
~~~

Đoạn mã trên hoàn thành một nhiệm vụ nhỏ. Tuy nhiên, từ đó đến một dịch vụ bán hàng thực tế vẫn còn nhiều câu hỏi: dữ liệu người dùng có hợp lệ không, hai yêu cầu đồng thời có tính sai không, lỗi được thông báo ra sao, ai có quyền thay giá, mã có được kiểm thử và triển khai an toàn không?

Vì vậy, **biết viết một hàm chạy đúng với ví dụ không tự động có nghĩa là đã tạo được một hệ thống phần mềm đáng tin cậy**. Lập trình là kỹ năng trung tâm trong nhiều công việc, nhưng nó không bao trùm mọi hoạt động nghiên cứu, thiết kế, quản trị hoặc vận hành.

Lập trình cũng không đồng nghĩa với “chỉ gõ mã”. Người lập trình giỏi thường cần làm rõ yêu cầu, đọc mã có sẵn, chia bài toán, gỡ lỗi, phân tích dữ liệu và tự kiểm chứng hành vi. Ngôn ngữ là công cụ; khả năng suy luận và hiểu hệ thống giúp chuyển giữa các công cụ.

## 4. Công nghệ thông tin: làm cho hệ thống phục vụ con người và tổ chức

IT quan tâm đến việc đưa các công nghệ thông tin vào sử dụng thực tế và duy trì dịch vụ hoạt động. Tùy tổ chức, phạm vi IT có thể rất rộng: quản trị máy trạm, tài khoản, mạng nội bộ, máy chủ, hệ thống lưu trữ, dịch vụ đám mây, phần mềm doanh nghiệp, cơ sở dữ liệu, hỗ trợ người dùng, quản trị rủi ro và bảo mật.

Các hoạt động điển hình gồm:

1. **Triển khai và cấu hình:** Cấp máy chủ, hệ điều hành, mạng, tài khoản, quyền truy cập, chứng chỉ và dịch vụ cần thiết.
2. **Vận hành và giám sát:** Theo dõi khả dụng, độ trễ, dung lượng, thông báo lỗi, tải máy chủ và các chỉ báo bất thường.
3. **An toàn và quản trị:** Quản lý danh tính, phân quyền theo nhu cầu, cập nhật bản vá, rà soát cấu hình và bảo vệ thông tin.
4. **Sao lưu và khôi phục:** Thiết kế bản sao dữ liệu, kiểm tra khả năng khôi phục và lập phương án ứng phó sự cố.
5. **Hỗ trợ và cải tiến dịch vụ:** Giúp người dùng giải quyết trục trặc, xử lý yêu cầu thay đổi và giảm lỗi lặp lại bằng tự động hóa.

Ví dụ, khi nhân viên không truy cập được ứng dụng nội bộ, người làm IT có thể kiểm tra tài khoản có bị khóa không, DNS có phân giải đúng không, tuyến mạng có hoạt động không, chứng chỉ có hết hạn không, dịch vụ có đủ tài nguyên không và nhật ký ghi nhận lỗi gì. Nếu phát hiện lỗi nghiệp vụ trong mã, họ phối hợp với đội phát triển để xử lý.

IT thường đánh giá thành công qua **khả năng sử dụng được dịch vụ**, **an toàn**, **thời gian phục hồi**, **chi phí vận hành** và **chất lượng hỗ trợ**, thay vì chỉ đếm số dòng mã đã viết. Hai thuật ngữ hữu ích:

- **RTO (Recovery Time Objective):** Mục tiêu thời gian khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** Mục tiêu mức mất dữ liệu tối đa có thể chấp nhận, đo bằng khoảng thời gian dữ liệu có nguy cơ chưa được khôi phục.

Ví dụ, nếu một cửa hàng yêu cầu RPO là 5 phút, chiến lược sao lưu định kỳ mỗi ngày thường không đủ đáp ứng mục tiêu đó; phải xem xét cơ chế sao lưu, ghi log hoặc sao chép dữ liệu phù hợp và **kiểm tra phục hồi thật sự**.

Lưu ý: IT **không chỉ là sửa máy tính hoặc cài phần mềm**. Một số vai trò IT chuyên sâu vào hạ tầng mạng, quản trị nền tảng, bảo mật, dữ liệu, kiến trúc và tự động hóa. Các tên gọi như system administrator, network engineer, cloud engineer, IT operations và IT support phản ánh những mảng công việc khác nhau.

## 5. Kỹ nghệ phần mềm: xây sản phẩm vận hành được và có thể duy trì

Kỹ nghệ phần mềm (SE) áp dụng các nguyên tắc kỹ thuật vào **toàn bộ vòng đời phần mềm**. Mục tiêu không chỉ có chức năng đúng hôm nay, mà còn là hệ thống đáp ứng yêu cầu, có chất lượng phù hợp, có thể thay đổi và vận hành trong bối cảnh người dùng thực.

Một vòng đời thường có các hoạt động liên kết, có thể lặp lại nhiều lần:

| Hoạt động | Câu hỏi cần trả lời | Bằng chứng hoặc sản phẩm |
| --- | --- | --- |
| Khám phá yêu cầu | Ai sử dụng, cần làm gì, trường hợp thất bại nào phải xử lý? | Yêu cầu, tiêu chí chấp nhận, ràng buộc |
| Thiết kế | Dữ liệu đi đâu, thành phần giao tiếp thế nào, đánh đổi nào hợp lý? | Mô hình dữ liệu, API, quyết định kiến trúc |
| Hiện thực | Viết mã và tích hợp theo hợp đồng đã thống nhất thế nào? | Mã nguồn, cấu hình, thay đổi được xem xét |
| Kiểm chứng | Làm sao phát hiện hành vi sai và ngăn lỗi tái xuất hiện? | Unit test, integration test, kiểm thử tình huống |
| Phát hành | Thay đổi đến môi trường sử dụng bằng cách nào an toàn? | Bản phát hành, pipeline CI/CD, kế hoạch rollback |
| Quan sát và bảo trì | Khi hệ thống gặp sự cố hoặc yêu cầu đổi, tìm và sửa ra sao? | Log, metric, cảnh báo, tài liệu, bản vá |

Các thuộc tính chất lượng phải được cân bằng theo mục tiêu: **đúng chức năng, bảo mật, độ tin cậy, hiệu năng, khả năng bảo trì, khả năng mở rộng, khả năng sử dụng và chi phí**. Không phải sản phẩm nào cũng cần kiến trúc phức tạp; mức độ kỹ nghệ phải tương xứng với quy mô và hậu quả khi hệ thống lỗi.

### 5.1. Ví dụ: ngăn đơn hàng bị tạo hai lần

Người dùng có thể bấm **Mua hàng** hai lần, ứng dụng có thể tự gửi lại yêu cầu khi mạng chập chờn, và hai khách có thể cùng mua món hàng cuối cùng. Một hàm “trừ tồn kho” chạy đúng trong điều kiện bình thường chưa giải quyết được toàn bộ tình huống.

Một thiết kế kỹ nghệ phần mềm cần đặt ra các **bất biến** và trường hợp kiểm thử:

- Tồn kho không được âm do hai giao dịch đồng thời.
- Một yêu cầu mua hàng được gửi lại bằng cùng khóa định danh không được vô tình tạo hai đơn.
- Việc ghi đơn và cập nhật tồn kho phải có quy tắc nhất quán; lỗi giữa các bước phải được xử lý.
- Người dùng nhận thông báo phản ánh trạng thái thực; không khẳng định thanh toán thành công khi chưa có bằng chứng.
- Có cách phát hiện, truy vết và khôi phục khi một phần hệ thống không đáp ứng.

Khung xử lý ở mức ý tưởng:

~~~text
Nhận yêu cầu mua có mã định danh yêu cầu.
Xác thực người dùng và kiểm tra dữ liệu đầu vào.
Trong phạm vi giao dịch dữ liệu phù hợp:
    Bảo đảm mã yêu cầu không bị xử lý trùng.
    Chỉ giảm tồn kho nếu còn đủ số lượng.
    Tạo bản ghi đơn hàng nhất quán với việc giảm kho.
Nếu giao dịch thất bại: hủy thay đổi và trả lỗi phù hợp.
Nếu thành công: trả kết quả có thể truy vết.
Với thanh toán/dịch vụ bên ngoài: thiết kế cơ chế phối hợp
và phục hồi riêng, vì giao dịch DB đơn lẻ không bao trùm chúng.
~~~

Trong sản phẩm thật, cần sử dụng các ràng buộc duy nhất, giao dịch, cơ chế kiểm soát đồng thời và xử lý retry phù hợp; không thể thay chúng bằng một lệnh “kiểm tra rồi cập nhật” tùy ý. SE còn phải quyết định triển khai, kiểm thử tải, logging và quy trình xử lý sự cố.

Lập trình hiện thực các bước. CS cung cấp mô hình trạng thái, thuật toán, tính đồng thời và tính đúng. IT phối hợp bảo đảm cơ sở dữ liệu, hạ tầng, phân quyền và quy trình phục hồi hoạt động như thiết kế.

## 6. Một hành động của người dùng qua bốn góc nhìn

Xét ứng dụng quản lý thư viện cho phép người dùng tìm và mượn sách.

### 6.1. Dữ liệu đi qua hệ thống như thế nào?

~~~text
[Người dùng nhập tên sách]
            |
            v
[Ứng dụng gửi yêu cầu qua mạng]
            |
            v
[Máy chủ nhận và kiểm tra quyền]
            |
            v
[Chương trình thực hiện truy vấn]
            |
            v
[Cơ sở dữ liệu trả kết quả]
            |
            v
[Ứng dụng hiển thị danh sách sách]
~~~

Bên dưới sơ đồ đơn giản này có nhiều lớp. Tên miền có thể được phân giải bằng DNS; kết nối truyền dữ liệu qua các giao thức mạng, thường được bảo vệ bằng TLS; hệ điều hành quản lý tiến trình, bộ nhớ và tài nguyên; chương trình thực hiện quy tắc nghiệp vụ; cơ sở dữ liệu dùng cấu trúc lưu trữ và chỉ mục để truy xuất; hệ thống ghi log và metric để người vận hành theo dõi.

**Không phải mỗi hộp tương ứng với một nghề.** Một kỹ sư phần mềm có thể cấu hình hệ thống, người làm IT có thể viết script, và nhà nghiên cứu CS có thể xây nguyên mẫu. Bảng dưới mô tả câu hỏi chủ đạo của mỗi góc nhìn trong cùng ví dụ:

| Góc nhìn | Câu hỏi khi xây tìm kiếm sách |
| --- | --- |
| CS | Biểu diễn tên sách và từ khóa ra sao? Tìm kiếm chính xác hay gần đúng? Chọn thuật toán/chỉ mục nào, chi phí tăng theo dữ liệu thế nào? |
| Lập trình | Đọc chuỗi tìm kiếm, kiểm tra dữ liệu, gọi truy vấn, biến đổi kết quả và hiển thị bằng mã gì? |
| SE | API có hợp đồng rõ chưa? Kiểm thử từ nhập liệu đến kết quả thế nào? Xử lý lỗi, phân quyền, thay đổi schema và triển khai ra sao? |
| IT | Máy chủ, mạng, cơ sở dữ liệu, danh tính và sao lưu có sẵn sàng? Phát hiện gián đoạn, đo tài nguyên và khôi phục dịch vụ thế nào? |

### 6.2. Khi có sự cố, cách suy luận cũng khác nhau

Giả sử việc tìm sách trở nên chậm vào giờ cao điểm. Một quy trình hợp tác hợp lý là:

1. **Xác định triệu chứng:** Ghi lại thời gian, lượng yêu cầu, phần trăm lỗi và bước nào chậm; tách vấn đề mạng, ứng dụng và cơ sở dữ liệu bằng dữ liệu quan sát.
2. **Phân tích nguyên nhân:** Truy vấn có quét toàn bộ bảng không? Thuật toán có lặp lại công việc thừa không? Máy chủ có thiếu bộ nhớ hoặc kết nối DB không? Có thay đổi nào vừa triển khai?
3. **Đề xuất giải pháp có đánh đổi:** Thêm chỉ mục có thể tăng tốc đọc nhưng tốn dung lượng và chi phí cập nhật; lưu cache có thể nhanh hơn nhưng gây dữ liệu cũ; thêm máy chủ có thể hỗ trợ tải nhưng không sửa được lỗi truy vấn.
4. **Kiểm chứng:** Thử với dữ liệu và mức tải đại diện, so sánh trước/sau, kiểm tra tính đúng, sau đó theo dõi trong vận hành.

CS giúp giải thích nguyên nhân thuật toán và dữ liệu; người lập trình tạo thay đổi cụ thể; SE tổ chức thử nghiệm, kiểm thử và triển khai; IT cung cấp thông tin hạ tầng và vận hành. Phân công thực tế thay đổi theo cấu trúc nhóm.

## 7. Phân biệt bằng mục tiêu và tiêu chí thành công

Một đoạn chương trình có thể **chạy được** nhưng chưa **đúng**: nó trả kết quả sai khi danh sách rỗng. Nó có thể đúng trong thử nghiệm nhưng chưa **an toàn**: chấp nhận thao tác của người không có quyền. Nó có thể an toàn nhưng chưa **đáp ứng vận hành**: ngừng hoạt động mỗi khi mất một máy chủ. Nó cũng có thể chạy ổn định nhưng **khó bảo trì**: mỗi thay đổi nhỏ làm phát sinh lỗi ở chức năng khác.

Đây là lý do bốn góc nhìn cần bổ sung cho nhau:

- **Đúng theo mô hình bài toán:** Đặc tả rõ, lập luận được tính đúng và giới hạn thuật toán — một phần trọng tâm CS.
- **Chạy được theo chỉ dẫn:** Mã biến dữ liệu đầu vào thành kết quả, có xử lý tình huống cơ bản — trọng tâm hoạt động lập trình.
- **Đúng ở cấp sản phẩm:** Nhiều thành phần phối hợp, có kiểm thử và cơ chế thay đổi an toàn — trọng tâm SE.
- **Dùng được trong điều kiện thực:** Tài nguyên, danh tính, mạng, sao lưu, hỗ trợ và khả năng phục hồi được duy trì — trọng tâm IT.

Đây là các góc nhìn để phân tích trách nhiệm, không phải cách chấm điểm hoặc xếp hạng giá trị giữa các lĩnh vực.

## 8. Những nhầm lẫn thường gặp

**“Học khoa học máy tính tức là học một ngôn ngữ lập trình.”** Ngôn ngữ là phương tiện thử nghiệm và triển khai ý tưởng. Các khái niệm như logic, cấu trúc dữ liệu, độ phức tạp và hệ điều hành vẫn có giá trị khi công nghệ cụ thể thay đổi.

**“Biết lập trình là đủ để làm kỹ nghệ phần mềm.”** Một sản phẩm có nhiều người sử dụng cần quản lý yêu cầu, thiết kế giao tiếp, kiểm thử, kiểm soát phiên bản, bảo mật, khả năng quan sát và bảo trì. Lập trình là phần thiết yếu nhưng chưa đầy đủ.

**“IT chỉ làm helpdesk hoặc sửa máy tính.”** IT còn bao gồm quản trị hệ thống, mạng, dịch vụ đám mây, vận hành dữ liệu, bảo mật, tự động hóa và hỗ trợ các hoạt động trọng yếu của tổ chức.

**“CS chỉ nghiên cứu lý thuyết; SE chỉ thực hành.”** CS có các nhánh hệ thống và thực nghiệm rất thực tế; SE cũng dùng mô hình, phương pháp định lượng và nghiên cứu thực nghiệm. Sự khác biệt nằm ở trọng tâm câu hỏi, không phải tách tuyệt đối lý thuyết và ứng dụng.

**“Mọi tổ chức đều phân vai giống nhau.”** Tên vị trí như developer, software engineer, IT engineer, SRE, DevOps engineer hoặc platform engineer được dùng khác nhau theo tổ chức. Cần đọc trách nhiệm thực tế và kết quả công việc, không suy toàn bộ chuyên môn từ chức danh.

**“Hệ thống chậm thì chỉ cần máy chủ mạnh hơn.”** Nguyên nhân có thể là thuật toán, truy vấn, thiết kế giao tiếp, cấu hình hoặc nút thắt tài nguyên. Tăng phần cứng không luôn giải quyết được gốc rễ và có thể làm chi phí tăng vô ích.

## 9. Liên hệ với lộ trình học khoa học máy tính nền tảng

Để hiểu cách chương trình vận hành trên hệ điều hành, mạng và cơ sở dữ liệu, nên xây kiến thức theo quan hệ phụ thuộc thay vì học các tên công nghệ rời rạc:

| Kiến thức | Câu hỏi học tập | Ứng dụng trong dự án |
| --- | --- | --- |
| Tư duy tính toán, logic | Bài toán có những trạng thái, điều kiện và bất biến nào? | Đặc tả quy tắc mượn/trả sách |
| Biểu diễn thông tin | Số, ký tự, ngày giờ và mã định danh được lưu như thế nào? | Chọn kiểu dữ liệu, tránh sai khi so sánh hoặc tính toán |
| Thuật toán và cấu trúc dữ liệu | Cần thao tác gì nhiều nhất, chi phí tăng ra sao? | Tra cứu sách, phát hiện trùng, xếp hàng chờ |
| Lập trình và kiểm thử | Làm sao biến mô hình thành chương trình có thể kiểm chứng? | Viết hàm, API, test trường hợp biên |
| Hệ điều hành và kiến trúc máy | Chương trình dùng CPU, bộ nhớ, tệp và tiến trình thế nào? | Giải thích lỗi tài nguyên, đồng thời, đầu vào/đầu ra |
| Mạng máy tính | Gói tin và yêu cầu đi đâu, thất bại tại bước nào? | Gọi API, timeout, xác thực, bảo vệ kết nối |
| Cơ sở dữ liệu | Lưu, truy vấn và cập nhật dữ liệu nhất quán ra sao? | Thiết kế bảng, khóa, giao dịch, chỉ mục |
| Thiết kế và vận hành phần mềm | Làm thế nào thay đổi hệ thống có kiểm soát? | Test tự động, phát hành, log, giám sát, sao lưu |

Trong lộ trình này, **CS cung cấp mô hình và cơ chế nền tảng**. Lập trình cho phép thử nghiệm chúng. Kỹ nghệ phần mềm biến các thử nghiệm thành sản phẩm có cấu trúc và vòng đời. IT tạo và duy trì môi trường phục vụ người dùng.

### 9.1. Bài tập tích hợp: hệ thống mượn sách nhỏ

Đặt yêu cầu: mỗi cuốn sách có mã duy nhất, một cuốn chỉ có thể được một người mượn tại một thời điểm, và cần lưu lịch sử mượn trả.

**Bước 1 — Mô hình hóa (CS).** Xác định các thực thể Sách, Người mượn, Lượt mượn; các trạng thái sẵn có/đang mượn; bất biến “số lượt mượn đang hoạt động của một bản sách không vượt quá một”. Phân biệt *tựa sách* và *bản sách vật lý* để tránh coi nhiều bản sao là cùng một đối tượng.

**Bước 2 — Chọn cấu trúc dữ liệu (CS).** Nếu cần tìm bản sách theo mã trong bộ nhớ, cân nhắc bảng ánh xạ mã → bản sách. Nếu dữ liệu lưu bền trong DB, phân tích việc dùng khóa chính và chỉ mục, không giả định mọi truy vấn đều nhanh như truy xuất bộ nhớ.

**Bước 3 — Hiện thực (lập trình).** Viết hàm mượn, trả, tìm kiếm, kiểm tra mã không tồn tại và từ chối mượn khi không còn bản sách. Thêm các trường hợp thử cho thao tác lặp lại.

**Bước 4 — Thiết kế sản phẩm (SE).** Xác định API, thông báo lỗi, quyền người dùng, ràng buộc dữ liệu, trường hợp hai người mượn cùng lúc, kiểm thử tích hợp và cách nâng cấp schema.

**Bước 5 — Vận hành (IT).** Cấu hình môi trường chạy, lưu nhật ký, phân quyền kết nối DB, sao lưu và thử phục hồi. Định nghĩa cách phát hiện hệ thống không phục vụ được yêu cầu.

Từ một dự án nhỏ, người học nhận ra các câu hỏi thuộc bốn nhóm có thể xuất hiện đồng thời; điều quan trọng là biết đang giải quyết *loại vấn đề nào* và cần bằng chứng gì để kết luận đã giải quyết.

## 10. Tự kiểm tra hiểu biết

**Tình huống A:** Hệ thống phải tìm một mã trong hàng triệu bản ghi nhiều lần mỗi giây. Cần cân nhắc chỉ mục, cấu trúc dữ liệu và độ phức tạp. Góc nhìn nào nổi bật?

**Tình huống B:** Một lập trình viên viết hàm nhập mã sách, gọi API và hiển thị trạng thái mượn. Đây là hoạt động gì?

**Tình huống C:** Hai người cùng đặt mượn bản sách cuối cùng khiến dữ liệu bị sai. Nhóm cần quy tắc đồng thời, giao dịch, kiểm thử và kế hoạch phát hành bản vá. Góc nhìn nào nổi bật?

**Tình huống D:** Người dùng không thể đăng nhập vì quyền truy cập hoặc cấu hình dịch vụ bị lỗi; cần kiểm tra hệ thống danh tính, nhật ký và khôi phục dịch vụ. Góc nhìn nào nổi bật?

**Đáp án và lý do:**

- **A — CS:** Phân tích bài toán, thuật toán, cấu trúc dữ liệu và độ phức tạp. Khi triển khai vẫn cần lập trình và đo đạc thực nghiệm.
- **B — Lập trình:** Viết mã cụ thể thực hiện hành vi. Chất lượng toàn bộ chức năng vẫn liên quan SE.
- **C — SE:** Bảo đảm tính đúng và khả năng duy trì ở cấp hệ thống; cần kiến thức CS về đồng thời và có thể cần IT hỗ trợ vận hành.
- **D — IT:** Quản trị danh tính, cấu hình và vận hành dịch vụ; nếu nguyên nhân là lỗi mã, phối hợp với đội phát triển.

### Câu hỏi suy ngẫm

1. Vì sao thuật toán có độ phức tạp tốt hơn chưa chắc chạy nhanh hơn với mọi đầu vào? Hãy xét chi phí khởi tạo, bộ nhớ và quy mô dữ liệu.
2. Một chức năng chạy đúng ở máy cá nhân nhưng lỗi trên máy chủ sản xuất có thể do những lớp nào: mã, hệ điều hành, mạng, cơ sở dữ liệu, cấu hình và quyền?
3. Nếu một ứng dụng giữ được dịch vụ hoạt động nhưng đôi khi ghi sai số dư, liệu chỉ số “uptime cao” có đủ để gọi sản phẩm là tốt không? Cần thêm điều kiện về tính đúng dữ liệu và kiểm chứng giao dịch.

## 11. Kết luận: học cách đặt đúng câu hỏi

Khi gặp một vấn đề máy tính, hãy lần lượt hỏi: **Bài toán và mô hình tính toán là gì?** (CS); **Làm sao diễn đạt giải pháp để máy chạy?** (lập trình); **Làm sao xây và thay đổi sản phẩm đáng tin cậy?** (SE); **Làm sao triển khai, bảo vệ và duy trì dịch vụ cho người dùng?** (IT).

Bốn câu hỏi không loại trừ nhau. Từ một phép tìm kiếm đơn giản đến hệ thống giao dịch, kiến thức về tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp kết nối trực tiếp với cách mã chạy trên hệ điều hành, đi qua mạng, truy cập cơ sở dữ liệu và phục vụ bài toán thực tế. Nhận biết góc nhìn đang sử dụng là bước đầu để học sâu hơn và chọn giải pháp đúng với nhu cầu.