# Nguồn dữ liệu chính thức của hồ sơ, đăng ký, điểm và công nợ

> **Trọng tâm bài học:** Chọn nguồn có thẩm quyền cho từng hồ sơ, lần đăng ký, kết quả và nghĩa vụ tài chính rồi gắn mọi quyết định với đúng phiên bản và mốc dữ liệu. **Nguyên tắc cốt lõi:** Bản sao nhận mới hơn không tự trở thành sự thật mới hơn; bên tiêu thụ chỉ sử dụng căn cứ hợp lệ, không tự sửa nguồn để làm quyết định học vụ thuận tiện.

## Mục tiêu học tập

- Phân định đơn vị sở hữu, nơi ghi nhận chính thức và bản sao cho từng nhóm thuộc tính giáo dục.
- Định danh riêng học phần, lớp học phần, kỳ học, lần đăng ký, lần thi và quyết định công nhận để không ghép nhầm lịch sử.
- Lập bộ căn cứ liên nguồn cho một quyết định đăng ký theo đúng chương trình, chính sách và thời điểm.
- Kiểm chứng xử lý thông điệp lặp, sai thứ tự, nguồn chưa đủ bằng chứng và dữ liệu chậm đồng bộ.
- Thiết kế đầu ra đối soát có trách nhiệm xử lý, bằng chứng đóng và phạm vi dữ liệu tối thiểu cho bên nhận.

## 1. Bài toán liên thông: cùng một sinh viên nhưng nhiều sự thật khác nhau

Trong phân tích nghiệp vụ giáo dục, “dữ liệu chính thức” không đơn giản là dữ liệu đang hiển thị trên cổng sinh viên. Một kết quả học tập có thể xuất hiện đồng thời trong hệ thống thi, sổ điểm, LMS và kho báo cáo; một khoản tiền có thể đã được cổng thanh toán tiếp nhận nhưng chưa được phân bổ để cấn trừ nghĩa vụ học phí.

Nếu không xác định nguồn chính thức theo từng loại dữ liệu, hệ thống dễ mắc các lỗi sau:

- Cho đăng ký học phần dựa trên điểm đang chấm, chưa được công bố.
- Từ chối điều kiện tiên quyết vì chưa nhận được quyết định công nhận tín chỉ.
- Hiển thị “đăng ký thành công” khi sinh viên mới có tên trong danh sách chờ.
- Ghi nhận học phí đã hết nợ từ thông báo giao dịch thành công nhưng chưa xử lý việc hoàn tiền hoặc phân bổ sai kỳ.
- Xóa kết quả cũ sau phúc khảo, làm mất căn cứ của quyết định học vụ trước đó.
- Xét tốt nghiệp bằng chương trình mới nhất thay vì chương trình áp dụng cho khóa của sinh viên.

Bài học thuộc phạm vi **BUSINESS_DOMAIN_EDUCATION**, tập trung vào nguồn chính thức của hồ sơ, đăng ký, điểm và công nợ xuyên suốt tuyển sinh, nhập học, học tập và xét tốt nghiệp. Mục tiêu là xác định **ai có quyền xác lập sự thật nghiệp vụ, sự thật đó áp dụng cho đối tượng nào, có hiệu lực khi nào và được truyền sang hệ thống khác như thế nào**.

> Các tên cơ sở, mã chương trình, ngưỡng điểm và quy tắc dưới đây đều là dữ kiện giả định để học tập. Khi phân tích triển khai thật, phải thay bằng quy định đã được phê duyệt của đúng cơ sở đào tạo và đúng phiên bản chính sách; không coi ví dụ là quy chế chung.

## 2. Nguồn chính thức được xác định theo phạm vi, không theo tên phần mềm

### 2.1. Bốn vai trò cần phân biệt

| Vai trò | Ý nghĩa trong nghiệp vụ giáo dục | Ví dụ |
| --- | --- | --- |
| Đơn vị sở hữu nghiệp vụ | Chịu trách nhiệm về ý nghĩa và quy trình xác lập dữ liệu | Phòng đào tạo quản lý đăng ký; đơn vị tài chính quản lý khoản phải thu |
| Hệ thống ghi nhận chính thức | Nơi lưu bản ghi có thẩm quyền trong phạm vi đã xác định | Phân hệ đăng ký lưu lần đăng ký đã xác nhận |
| Nơi tiếp nhận hoặc tạo dữ liệu ban đầu | Khởi tạo đề nghị, bằng chứng hoặc kết quả sơ bộ | Cổng tuyển sinh nhận hồ sơ; giảng viên nhập điểm |
| Bản sao phục vụ sử dụng | Nhận dữ liệu để hiển thị, dạy học, phân tích hoặc báo cáo | LMS, cổng sinh viên, kho dữ liệu |

Một hệ thống có thể giữ nhiều vai trò, nhưng không vì thế mà mọi trường dữ liệu trong hệ thống đều có cùng thẩm quyền. LMS có thể là nguồn chính thức của thời điểm nộp bài theo quy trình của trường, nhưng không mặc nhiên là nguồn chính thức của điểm học phần cuối cùng.

“Chính thức” cũng không đồng nghĩa với “đang có hiệu lực”. Một sổ điểm chính thức vẫn phải lưu kết quả đã bị thay thế; bên sử dụng cần lấy đúng bản có hiệu lực hoặc đúng bản tại thời điểm quyết định cần kiểm tra.

### 2.2. Đơn vị phân định thẩm quyền

Thay vì ghi “SIS là nguồn chính thức của mọi dữ liệu sinh viên”, hãy phân định ít nhất theo:

- Cơ sở đào tạo, phân hiệu hoặc đơn vị quản lý có liên quan.
- Loại đối tượng: hồ sơ ứng viên, hồ sơ sinh viên, lần đăng ký, lần thi, khoản phải thu.
- Nhóm thuộc tính hoặc sự kiện: thông tin pháp lý đã xác minh, địa chỉ liên hệ tự khai, điểm công bố, giao dịch tiền.
- Trạng thái nghiệp vụ: nháp, được duyệt, có hiệu lực, bị hủy, được thay thế.
- Thời kỳ và phiên bản chính sách áp dụng.
- Quy trình được phép sửa và người được phép phê duyệt.

Ví dụ, địa chỉ liên hệ do sinh viên cập nhật có thể có hiệu lực ngay theo chính sách của trường; thay đổi họ tên trên văn bằng có thể phải qua quy trình xác minh riêng. Hai dữ liệu đều thuộc hồ sơ nhưng không nhất thiết dùng cùng luồng xác nhận.

### 2.3. Ma trận nguồn chính thức tối thiểu

Bảng sau là một phương án giả định. Tên đơn vị và cách phân quyền phải được xác nhận lại ở từng cơ sở.

| Miền dữ liệu | Bản ghi chính thức | Đơn vị chịu trách nhiệm giả định | Nguồn sơ bộ hoặc bản sao không đủ để quyết định |
| --- | --- | --- | --- |
| Tuyển sinh | Hồ sơ ứng viên đã xác minh, quyết định tuyển sinh | Bộ phận tuyển sinh | Tệp đăng ký chưa kiểm tra, danh sách truyền thông |
| Hồ sơ sinh viên | Hồ sơ được tạo khi nhập học và các thay đổi được duyệt | Bộ phận quản lý người học | Hồ sơ ứng viên cũ, tài khoản LMS |
| Chương trình áp dụng | Gán sinh viên/khóa vào phiên bản chương trình và quyết định ngoại lệ | Phòng đào tạo | Danh mục học phần mới nhất trên website |
| Đăng ký | Từng lần đăng ký và các chuyển trạng thái được xác nhận | Bộ phận đăng ký của phòng đào tạo | Lượt bấm trên giao diện, giỏ chọn, danh sách LMS |
| Lịch học | Lịch lớp học phần và các thay đổi đã ban hành | Bộ phận xếp lịch | Lịch cá nhân đã đồng bộ trước lần đổi phòng hoặc đổi giờ |
| Thi và điểm | Lần thi; điểm được duyệt/công bố; quyết định điều chỉnh | Đơn vị khảo thí/đào tạo theo phân quyền | Điểm nháp, ảnh chụp bảng điểm, điểm LMS chưa chốt |
| Công nhận tín chỉ | Quyết định công nhận và kết quả quy đổi có hiệu lực | Đơn vị có thẩm quyền học vụ | Bảng điểm ngoài trường chưa được xét |
| Công nợ | Khoản phải thu, phân bổ thanh toán, điều chỉnh và hoàn trả được ghi nhận | Đơn vị tài chính | Biên lai tải lên, trạng thái từ trình duyệt, tổng tiền trong báo cáo cũ |

Ma trận cần chỉ rõ thêm **mã nguồn**, **khóa định danh**, **điều kiện trở thành chính thức**, **cách sửa sai** và **cách đối soát**. Đó là phần còn thiếu nếu chỉ có sơ đồ các phần mềm kết nối với nhau.

## 3. Định danh đúng đối tượng trước khi truyền dữ liệu

### 3.1. Những đối tượng không được gộp

| Đối tượng | Câu hỏi trả lời | Ví dụ giả định |
| --- | --- | --- |
| Học phần | Nội dung học thuật nào, theo phiên bản nào? | HP-210, phiên bản học phần 3 |
| Lớp học phần | Đợt tổ chức dạy cụ thể nào? | LHP-210-01 tại cơ sở A |
| Kỳ học | Học tập/ghi nhận kết quả trong kỳ nào? | HK1-2027 |
| Lần đăng ký | Sinh viên đã yêu cầu hoặc được xác nhận tham gia lần nào? | REG-0081, REG-0094 |
| Lần thi | Sinh viên tham dự/lập kết quả đánh giá trong đợt thi nào? | EXA-0007 |
| Kết quả học phần | Kết quả học thuật đã được ghi nhận theo quy tắc nào? | RESULT-0032 |
| Quyết định công nhận tín chỉ | Căn cứ nào cho phép dùng kết quả khác thay thế yêu cầu chương trình? | CR-0012 |

Một học phần có nhiều lớp học phần trong cùng kỳ. Một sinh viên có thể tạo nhiều lần đăng ký cho cùng học phần qua các kỳ hoặc sau khi đã hủy lần trước. Một lần đăng ký có thể liên quan nhiều thành phần đánh giá và nhiều lần thi theo chính sách. **Lần thi bổ sung không mặc nhiên là lần đăng ký học lại**.

Nếu liên thông chỉ bằng cặp “mã sinh viên + mã học phần”, dữ liệu học lại có thể ghi đè kết quả trước, hoặc điểm thi lại bị gắn vào sai lần đăng ký.

### 3.2. Định danh và ánh xạ giữa hệ thống

Hợp đồng dữ liệu nên giữ:

- Mã cơ sở đào tạo và mã định danh nội bộ ổn định của sinh viên.
- Mã học phần cùng phiên bản; mã lớp học phần cùng kỳ học.
- Mã lần đăng ký, mã lần thi, mã kết quả, mã khoản phải thu.
- Mã bản ghi nguồn và mã hệ thống nguồn.
- Ánh xạ sang mã của hệ thống nhận, kèm trạng thái và lịch sử ánh xạ.

Không dùng họ tên, email hoặc số giấy tờ làm khóa liên thông duy nhất. Những thông tin đó có thể thay đổi, trùng hoặc có yêu cầu hạn chế sử dụng. Với chuyển ngành, chuyển cơ sở hoặc nhập học lại, phải xác định trường giữ nguyên định danh người học hay tạo định danh quan hệ học tập mới; không tự suy ra chỉ từ mã sinh viên giống nhau.

Ánh xạ phải trả lời được: “SV-0042 tại cơ sở A trong quan hệ đào tạo hiện tại có đúng là tài khoản LMS-771 không?”. Nếu chưa chắc chắn, giữ bản ghi ở trạng thái cần xử lý, không ghép theo tên gần giống.

## 4. Hồ sơ: từ ứng viên trúng tuyển đến sinh viên có chương trình áp dụng

### 4.1. Chuyển giai đoạn không phải sao chép không điều kiện

Hồ sơ ứng viên và hồ sơ sinh viên phục vụ hai giai đoạn nghiệp vụ khác nhau:

1. Tuyển sinh xác nhận danh tính, điều kiện và kết quả tuyển sinh.
2. Nhập học xác nhận việc người học thực sự nhập học theo quy trình của trường.
3. Hệ thống quản lý sinh viên tạo quan hệ đào tạo: khóa, ngành, cơ sở, hình thức đào tạo, trạng thái học.
4. Phòng đào tạo gán phiên bản chương trình áp dụng và các quyết định điều chỉnh có liên quan.

“Trúng tuyển” không tự động có nghĩa là “đang học”. “Có tài khoản” không có nghĩa là đã hoàn tất nhập học. “Đã nộp tiền” cũng không tự động chứng minh tất cả điều kiện nhập học đã được hoàn thành.

Mỗi bước cần một trạng thái rõ ràng và căn cứ xác nhận. Hệ thống nhận chỉ chuyển trạng thái khi sự kiện đúng loại, đúng thẩm quyền và đúng sinh viên.

### 4.2. Chương trình áp dụng là dữ liệu nền cho quyết định học vụ

Cần phân biệt ba bản ghi:

- **Phiên bản chương trình**: học phần bắt buộc, nhóm tự chọn, số tín chỉ và các quan hệ điều kiện.
- **Gán chương trình cho khóa hoặc nhóm sinh viên**: xác định phạm vi áp dụng và thời điểm hiệu lực.
- **Quyết định cá biệt**: chuyển chương trình, miễn học, công nhận tín chỉ, thay thế học phần hoặc ngoại lệ được duyệt.

Chỉ có mã khóa là chưa đủ nếu trong khóa có nhiều ngành hoặc lộ trình. Chỉ có mã ngành là chưa đủ nếu các khóa học các phiên bản chương trình khác nhau.

Ví dụ, sinh viên thuộc khóa K2026, ngành CNTT, chương trình CT-CNTT-2026.v2 không được kiểm tra điều kiện tiên quyết bằng CT-CNTT-2027.v1 chỉ vì đó là phiên bản mới nhất trong danh mục. Nếu sinh viên chuyển sang phiên bản mới, cần bản ghi quyết định chuyển và thời điểm hiệu lực.

## 5. Đăng ký: nguồn chính thức phải lưu được quyết định và thứ tự chuyển trạng thái

### 5.1. Một yêu cầu gửi thành công chưa phải một suất học đã được giữ

Trong liên thông, nên phân biệt các trạng thái theo quy định của trường, chẳng hạn:

- Đã tiếp nhận yêu cầu.
- Chờ kiểm tra hoặc chờ xử lý.
- Trong danh sách chờ.
- Đã xác nhận đăng ký.
- Bị từ chối, có mã lý do.
- Đã hủy hoặc đã rút sau xác nhận.

Không đồng nhất “HTTP thành công”, “đã gửi yêu cầu” hay “đã nhận sự kiện” với “đã xác nhận đăng ký”. Đây là các mức hoàn thành khác nhau.

Đối với tranh suất cuối, chỉ nguồn quản lý đăng ký có thẩm quyền xác nhận việc phân bổ suất. Cổng sinh viên và LMS không được tự xác nhận suất từ số chỗ trống mà chúng đã đọc trước đó.

### 5.2. Quyết định đăng ký phụ thuộc nhiều nguồn

Sơ đồ sau đặt quyền xác nhận suất tại nguồn đăng ký; các nguồn khác cung cấp căn cứ trong đúng phạm vi, không thay nhau quyết định.

```mermaid
flowchart TD
    A["Nhận yêu cầu và xác định đúng người học"] --> B["Lấy quan hệ đào tạo và chương trình áp dụng"]
    B --> C["Lấy kết quả chính thức hoặc công nhận đúng phạm vi"]
    C --> D["Đối chiếu lịch và các đăng ký còn hiệu lực"]
    D --> E["Lấy kết luận tài chính và mốc đối soát"]
    E --> F{"Căn cứ bắt buộc đầy đủ và đủ mới?"}
    F -->|Chưa đủ| G["Chờ xác minh, giao đúng chủ nguồn"]
    G -->|Có căn cứ hợp lệ| B
    F -->|Đã đủ| H{"Thỏa điều kiện theo chính sách?"}
    H -->|Không| I["Ghi lý do từ chối và bằng chứng"]
    H -->|Có| J["Nguồn đăng ký quyết định phân bổ suất"]
    J --> K{"Đã xác nhận suất?"}
    K -->|Chưa| L["Giữ hoặc xếp chờ theo chính sách"]
    L -->|Được mời nhận suất| B
    K -->|Đã xác nhận| M["Lưu lần đăng ký, bản và căn cứ"]
    M --> N["Phát kết quả cho bên nhận được phép"]
    N --> O["Đối soát quyền LMS và kết quả tiếp nhận"]
```

Một quyết định thường cần tập hợp dữ liệu sau:

| Dữ kiện cần kiểm tra | Nguồn cần hỏi | Điểm cần giữ trong dấu vết quyết định |
| --- | --- | --- |
| Sinh viên được phép đăng ký | Hồ sơ/quan hệ đào tạo | Trạng thái, thời điểm hiệu lực |
| Học phần thuộc lộ trình phù hợp | Chương trình áp dụng | Mã và phiên bản chương trình, quyết định ngoại lệ |
| Đủ điều kiện tiên quyết | Kết quả chính thức và công nhận tín chỉ | Kết quả được sử dụng, phiên bản quy tắc |
| Không trùng lịch bị cấm | Lịch chính thức và các đăng ký có hiệu lực | Phiên bản lịch, tập lớp được đối chiếu |
| Không vượt giới hạn học tập | Đăng ký và chính sách học vụ | Khối lượng đã tính, cách tính |
| Đáp ứng điều kiện tài chính | Công nợ/trạng thái hạn chế do tài chính cung cấp | Trạng thái và mốc đối soát có liên quan |
| Còn suất hoặc được vào danh sách chờ | Nguồn quản lý lớp và đăng ký | Kết quả phân bổ, thứ tự chờ nếu được phép công bố |

Nguồn đăng ký **sở hữu kết quả quyết định đăng ký**, nhưng không được tự sửa điểm, tự tạo quyết định công nhận tín chỉ hay tự thay công nợ để làm cho yêu cầu hợp lệ.

Khi dữ liệu bắt buộc chưa sẵn sàng hoặc quá cũ so với ngưỡng đã thỏa thuận, kết quả cần là “chưa đủ dữ liệu để quyết định”, “đang xác minh” hoặc một hành vi khác đã được trường phê duyệt. Không tùy tiện coi giá trị thiếu là “không nợ”, “không trùng lịch” hoặc “chưa đạt”.

### 5.3. Kiểm tra lịch và giữ suất phải có mốc quyết định

Giả sử cổng sinh viên thấy một chỗ trống lúc 09:00, còn yêu cầu được xử lý lúc 09:02. Một sinh viên khác có thể đã nhận chỗ đó. Thông tin lúc 09:00 chỉ là thông tin tham khảo, không phải cam kết.

Cũng vậy, đăng ký hợp lệ theo lịch phiên bản 4 có thể bị ảnh hưởng khi lịch được đổi sang phiên bản 5. Không nên sửa ngầm dấu vết cũ thành “đã kiểm tra phiên bản 5”. Cần giữ căn cứ ban đầu, ghi nhận thay đổi lịch, phát hiện các đăng ký bị ảnh hưởng và xử lý theo chính sách của cơ sở.

Danh sách chờ là một đối tượng nghiệp vụ riêng: cần biết yêu cầu nào, cho lớp nào, theo chính sách ưu tiên nào, còn hiệu lực không. Việc được mời nhận suất có thể vẫn cần xác nhận và kiểm tra lại điều kiện; không giả định mọi trường tự chuyển danh sách chờ thành đăng ký.

## 6. Điểm: tách bằng chứng đánh giá, điểm chính thức và kết quả được dùng trong học vụ

### 6.1. Ba lớp dữ liệu

1. **Bằng chứng đánh giá**: bài làm, điểm thành phần, điểm lần thi, trạng thái vắng thi hoặc xử lý bất thường.
2. **Kết quả đã chốt/công bố**: điểm học phần được xác lập theo quy trình của trường.
3. **Kết quả được sử dụng cho một mục đích học vụ**: điều kiện tiên quyết, tích lũy, tính trung bình hoặc xét tốt nghiệp theo phiên bản chính sách tương ứng.

Ba lớp có quan hệ nhưng không đồng nhất. Điểm cao nhất của các lần thi không mặc nhiên là điểm được dùng để tính tích lũy. Điểm đã công bố cũng không tự chứng minh học phần đó thỏa mãn yêu cầu của mọi phiên bản chương trình.

### 6.2. Học lại và thi lại

Để liên thông chính xác, cần lưu liên kết:

- Lần đăng ký hiện tại gắn với lớp học phần nào và kỳ học nào.
- Các lần thi thuộc lần đăng ký nào, loại thi nào theo chính sách.
- Kết quả học phần được hình thành từ các thành phần/lần thi nào.
- Kết quả nào được chọn để sử dụng cho từng mục đích.
- Chính sách lựa chọn áp dụng cho cơ sở, chương trình/khóa và thời kỳ nào.

Nếu sinh viên học lại ở kỳ sau, phải giữ lịch sử lần đăng ký trước. Việc kết quả mới thay thế một kết quả cũ trong phép tính không có nghĩa là bản ghi lịch sử cũ bị xóa.

### 6.3. Phúc khảo và điều chỉnh điểm

Một chuỗi hợp lệ có thể là:

1. RESULT-0032 phiên bản 1 được công bố.
2. Sinh viên nộp yêu cầu phúc khảo; yêu cầu đang xử lý.
3. Đơn vị có thẩm quyền ban hành kết quả xử lý.
4. Nếu có thay đổi, nguồn điểm tạo phiên bản mới hoặc bản điều chỉnh có liên kết với bản cũ.
5. Các bên nhận cập nhật và xác định quyết định học vụ nào cần xem xét lại.

“Đang phúc khảo” không tự động biến điểm cũ thành điểm mới. Cần xác nhận chính sách quy định điểm cũ vẫn có hiệu lực, bị tạm treo hay chỉ bị hạn chế sử dụng cho một số mục đích.

Nếu điều chỉnh xảy ra sau khi sinh viên đã đăng ký học phần tiếp theo, không để bên tích hợp tự hủy đăng ký bằng suy luận riêng. Nguồn điểm thông báo sự thay đổi; đơn vị học vụ xử lý quyết định bị ảnh hưởng theo chính sách đã phê duyệt.

### 6.4. Công nhận tín chỉ không phải sửa bảng điểm nguồn

Kết quả học ở nơi khác là bằng chứng đầu vào. Quyết định công nhận phải xác định ít nhất:

- Người học và chương trình áp dụng.
- Nguồn kết quả gốc và căn cứ xác minh.
- Học phần/nhóm yêu cầu được công nhận hoặc được thay thế.
- Số tín chỉ, cách quy đổi và phạm vi sử dụng.
- Có được dùng cho điều kiện tiên quyết, tính trung bình và xét tốt nghiệp hay không.
- Người/đơn vị phê duyệt, phiên bản chính sách và thời điểm hiệu lực.

Không tự tạo một điểm giả trong học phần nội bộ chỉ để hệ thống đăng ký vượt qua kiểm tra tiên quyết. Hệ thống học vụ phải đọc được quyết định công nhận cùng phạm vi tác dụng của nó.

## 7. Công nợ: phân biệt nghĩa vụ, dòng tiền và quyết định hạn chế học vụ

### 7.1. Các bản ghi cần tách biệt

| Bản ghi | Ý nghĩa | Không được suy diễn thành |
| --- | --- | --- |
| Khoản phải thu | Nghĩa vụ được xác lập cho người học, khoản mục, kỳ hoặc hoạt động | Tiền đã thu |
| Giao dịch thanh toán | Sự kiện tiếp nhận tiền theo một kênh | Mọi khoản nợ đều đã được thanh toán |
| Phân bổ thanh toán | Gắn tiền vào khoản phải thu cụ thể | Không còn khoản nợ nào ở kỳ khác |
| Điều chỉnh/miễn/giảm | Thay đổi nghĩa vụ theo căn cứ được duyệt | Một giao dịch tiền mới |
| Hoàn trả/đảo giao dịch | Hoàn hoặc hủy tác dụng của dòng tiền đã ghi nhận | Có thể xóa lịch sử giao dịch |
| Trạng thái hạn chế tài chính | Kết luận theo chính sách về tác động lên một hoạt động | Mọi hoạt động học vụ đều bị cấm |

Một sinh viên có thể có tiền chưa phân bổ và vẫn còn khoản phải thu quá hạn. Một khoản phí của kỳ sau có thể chưa đến hạn. Vì vậy, tổng số dư đơn giản không đủ để quyết định được đăng ký, nhận kết quả hoặc xét tốt nghiệp.

### 7.2. Nguồn nào xác nhận “đã thanh toán”?

Cổng thanh toán xác nhận những gì thuộc giao dịch ở kênh của nó. Nguồn tài chính của trường xác nhận việc tiếp nhận, hạch toán/phân bổ và tác động lên nghĩa vụ theo quy trình được phê duyệt.

Sinh viên quay lại trang “thanh toán thành công” không phải bằng chứng đủ để tự mở khóa đăng ký. Cần có dữ liệu đáng tin cậy từ kênh thanh toán và kết quả xử lý của hệ thống tài chính. Khi hai bên chưa khớp, hiển thị trạng thái trung gian rõ ràng, không bắt sinh viên trả lại chỉ vì giao diện chưa cập nhật.

Đối với tích hợp học vụ, có thể cung cấp trạng thái tối thiểu như “không hạn chế đăng ký”, “hạn chế đăng ký”, “đang xác minh”, kèm mã căn cứ và mốc dữ liệu. Không nhất thiết gửi toàn bộ chi tiết giao dịch cho LMS hoặc cổng dạy học.

### 7.3. Hủy đăng ký và học phí là hai luồng có liên hệ

Một lần đăng ký bị hủy không mặc nhiên xóa khoản phải thu. Chính sách hoàn/thu học phí có thể phụ thuộc thời điểm rút, loại lớp, số buổi đã học và quyết định ngoại lệ.

Nguồn đăng ký phát sinh sự kiện hủy có căn cứ. Nguồn tài chính áp dụng đúng phiên bản chính sách để điều chỉnh nghĩa vụ, ghi nhận kết quả và trả trạng thái xử lý. Phải đối soát các trường hợp “đã hủy đăng ký nhưng chưa tính lại phí”, thay vì để mỗi bên tự sửa dữ liệu của bên kia.

## 8. Hợp đồng liên thông phải mang cả ý nghĩa và mốc dữ liệu

### 8.1. Các nhóm thông tin tối thiểu

Không phải thông điệp nào cũng chứa mọi trường, nhưng thiết kế phải trả lời được các nhóm câu hỏi sau:

| Nhóm thông tin | Câu hỏi cần trả lời |
| --- | --- |
| Nguồn và thẩm quyền | Cơ sở nào, hệ thống nào phát hành, loại bản ghi nào? |
| Định danh | Sinh viên, lớp, kỳ, lần đăng ký/lần thi/khoản phải thu nào? |
| Trạng thái | Đây là đề nghị, kết quả đã duyệt hay bản bị thay thế? |
| Phiên bản bản ghi | Bản cập nhật này đứng trước hay sau bản nào của cùng đối tượng? |
| Mốc thời gian | Xảy ra khi nào, có hiệu lực khi nào, được phát hành và tiếp nhận khi nào? |
| Căn cứ chính sách | Quyết định dựa vào chương trình và quy tắc phiên bản nào? |
| Truy vết | Có thể lần về bản ghi nguồn và yêu cầu nghiệp vụ nào? |
| Khả năng xử lý lại | Nhận lại cùng thông điệp có tạo thêm bản đăng ký hoặc khoản thu không? |

Thời điểm nhận muộn hơn không chứng minh bản ghi mới hơn về nghiệp vụ. Một thông điệp cũ có thể được gửi lại sau khi sự cố kết nối đã được khắc phục.

### 8.2. Ví dụ thông điệp kết quả đăng ký

Ví dụ rút gọn dưới đây minh họa ngữ nghĩa, không phải chuẩn tích hợp bắt buộc:

```json
{
  "eventId": "EV-REG-0081-2",
  "eventType": "RegistrationConfirmed",
  "schemaVersion": "1",
  "institutionId": "EDU-A",
  "sourceSystem": "REGISTRY",
  "registrationId": "REG-0081",
  "recordRevision": 2,
  "studentId": "SV-0042",
  "courseId": "HP-210",
  "courseVersion": "3",
  "sectionId": "LHP-210-01",
  "termId": "HK1-2027",
  "status": "CONFIRMED",
  "effectiveAt": "2027-08-20T09:02:00+07:00",
  "publishedAt": "2027-08-20T09:02:03+07:00",
  "decisionContext": {
    "curriculumAssignmentId": "CA-0042",
    "curriculumVersion": "CT-CNTT-2026.v2",
    "registrationPolicyVersion": "DK-A-2027.1",
    "timetableRevision": "4",
    "academicEvidenceRef": "CHECK-077",
    "financeClearanceRef": "FC-091"
  }
}
```

Các mã CHECK-077 và FC-091 phải dẫn tới bằng chứng có thể kiểm tra, không chỉ là nhãn không có dữ liệu phía sau. Ví dụ, CHECK-077 xác định kết quả học tập/công nhận tín chỉ đã được dùng và mốc hiệu lực; FC-091 xác định kết luận tài chính và mốc đối soát.

Bên nhận cần phân biệt phiên bản **hợp đồng thông điệp** với phiên bản **bản ghi**, **chương trình** và **chính sách**. Bốn loại phiên bản này giải quyết bốn vấn đề khác nhau, không dùng thay thế cho nhau.

### 8.3. Quy tắc xử lý lặp, sai thứ tự và sửa sai

- Nhận lại cùng eventId: không tạo thêm hiệu ứng nghiệp vụ.
- Nhận bản ghi revision thấp hơn bản đã có: không ghi đè trạng thái mới bằng trạng thái cũ.
- Thiếu chuỗi hoặc thiếu đối tượng liên quan: đưa vào diện cần bổ sung/đối soát, không tự bịa quan hệ.
- Dữ liệu bị điều chỉnh: giữ liên kết tới bản trước, lý do và căn cứ phê duyệt.
- Thông điệp có nội dung mâu thuẫn với cùng mã/phiên bản: báo lỗi dữ liệu nguồn; không âm thầm chọn bản đến sau.
- Nguồn ngừng đáp ứng: áp dụng cách xử lý đã được trường phê duyệt cho từng hoạt động, đồng thời hiển thị độ mới của dữ liệu khi cần.

Một số lỗi cần sửa ánh xạ hoặc phát lại thông điệp; lỗi khác cần quyết định nghiệp vụ mới. Việc phân biệt hai loại này giúp tránh biến thao tác vận hành tích hợp thành quyền sửa điểm, sửa nợ hoặc cấp suất học.

## 9. Sản phẩm mẫu: liên thông đăng ký, điểm và công nợ có căn cứ

### 9.1. Bối cảnh giả định đã chốt để phân tích

Cơ sở đào tạo **EDU-A** áp dụng các dữ kiện sau cho tình huống này:

- Sinh viên SV-0042 thuộc khóa K2026, ngành CNTT, được gán CT-CNTT-2026.v2 bằng CA-0042.
- Chương trình này yêu cầu HP-110 đạt từ 5,0 để học HP-210. Quyết định công nhận tín chỉ chỉ thay thế điều kiện đó khi ghi rõ phạm vi thay thế.
- Chính sách đăng ký DK-A-2027.1 không cho phép đăng ký hai lớp có giờ học trùng nhau. Suất được xác lập tại nguồn đăng ký; danh sách chờ chưa được coi là đăng ký.
- Chính sách điểm DIEM-A-2027.1 quy định điểm công bố vẫn có hiệu lực khi đang phúc khảo; bản điều chỉnh có hiệu lực khi quyết định mới được ban hành.
- Chính sách tài chính TC-A-2027.1 chỉ hạn chế đăng ký khi còn khoản phải thu quá hạn thuộc diện hạn chế. Trạng thái đang xác minh chưa đủ để nguồn đăng ký xác nhận đăng ký.
- Lớp LHP-210-01 của HP-210, kỳ HK1-2027, lịch phiên bản 4 học thứ Ba 08:00–10:00, còn một suất.
- Nếu mời sinh viên từ danh sách chờ, DK-A-2027.1 yêu cầu kiểm tra lại điều kiện ở thời điểm xác nhận suất.

Các chính sách này chỉ dùng trong ví dụ. Không suy rộng sang cơ sở khác, khóa khác hoặc phiên bản khác.

### 9.2. Các nhánh kiểm tra độc lập

Các hàng dưới đây là những nhánh độc lập để kiểm tra thiết kế, không cộng dồn thành một hồ sơ sinh viên duy nhất.

| Nhánh | Dữ kiện bổ sung | Cách xác định sự thật chính thức |
| --- | --- | --- |
| A. Điểm chưa chốt | LMS hiển thị HP-110 = 7,0; sổ điểm chính thức vẫn là 4,0 | Dùng kết quả chính thức 4,0; không lấy LMS để vượt tiên quyết |
| B. Công nhận tín chỉ | Không có điểm HP-110 nội bộ; CR-0012 đã được duyệt, thay thế HP-110 cho CA-0042 và cho phép dùng làm tiên quyết | Dùng quyết định CR-0012 cùng chương trình áp dụng; không tạo điểm nội bộ giả |
| C. Trùng lịch | SV-0042 đã xác nhận lớp LHP-300-02 học thứ Ba 09:00–11:00 cùng thời gian hiệu lực | Đối chiếu đăng ký đang hiệu lực và lịch chính thức; trùng lịch theo DK-A-2027.1 |
| D. Tranh suất cuối | SV-0042 và SV-0043 cùng đủ điều kiện; nguồn đăng ký đã cấp suất còn lại cho SV-0043 | SV-0042 không được xác nhận chỉ vì bản sao còn hiển thị một suất; xử lý chờ theo chính sách |
| E. Danh sách chờ | SV-0042 được xếp chờ; sau đó có chỗ nhưng xuất hiện lớp khác trùng lịch | Kiểm tra lại điều kiện trước khi xác nhận; thông báo có suất không tự trở thành đăng ký |
| F. Học lại | SV-0042 có kết quả không đạt ở REG-0009 kỳ trước, nay đăng ký lại cùng HP-210 | Tạo/lưu lần đăng ký mới riêng; giữ kết quả cũ; áp dụng chính sách chọn kết quả đúng phiên bản |
| G. Phúc khảo | HP-110 công bố 4,0; đang phúc khảo; sau đó quyết định điều chỉnh thành 6,0 có hiệu lực | Trước quyết định vẫn dùng 4,0 theo DIEM-A-2027.1; sau quyết định dùng bản có hiệu lực khi đánh giá lại |
| H. Thanh toán chậm đồng bộ | Cổng thanh toán báo thành công; tài chính còn “đang xác minh” cho khoản quá hạn | Chưa xác nhận đủ điều kiện tài chính; đưa yêu cầu vào trạng thái chờ xác minh, không tự xóa nợ |

Mỗi quyết định cần giữ tham chiếu nguồn và mốc kiểm tra. Việc kết quả cuối cùng là “được đăng ký” không làm mất nhu cầu giải thích **vì sao được**, tương tự việc bị từ chối phải giải thích được **vì sao và theo chính sách nào**.

### 9.3. Xét tốt nghiệp là bên tiêu thụ nhiều nguồn, không là nơi sửa dữ liệu nguồn

Khi dùng dữ liệu liên thông cho xét tốt nghiệp, cần chốt phạm vi quyết định:

- Phiên bản chương trình áp dụng và các điều chỉnh cá biệt.
- Các kết quả được công nhận và quy tắc chọn kết quả học lại.
- Các quyết định công nhận tín chỉ có hiệu lực.
- Trạng thái quan hệ đào tạo và các điều kiện học vụ khác của trường.
- Kết luận tài chính cho đúng hoạt động xét tốt nghiệp theo chính sách của cơ sở.
- Mốc dữ liệu được dùng để lập danh sách và xử lý thay đổi sau mốc đó.

Nếu phát hiện thiếu tín chỉ do ánh xạ sai học phần, nguồn xét tốt nghiệp không tự sửa điểm hoặc thêm quyết định công nhận. Cần chuyển về đúng đơn vị sở hữu, sửa có căn cứ, rồi đánh giá lại trường hợp bị ảnh hưởng.

### 9.4. Bộ kết quả LT-01 từ yêu cầu đến quyền vào lớp

Đây là **một ca độc lập**, không cộng dồn các nhánh A–H. Giữ EDU-A, SV-0042, CA-0042, CT-CNTT-2026.v2 và các chính sách ở mục 9.1. Bổ sung giả định: hồ sơ đang học đã được xác minh; CR-0012 có hiệu lực, thay thế HP-110 và cho phép dùng làm tiên quyết cho CA-0042; không có đăng ký đang hiệu lực trùng lịch phiên bản 4; FC-091 của nguồn tài chính kết luận không hạn chế đăng ký và còn đủ mới lúc đánh giá. Khi nguồn đăng ký xử lý, suất cuối vẫn còn và được chính nguồn đó xác nhận cho SV-0042. Các bằng chứng đều nằm trong phạm vi người xử lý được phép đọc.

**Trình tự tạo kết quả.** Nguồn đăng ký tiếp nhận yêu cầu LT-01, kiểm tra căn cứ của các nguồn, lưu CHECK-077 tham chiếu CR-0012 rồi xác nhận REG-0081 revision 2. Sự kiện EV-REG-0081-2 ở mục 8.2 được phát tới LMS. LMS đối chiếu ánh xạ người học và lớp, áp dụng đúng trạng thái xác nhận, trả bằng chứng đã tiếp nhận. Đối soát cuối xác nhận một lần đăng ký có hiệu lực và một quyền tham gia lớp tương ứng; không tạo điểm HP-110 nội bộ để làm cho tiên quyết đạt.

| Thành phần của phiếu LT-01 | Đầu ra và căn cứ phải giữ |
|---|---|
| Phạm vi hồ sơ | EDU-A; SV-0042; quan hệ đang học; CA-0042; khóa K2026; CT-CNTT-2026.v2 |
| Đối tượng đăng ký | HP-210 phiên bản 3; LHP-210-01; HK1-2027; REG-0081 revision 2 |
| Tiên quyết | Đạt bằng CR-0012 đã duyệt, đúng phạm vi CA-0042 và được dùng thay HP-110; CHECK-077 lưu căn cứ, không suy ra có điểm HP-110 |
| Lịch | Phiên bản 4, thứ Ba 08:00–10:00; tập đăng ký của SV-0042 được đối chiếu không có lớp đang hiệu lực trùng lịch |
| Tài chính | FC-091: không hạn chế đăng ký theo TC-A-2027.1, lưu mốc đối soát đủ mới và nguồn xác nhận; không xuất toàn bộ giao dịch |
| Quyết định tại nguồn | REG-0081 = CONFIRMED, hiệu lực 2027-08-20 09:02:00 +07:00; DK-A-2027.1; suất cuối được nguồn đăng ký cấp cho SV-0042 |
| Phát và tiếp nhận | EV-REG-0081-2, schemaVersion 1, recordRevision 2; phát lúc 09:02:03 +07:00; LMS lưu kết quả áp dụng theo định danh sự kiện và ánh xạ đã xác minh |
| Kết quả đối soát | Một lần đăng ký REG-0081 có hiệu lực, một quyền LMS cho đúng người và LHP-210-01; gửi lại cùng sự kiện không tạo quyền hoặc đăng ký thứ hai |
| Dấu vết đóng | Người/đơn vị thực hiện, bản nguồn đã dùng, mốc đánh giá, kết quả gửi/nhận và xác nhận đối soát; mỗi bên chỉ sửa dữ liệu thuộc quyền mình |

Không có mốc tiếp nhận LMS cụ thể trong đầu vào: hồ sơ thật phải lấy mốc quan sát từ bên nhận, không gán bằng thời điểm phát 09:02:03. “Đã gửi” chỉ là một chặng; ca này chỉ hoàn tất khi đã có bằng chứng quyền LMS khớp nguồn.

**Ba lựa chọn thiết kế và lý do:**

1. **Phân định theo đối tượng và quyền, không theo nhãn SIS/LMS.** Nguồn đăng ký xác nhận suất, nguồn điểm/công nhận xác nhận tiên quyết, tài chính xác nhận hạn chế. Giữ ranh giới này ngăn LMS tự tạo REG-0081 hoặc nguồn đăng ký tự sửa nợ.
2. **Giữ riêng bản ghi, hiệu lực và thời điểm giao nhận.** Revision 2 xác định quan hệ với bản cũ của REG-0081; effectiveAt xác định hiệu lực nghiệp vụ; publishedAt và thời điểm nhận giải thích độ trễ. Một lần gửi lại bản revision 1 lúc muộn hơn không có quyền đảo kết quả revision 2.
3. **Chuyển kết luận đủ dùng và tham chiếu được phân quyền.** LMS nhận quyền vào lớp từ đăng ký xác nhận, không cần toàn bộ công nợ hoặc hồ sơ phúc khảo. Đường truy vết vẫn cho người có nhiệm vụ xác minh FC-091 và CHECK-077 mà không nhân bản hồ sơ nhạy cảm.

**Nhánh ngoại lệ.** Nếu FC-091 chỉ còn “đang xác minh” hoặc đã quá ngưỡng độ mới, không dùng kết luận cũ để xác nhận: giữ yêu cầu chờ, giao tài chính làm rõ và kiểm lại trước quyết định. Nếu trong lúc xử lý nguồn đăng ký đã cấp suất cuối cho SV-0043, kết luận đủ điều kiện của SV-0042 không tạo ra suất; giữ chờ theo DK-A-2027.1. Nếu nhận cùng EV-REG-0081-2 nhưng payload mâu thuẫn với bản đã lưu, bên nhận giữ bằng chứng, báo chủ nguồn xử lý và không chọn nội dung đến sau chỉ vì đến muộn hơn.

## 10. Đối soát và xử lý sai lệch giữa các nguồn

### 10.1. Đối soát theo câu hỏi nghiệp vụ

| Sai lệch | Cần so sánh | Đơn vị chủ trì giả định | Kết quả mong đợi |
| --- | --- | --- | --- |
| Có trên LMS, không có đăng ký xác nhận | Mã sinh viên, lớp, lần đăng ký, revision, trạng thái | Đăng ký phối hợp quản trị LMS | Xác minh bản ghi; đồng bộ lại hoặc thu hồi quyền vào lớp theo kết quả |
| Sổ điểm đã chỉnh, cổng sinh viên chưa đổi | Mã kết quả, bản điều chỉnh, mốc hiệu lực, tiến độ nhận | Đơn vị quản lý điểm | Bản sao phản ánh đúng bản có hiệu lực, giữ lịch sử |
| Đã nhận tiền nhưng vẫn bị hạn chế | Giao dịch, khoản phải thu, phân bổ, mốc đối soát | Tài chính | Xác định tiền chưa phân bổ, cập nhật thiếu hay khoản nợ khác |
| Đã hủy lớp nhưng học phí chưa đổi | Lần đăng ký, thời điểm hủy, chính sách thu/hoàn | Tài chính phối hợp đào tạo | Có kết quả tính lại hoặc lý do không điều chỉnh |
| Tiên quyết không khớp | Gán chương trình, kết quả chính thức, công nhận tín chỉ | Học vụ | Sửa nguồn sai hoặc ánh xạ sai; có quyết định đánh giá lại nếu cần |
| Hai mã nguồn cùng trỏ vào một người | Hồ sơ và lịch sử ánh xạ đã được phép truy cập | Quản lý hồ sơ | Xác minh hợp nhất/tách quan hệ, không gộp tự động |

Đối soát số lượng bản ghi chỉ phát hiện được một phần vấn đề. Hai bên có thể cùng có 100 sinh viên nhưng khác 3 người. Cùng có một kết quả nhưng khác phiên bản điểm cũng là sai lệch nghiệp vụ.

### 10.2. Dữ liệu vận hành cần quan sát

Các chỉ số hữu ích gồm:

- Độ trễ từ thời điểm phát hành đến thời điểm bên nhận phản ánh.
- Số bản ghi bị từ chối do thiếu ánh xạ hoặc sai quan hệ.
- Số bản cập nhật cũ đến sau bản mới.
- Số yêu cầu đăng ký chờ dữ liệu học vụ/tài chính.
- Số trường hợp lệch giữa đăng ký xác nhận và quyền vào lớp.
- Số thay đổi điểm/công nhận tín chỉ chưa được bên sử dụng xử lý.
- Số giao dịch tiền chưa phân bổ hoặc trường hợp hủy đăng ký chưa được tính lại phí.

Ngưỡng chấp nhận phải gắn với nghiệp vụ. Độ trễ phù hợp cho báo cáo tháng có thể không phù hợp với đợt tranh suất cuối hoặc thời hạn chốt danh sách tốt nghiệp.

### 10.3. Phân quyền và dữ liệu tối thiểu

Không truyền toàn bộ hồ sơ chỉ để kiểm tra một điều kiện. Ví dụ:

- LMS cần danh sách người học có quyền vào lớp, không cần toàn bộ công nợ.
- Nguồn đăng ký cần kết luận tài chính thích hợp, không nhất thiết cần chi tiết tài khoản thanh toán.
- Kho báo cáo cần dữ liệu theo mục đích đã được duyệt, không mặc nhiên có quyền sửa dữ liệu nguồn.
- Nhật ký truy vết nên dùng mã tham chiếu và kiểm soát quyền truy cập, tránh sao chép hồ sơ nhạy cảm vào thông điệp lỗi.

Quyền xem, quyền đề nghị sửa, quyền phê duyệt và quyền phát hành dữ liệu là những quyền khác nhau. Kênh tích hợp không được trở thành lối đi vòng qua phê duyệt học vụ hoặc tài chính.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy cổng sinh viên vừa đồng bộ làm nguồn của mọi điều kiện | Bản sao mới nhận vẫn có thể là điểm cũ hoặc chỉ là đề nghị, dẫn tới sai tiên quyết | Chọn nguồn theo từng nhóm dữ liệu, trạng thái và bản có hiệu lực; giữ tham chiếu nguồn dùng cho quyết định |
| Ghép học lại bằng mã sinh viên + học phần rồi ghi đè bản cũ | Mất lần đăng ký/lần thi, điểm có thể bị gắn sang sai kỳ hoặc cộng tích lũy trùng | Truy đúng lần đăng ký, lớp/kỳ, lần thi và bản kết quả; giữ lịch sử, áp dụng quy tắc chọn kết quả theo chương trình |
| Coi vào danh sách chờ hoặc gọi API thành công là đã giữ suất | LMS cấp quyền trước khi nguồn phân bổ suất; ca tranh suất cuối bị thông báo sai | Tách tiếp nhận/chờ/xác nhận, chỉ cấp quyền theo kết quả xác nhận từ nguồn đăng ký; đối soát và sửa ánh xạ nếu sai |
| Dùng thông báo trả tiền thành công để xóa mọi hạn chế | Tiền có thể chưa phân bổ, bị đảo hoặc còn nợ khác; thiếu căn cứ nghiệp vụ tài chính | Đợi kết luận tài chính đúng hoạt động, khoản và mốc; hiển thị chờ đối soát, không yêu cầu nộp trùng hoặc tự xóa nghĩa vụ |
| Chọn bản đến sau cùng dù revision thấp hơn hoặc cùng mã nhưng khác nội dung | Thông điệp cũ làm sống lại đăng ký đã hủy, hoặc che lỗi chủ nguồn | So revision trong cùng đối tượng, xử lý lặp theo định danh; giữ lỗi mâu thuẫn và báo nguồn xác minh thay vì ghi đè |
| Đánh giá bằng chương trình mới nhất hoặc công nhận không có quyền thay tiên quyết | Kết luận đạt không thuộc khóa/phạm vi của người học | Lấy CA và bản chương trình có hiệu lực, kiểm phạm vi quyết định công nhận cho đúng mục đích; thiếu căn cứ thì chờ xử lý |
| Đóng sai lệch khi mới gửi lại hoặc sao toàn bộ hồ sơ vào log để dễ tìm | Bên nhận có thể vẫn sai; dữ liệu nhạy cảm lan ngoài nhiệm vụ | Chỉ đóng khi đối chiếu bản áp dụng và quyền/đầu ra đã khớp; log mã tham chiếu, cấp quyền tra bằng chứng riêng |

## Bài thực hành

Các bài là những hồ sơ độc lập; không cộng dồn thay đổi giữa chúng. Áp dụng giả định EDU-A khi đề dẫn chiếu rõ; mọi nhận định dưới đây là phân tích nghiệp vụ chứ không phải cấp quyền sửa dữ liệu nguồn.

### Bài 1. Chọn nguồn đúng nhưng vẫn chưa có suất

Tại EDU-A, dùng đúng bối cảnh và phiên bản chính sách ở mục 9.1. Xét trường hợp độc lập sau:

- SV-0042 thuộc CA-0042, đang học, không có đăng ký nào trùng lịch LHP-210-01.
- Sổ điểm HP-110 có bản 1 là 4,0. Bản điều chỉnh 2 đã được ban hành, có hiệu lực trước khi yêu cầu đăng ký được đánh giá và nâng điểm lên 6,0.
- Cổng sinh viên vẫn hiển thị 4,0 vì chưa nhận bản điều chỉnh.
- Nguồn tài chính xác nhận không có hạn chế đăng ký, với mốc dữ liệu nằm trong ngưỡng độ mới mà EDU-A đã phê duyệt cho đợt đăng ký.
- Nguồn đăng ký đã cấp suất cuối cho SV-0043. SV-0042 hiện có bản ghi danh sách chờ, chưa có đăng ký xác nhận.
- LMS đã tạo quyền vào lớp cho SV-0042 do đọc nhầm trạng thái chờ thành xác nhận.

Trả lời:

1. SV-0042 có thỏa điều kiện tiên quyết không? Dùng nguồn và bản nào?
2. Có thể thông báo “đăng ký thành công” không? Vì sao?
3. Sai lệch LMS thuộc nhóm nào và nên xử lý từ nguồn nào?
4. Nêu các tham chiếu tối thiểu cần giữ để giải thích quyết định.
5. Nếu tuần sau có suất, có được tự động xác nhận chỉ dựa trên kết quả kiểm tra hôm nay không?

### Bài 2. Tiền đã đến, kết luận tài chính chưa hoàn tất

Hồ sơ độc lập SV-B02 tại EDU-B theo CT-B-v1 và DK-B-v2 đã đạt tiên quyết, đang học, không trùng lịch; nguồn đăng ký còn chỗ. TC-B-v3 chỉ hạn chế đăng ký khi còn học phí quá hạn chưa được xử lý và quy định trạng thái đang xác minh không đủ để xác nhận. Khoản HP-B02 quá hạn 1.000.000 VND; cổng thanh toán báo GD-B02 thành công đúng 1.000.000 nhưng tài chính chưa xác nhận phân bổ, đang trả “đang xác minh”. Không có khoản khác hoặc ngoại lệ. Hãy lập kết quả cho yêu cầu đăng ký lúc này, chỉ ra chủ xử lý, lời thông báo tránh nộp trùng và chứng cứ cần bổ sung. Xét riêng nhánh tài chính đã phân bổ hợp lệ toàn bộ, phát FC-B02 “không hạn chế” còn đủ mới và nguồn đăng ký vẫn còn chỗ; nêu bước nào còn cần trước khi cho LMS quyền vào lớp.

### Bài 3. Revision thấp đến sau và sự kiện mâu thuẫn

Tại EDU-C, cùng lớp và kỳ, REG-C03 revision 4 đã hủy có hiệu lực; LMS đã nhận đúng sự kiện EC4 và thu hồi quyền tương ứng theo chính sách C-v2. Sau đó nhận bản revision 3 có trạng thái CONFIRMED, rồi nhận lại EC4 nguyên vẹn. Ở nhánh độc lập tiếp theo, một thông điệp cũng mang eventId EC4 và revision 4 nhưng nội dung lại là CONFIRMED. Mã sự kiện là duy nhất trong nguồn và revision so thứ tự của riêng REG-C03. Yêu cầu: nêu tác động cho từng lần nhận, trạng thái quyền cuối và bằng chứng phải lưu; phân biệt lần lặp hợp lệ với lỗi mâu thuẫn của chủ nguồn. Không tự phát quyết định hủy hoặc xác nhận mới.

### Bài 4. Thiết kế kiểm chứng lời mời từ danh sách chờ

Hồ sơ độc lập SV-D04 tại EDU-D thuộc CA-D04/CT-D-2024.v1, chính sách DK-D-v1 yêu cầu kiểm lại mọi điều kiện trước khi nhận suất chờ. Tại lần kiểm T0, tiên quyết đạt bằng kết quả P-v2, tài chính FC-v5 không hạn chế, không trùng lịch và hồ sơ nằm danh sách chờ W-D04. Khi có suất ở T1, lịch lớp được đổi từ L-v4 sang L-v5 làm trùng một lớp đã đăng ký; nguồn tài chính chỉ cung cấp FC-v5 quá ngưỡng độ mới tại T1. Các nguồn còn lại không đổi. Thiết kế tối thiểu bốn tiêu chí Given–When–Then phủ kiểm lại ở T1, dữ liệu thiếu mới, xử lý quyền LMS và lần nhận lặp; mô tả bộ tham chiếu, trách nhiệm khép sai lệch. Không giả định đã có tài chính mới hoặc ngoại lệ cho trùng lịch.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Đối chiếu năm yêu cầu trong đề:

1. **Có**, theo dữ kiện giả định: CT-CNTT-2026.v2 yêu cầu từ 5,0 và bản điều chỉnh 2 đã có hiệu lực là 6,0. Bản sao cổng sinh viên chậm đồng bộ không thay đổi sự thật tại nguồn điểm.
2. **Không**. Nguồn đăng ký chưa xác nhận suất cho SV-0042; danh sách chờ không phải đăng ký. Đủ điều kiện không đồng nghĩa còn suất.
3. Đây là sai lệch giữa trạng thái đăng ký và quyền vào lớp. Đối chiếu tại nguồn đăng ký, sửa cách ánh xạ trạng thái và điều chỉnh quyền theo kết quả xác minh; không tạo đăng ký giả để hợp thức hóa quyền LMS.
4. Giữ CA-0042, CT-CNTT-2026.v2, DK-A-2027.1, DIEM-A-2027.1, mã/bản kết quả HP-110, lớp/kỳ/lịch phiên bản 4, bằng chứng tài chính, mã bản ghi chờ, trạng thái phân bổ suất và mốc đánh giá. Chỉ giữ dữ liệu cần thiết theo phạm vi truy vết và quyền truy cập.
5. **Không chỉ dựa vào kiểm tra cũ**. DK-A-2027.1 yêu cầu kiểm tra lại tại thời điểm xác nhận suất. Lịch, trạng thái học, điều kiện học vụ và tài chính có thể đã thay đổi.

**Bài 2.** Chưa được xác nhận đăng ký: điều kiện tài chính chưa đủ căn cứ theo TC-B-v3, không đồng nghĩa khẳng định GD-B02 thất bại hoặc tự xóa học phí. Nguồn tài chính đối soát đúng người/khoản/giao dịch và phân bổ; bộ phận đăng ký giữ yêu cầu chờ, thông báo “GD-B02 đang được đối soát, chưa cần nộp lại”, kèm đầu mối. Khi FC-B02 hợp lệ, nguồn đăng ký còn phải kiểm lại các điều kiện còn hiệu lực và xác nhận suất; sau đó phát kết quả, LMS áp dụng đúng đăng ký và đối soát quyền. Không suy từ hết hạn chế sang đã có suất hoặc đã có quyền LMS.

**Bài 3.** Bản revision 3 đến muộn không ghi đè revision 4; REG-C03 vẫn hủy và LMS không cấp lại quyền. EC4 lặp nguyên vẹn chỉ được ghi nhận/đối soát như cùng sự kiện, không thu hồi thêm lần nữa hoặc tạo bản hủy mới. Nhánh EC4 cùng mã/bản nhưng khác nội dung là lỗi mâu thuẫn: giữ hai bằng chứng, ngừng tự áp dụng nội dung mâu thuẫn và báo nguồn xác minh; không dùng thời gian nhận để chọn CONFIRMED. Bằng chứng cần có định danh nguồn/đối tượng, revision, eventId, nội dung hoặc dấu kiểm tra được quản lý, thời điểm nhận và kết quả áp dụng; không sao dữ liệu cá nhân không cần thiết vào log chung.

**Bài 4.** Các tiêu chí mẫu:
- **Given** W-D04 chỉ là chờ và lời mời tại T1, **When** đánh giá nhận suất, **Then** lấy lại CA-D04, P-v2, lịch L-v5 và kết luận tài chính đủ mới, không sao kết quả T0 thành xác nhận.
- **Given** L-v5 trùng một đăng ký có hiệu lực, **When** áp DK-D-v1, **Then** ghi điều kiện lịch không đạt; đồng thời giữ vấn đề FC-v5 quá cũ riêng để tài chính xử lý. Không biến dữ liệu tài chính thiếu thành “không nợ” hoặc dùng nó che lý do trùng lịch chắc chắn.
- **Given** nguồn đăng ký chưa xác nhận, **When** thông báo lời mời đến LMS, **Then** không cấp quyền như CONFIRMED; nếu đã cấp nhầm, đối soát về trạng thái nguồn và điều chỉnh quyền theo phân công, không tạo đăng ký giả.
- **Given** cùng sự kiện lời mời nhận lại, **When** xử lý lặp, **Then** không tạo lần đăng ký hoặc quyền mới. Chỉ căn cứ/phiên bản mới có hiệu lực mới kích hoạt đánh giá lại phù hợp, không tự cho qua trùng lịch.

Bộ hồ sơ cần W-D04, CA-D04/CT-D-2024.v1, DK-D-v1, P-v2, L-v4/L-v5, đăng ký gây trùng, FC-v5 và ngưỡng độ mới, mốc T0/T1, nguồn/đơn vị xác nhận từng dữ liệu cùng quyết định lúc T1. Tài chính cung cấp căn cứ mới của mình; học vụ xử lý xung đột lịch theo chính sách; đăng ký chỉ ra quyết định khi các điều kiện được giải quyết hợp lệ; LMS xác nhận quyền đã khớp nguồn trước khi đóng sai lệch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “hệ thống ghi nhận chính thức” và “bản đang có hiệu lực” là hai thông tin cần kiểm riêng?
2. Vì sao một quyết định liên nguồn không trao cho nguồn đăng ký quyền sửa điểm hoặc công nợ?
3. Ngày nhận thông điệp giải thích được điều gì và không chứng minh được điều gì?
4. Tại sao quyết định công nhận tín chỉ phải nêu phạm vi dùng làm tiên quyết thay vì chỉ ghi số tín chỉ?
5. Khi báo cáo hai bên cùng có 100 người học, vì sao vẫn cần đối soát theo định danh và bản ghi?
6. “Đã gửi lại thông điệp” có đủ để đóng hồ sơ sai lệch không? Cần kiểm điều gì mà không lộ thêm dữ liệu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nguồn chính thức còn lưu bản cũ đã bị thay thế. Bên sử dụng phải lấy bản hiện hành hoặc bản đúng mốc cần tái hiện; danh tiếng của hệ thống không tự chọn đúng phiên bản.
2. Đăng ký sở hữu quyết định của mình nhưng căn cứ học thuật/tài chính thuộc chủ nguồn khác. Sửa căn cứ cho thuận tiện sẽ bỏ qua phê duyệt và khiến quyết định không giải trình được.
3. Nó cho biết hệ thống nhận được dữ liệu lúc nào, hữu ích để đo trễ và tái hiện điều đã biết. Nó không thay ngày hiệu lực hoặc thứ tự revision của cùng đối tượng.
4. Công nhận có thể chỉ đóng góp vào tích lũy hoặc yêu cầu cụ thể mà không được thay điều kiện của học phần tiếp theo. Phải đọc phạm vi đã duyệt cho đúng người/chương trình/mục đích, không biến tín chỉ thành điểm giả.
5. Tổng số bằng nhau có thể che khác người, khác lớp, khác trạng thái hoặc điểm phiên bản khác. Đối soát tập định danh và các thuộc tính nghiệp vụ cần dùng mới xác nhận đúng đầu ra.
6. Không. Cần bằng chứng bên nhận đã áp dụng đúng bản và quyền/kết quả liên quan đã khớp nguồn; giữ mã tham chiếu, mốc và người xử lý, chỉ cho người có nhiệm vụ truy cập chứng cứ chi tiết.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi loại bản ghi/nhóm thuộc tính xác định chủ nghiệp vụ, nguồn chính thức và phạm vi quyền được sửa.
- [ ] Hồ sơ người học gắn đúng cơ sở, quan hệ đào tạo, CA, khóa và phiên bản chương trình có hiệu lực.
- [ ] Học phần, lớp, kỳ, lần đăng ký, lần thi và kết quả có khóa riêng, không gộp bằng tên hoặc email.
- [ ] Trạng thái tiếp nhận, chờ, xác nhận, hủy và bị thay thế không bị đổi nghĩa giữa các bên.
- [ ] Quyết định tiên quyết truy được kết quả hoặc công nhận đã duyệt và phạm vi sử dụng.
- [ ] Kiểm tra lịch dùng bản có hiệu lực, đối chiếu các đăng ký liên quan và giữ mốc đánh giá.
- [ ] Kết luận tài chính đúng hoạt động và đủ mới; thanh toán chưa phân bổ không tự mở hạn chế.
- [ ] Chỉ nguồn đăng ký cấp suất, lời mời/danh sách chờ không tự tạo đăng ký hoặc quyền LMS.
- [ ] Schema, revision, phiên bản chính sách và chương trình được giữ riêng, không dùng thay cho nhau.
- [ ] Nhận lặp không sinh tác động lần hai; bản cũ không ghi đè bản mới; mâu thuẫn cùng mã có luồng xác minh.
- [ ] Mỗi sai lệch có chủ xử lý và bằng chứng đầu ra bên nhận đã khớp nguồn trước đóng.
- [ ] Dữ liệu truyền/log chỉ đủ cho nhiệm vụ, quyền tra chứng cứ không bị lan theo kênh tích hợp.

## 12. Những đầu ra cần có trước khi chốt thiết kế liên thông

Đối với bài toán hồ sơ, đăng ký, điểm và công nợ, bộ đầu ra phân tích nên cho phép trả lời nhanh:

- Mỗi đối tượng và nhóm thuộc tính lấy sự thật chính thức ở đâu, ai chịu trách nhiệm?
- Người học được gắn với cơ sở, quan hệ đào tạo, khóa và phiên bản chương trình nào?
- Học phần, lớp học phần, kỳ học, lần đăng ký và lần thi đã có định danh riêng chưa?
- Điều gì khiến dữ liệu trở thành chính thức và điều gì khiến một bản bị thay thế?
- Quyết định đăng ký/xét tốt nghiệp dùng dữ liệu tại mốc nào, theo phiên bản chính sách nào?
- Hệ thống nhận hiểu và xử lý thế nào với chờ, hủy, học lại, phúc khảo và công nhận tín chỉ?
- Khi tiền và nghĩa vụ không khớp, ai xác minh và bên học vụ thấy trạng thái nào?
- Nhận lặp, nhận muộn hoặc thiếu bản ghi liên quan có tạo quyết định sai không?
- Có thể lần từ một quyết định học vụ về đầy đủ căn cứ mà không trao quyền sửa nguồn cho bên nhận không?
- Sai lệch được phát hiện, giao trách nhiệm và khép lại bằng bằng chứng nào?

Nguyên tắc cốt lõi: **mỗi sự thật nghiệp vụ có nguồn và phạm vi thẩm quyền rõ ràng; mỗi quyết định học vụ có chương trình, chính sách, mốc dữ liệu và bằng chứng có thể truy vết**. Liên thông tốt không làm mọi hệ thống cùng có quyền quyết định, mà giúp mỗi hệ thống dùng đúng sự thật do đúng bên xác lập.

## Tài liệu tham khảo

Các chuẩn trao đổi không tự xác lập thẩm quyền học vụ hoặc tài chính tại một trường Việt Nam. OneRoster và Ed-Fi chủ yếu phục vụ K–12; ở đây chỉ tham khảo cách phân biệt đối tượng, quan hệ và kết quả, không tuyên bố các mã EDU-A là một triển khai tuân thủ chuẩn hay dùng mô hình tài chính của chuẩn thay sổ công nợ người học. Khi triển khai thật, cần chốt phiên bản/profile, ngữ nghĩa địa phương và quy chế của cơ sở.

1. **1EdTech, OneRoster 1.2 Rostering Service.** Tra các đối tượng User, Course, Class, AcademicSession và Enrollment cùng vai trò bên cung cấp/bên tiêu thụ để phân biệt khóa và quan hệ khi chuyển danh sách lớp. [Đặc tả chính thức](https://standards.1edtech.org/oneroster/specifications/standards/v1p2/services/rostering/im).
2. **Ed-Fi Alliance, Student Academic Record Domain — Overview, Data Standard v6.** Tra sự phân biệt gradebook, điểm theo giai đoạn và lịch sử bảng điểm để không coi mọi điểm thu thập từ lớp học là cùng một loại kết quả học vụ. [Tài liệu Ed-Fi chính thức](https://docs.ed-fi.org/reference/data-exchange/data-standard/model-reference/student-academic-record-domain/overview/).
3. **W3C, PROV-DM: The PROV Data Model.** Tra khái niệm thực thể, hoạt động, chủ thể chịu trách nhiệm và quan hệ dẫn xuất/sửa đổi để mô tả nguồn của quyết định và liên kết các bản ghi; đây là mô hình truy vết, không thay quy trình phê duyệt giáo dục. [W3C Recommendation](https://www.w3.org/TR/prov-dm/).

