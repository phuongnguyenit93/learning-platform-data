# Phúc khảo từ 4,8 lên 5,2 và cập nhật quyền đăng ký học lại

> **Trọng tâm bài học:** Nối quyết định phúc khảo chính thức với kết quả học phần, căn cứ học lại và cách tính tích lũy của đúng hồ sơ đào tạo. **Nguyên tắc cốt lõi:** Một kết quả được sửa không tạo thêm lần thi hoặc tín chỉ, và việc mất căn cứ học lại do chưa đạt không cho phép tự hủy một đăng ký đã xác nhận.

## Mục tiêu học tập

- Phân biệt sửa kết quả của một lần thi với tạo một lần thi, một lần đăng ký học phần hoặc một lớp học phần mới.
- Xác định thời điểm một kết quả phúc khảo đủ thẩm quyền để thay đổi kết quả học phần.
- Cập nhật quyền **học lại do chưa đạt** mà không đánh đồng với quyền **học cải thiện khi đã đạt**.
- Chứng minh điểm tích lũy và tín chỉ tích lũy được tính lại từ kết quả chính thức, không cộng bù tùy tiện.
- Thiết kế đối soát các tác động đã hoàn tất, còn chờ xử lý và bị gửi lặp trên cùng phiên bản kết quả.

## 1. Phạm vi tình huống

Trong quản lý đào tạo, sửa điểm không dừng ở việc thay một ô trên bảng điểm. Điểm chính thức còn quyết định kết quả học phần, quyền đăng ký học lại và số tín chỉ được tích lũy. Nếu những phần này cập nhật lệch nhau, sinh viên có thể vừa được công nhận đạt vừa bị yêu cầu học lại, hoặc có thêm tín chỉ nhiều lần từ cùng một kết quả.

Bài thực hành thuộc chương **Thực hành xuyên suốt** của phạm vi **BUSINESS_DOMAIN_EDUCATION**. Trọng tâm là phân tích tác động học vụ của một quyết định phúc khảo, không ôn lại các kỹ thuật BA cơ bản và không mở rộng sang toàn bộ quy trình tuyển sinh, tài chính hay xét tốt nghiệp.

## 2. Hồ sơ học vụ và các ranh giới cần giữ

### 2.1. Không dùng một mã “môn học” cho mọi đối tượng

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Học phần CSDL | Đơn vị kiến thức có 3 tín chỉ | Một học phần không đồng nghĩa với một lớp cụ thể |
| Lớp học phần CSDL-261-01 | Một lần mở lớp của CSDL trong kỳ 2026-1 | Sửa điểm không tạo lớp mới |
| Kỳ học 2026-1 | Ngữ cảnh tổ chức học tập và báo cáo của lần học | Không tự chuyển kết quả sang kỳ của ngày xử lý phúc khảo |
| Lần đăng ký học phần gốc | Liên kết sinh viên với lần học CSDL đang được phúc khảo | Không đổi thành một lần đăng ký mới chỉ vì điểm đổi |
| Lần thi gốc | Lần đánh giá có kết quả cần điều chỉnh | Phúc khảo không phải thi lại, thi bù hay một lần dự thi tiếp theo |
| Hồ sơ phúc khảo | Hồ sơ xem xét và quyết định điều chỉnh kết quả | Nộp đơn chưa có nghĩa là đã được sửa điểm |
| Lần đăng ký học lại | Một lần học khác, nếu đã được tạo hoặc đang đề nghị | Phải phân biệt với lần học gốc và xử lý theo trạng thái thực tế |

Khóa liên kết nghiệp vụ cần đủ để tìm đúng **sinh viên → lần đăng ký gốc → lần thi/kết quả gốc → quyết định phúc khảo**. Chỉ dùng mã học phần CSDL là không đủ: một sinh viên có thể đã học CSDL nhiều lần hoặc có nhiều thành phần đánh giá.

Nếu trường lưu điểm thành phần và điểm tổng kết riêng, quyết định phải chỉ rõ điểm nào được điều chỉnh. Không được lấy điểm một bài thi vừa lên 5,2 rồi mặc nhiên kết luận điểm tổng kết học phần cũng là 5,2.

### 2.2. Kết quả, quyền và yêu cầu đăng ký là ba lớp khác nhau

- **Kết quả học phần:** lần học được công nhận đạt hay chưa đạt.
- **Quyền đăng ký:** sinh viên có được đề nghị học lại theo một căn cứ cụ thể hay không.
- **Yêu cầu/lần đăng ký cụ thể:** một hồ sơ có trạng thái, lớp đích và lịch sử riêng.

Mất căn cứ “chưa đạt” không đồng nghĩa mọi hồ sơ học lại hiện có được phép xóa ngay. Ngược lại, đã có một hồ sơ học lại không phải lý do giữ nguyên quyền đăng ký thêm những lần học lại khác.

## 3. Sản phẩm mẫu: một quyết định làm thay đổi kết quả

### 3.1. Dữ kiện được cung cấp

Đây là dữ liệu học tập của **Trường Minh Sơn**, sử dụng **chính sách giả lập HV-2026.1**, kỳ học **2026-1**, múi giờ **UTC+7**. Các quy tắc sau chỉ có giá trị trong tình huống giả lập này, không đại diện cho quy chế chung của mọi cơ sở đào tạo.

| Nội dung | Dữ kiện |
|---|---|
| Học phần | CSDL, 3 tín chỉ |
| Lớp học phần liên quan | CSDL-261-01 |
| Ngưỡng đạt | Từ 5,0 |
| Điểm trước phúc khảo | 4,8 |
| Điểm sau phúc khảo | 5,2 |
| Kết luận của tình huống | Sau phúc khảo, kết quả chuyển thành đạt |
| Phạm vi cần cập nhật | Kết quả học phần, quyền đăng ký học lại và điểm/tín chỉ tích lũy |

Để bám đúng kết luận “5,2 thì đạt” của đề, hai mức 4,8 và 5,2 trong bài được dùng là **điểm chính thức làm căn cứ xác định kết quả học phần**. Nếu xây dựng hệ thống cho dữ liệu điểm thi thành phần, phải bổ sung bước tính lại điểm tổng kết theo công thức đã được trường phê duyệt trước khi xác định đạt.

Hồ sơ thực tế phải mang mã sinh viên và chương trình áp dụng cho khóa của người đó. Trong bộ tình huống, SV0241 thuộc CT2024 và SV0242 thuộc CT2025; đề phúc khảo này không chỉ định người nào. Vì vậy, không gán kết quả phúc khảo cho cả hai, cũng không mặc định hai chương trình có cùng quy tắc thay thế điểm.

### 3.2. Những gì đề chưa cho

Đề chưa xác định:

- Sinh viên đã có yêu cầu học lại hay chưa; nếu có, yêu cầu đang ở trạng thái nào.
- Trường có cho học cải thiện khi đã đạt không; điều kiện và cách chọn điểm là gì.
- Điểm 5,2 đổi sang điểm chữ hoặc thang 4 như thế nào.
- Quy tắc chọn kết quả khi có nhiều lần học, tín chỉ tương đương hoặc kết quả chuyển đổi.
- Thời điểm có hiệu lực cụ thể của quyết định và cách xử lý nếu kỳ học đã khóa.
- Cơ chế xử lý học phí, hoàn phí hoặc quyền lợi của một lớp học lại đã xác nhận.

Người học không được tự điền các khoảng trống này bằng một “quy định thường gặp”. Có thể đề xuất cách xử lý và câu hỏi cần xác nhận, nhưng phải phân biệt chúng với quy tắc đã được cho.

### 3.3. Yêu cầu đầu ra

Hãy lập hồ sơ phân tích gồm:

1. Bảng trước/sau của điểm, kết quả đạt, căn cứ học lại và tín chỉ được công nhận.
2. Luồng từ quyết định phúc khảo hợp lệ đến lúc các chức năng liên quan đã cập nhật.
3. Bảng xử lý khi chưa có học lại, đang chờ xét học lại hoặc đã xác nhận học lại.
4. Các điều kiện không được vi phạm khi xử lý lại cùng một quyết định.
5. Bộ tiêu chí chấp nhận đủ để đối chiếu kết quả nghiệp vụ.

**Dừng ở đây nếu muốn tự làm trước.** Các phần tiếp theo là hướng dẫn phân tích và phần tự đối chiếu, không phải dữ kiện bổ sung để âm thầm sửa đề.

### 3.4. Phiếu đầu ra và đường hoàn tất có điều kiện

Dùng **đúng ca học vụ riêng** của bộ thực hành; không ghép dữ kiện rút học phần, tranh suất hay tiên quyết vào hồ sơ phúc khảo. Phiếu **PX-PK-CSDL-01** dưới đây là sản phẩm phân tích, không phải một quyết định thật. Nó mô tả nhánh đã kiểm chứng quyết định 4,8 → 5,2 hợp lệ cho đúng sinh viên, lần đăng ký và kết quả gốc; mã sinh viên và chương trình vẫn phải lấy từ hồ sơ nguồn, không tự gán SV0241/CT2024 hay SV0242/CT2025.

| Thành phần của PX-PK-CSDL-01 | Kết quả phân tích có thể đối chiếu |
|---|---|
| Phạm vi đầu vào | Trường Minh Sơn; HV-2026.1; kỳ 2026-1; CSDL, 3 tín chỉ; lớp liên quan CSDL-261-01; đúng hồ sơ được quyết định chỉ rõ |
| Căn cứ kích hoạt | Quyết định đã được xác minh đúng thẩm quyền, phạm vi và mốc hiệu lực; nếu chưa đủ các căn cứ này thì dừng ở chờ xác minh |
| Kết quả học phần | Điểm chính thức hiện hành 5,2 ≥ 5,0, đạt; 4,8 giữ trong lịch sử của cùng lần học, không tạo lần thi mới |
| Quyền đăng ký mới | Căn cứ học lại do chưa đạt từ kết quả 4,8 không còn dùng được; chưa đủ thông tin để cấp hoặc từ chối mọi quyền học cải thiện |
| Hồ sơ học lại hiện hữu | Tìm và phân loại theo bảng mục 7; hồ sơ đang chờ phải xét lại, hồ sơ đã xác nhận cần xử lý theo thẩm quyền, không tự xóa/hủy |
| Tín chỉ đạt | Tính lại từ tập được công nhận: tăng 3 nếu yêu cầu này trước đó chưa được đáp ứng và chương trình công nhận lần học; nếu đã được đáp ứng thì không tăng trùng |
| Điểm trung bình | Chưa thể cho một số mới; cần quy đổi, tập kết quả được chọn, trọng số và cách làm tròn của chính sách thực tế |
| Chuyển giao | Chức năng điểm, quyền đăng ký và tích lũy đối soát cùng phiên bản kết quả; mỗi nơi xác nhận phần đã cập nhật hoặc ghi rõ việc còn chờ |
| Thông báo | “Lần học gốc đạt; không dùng điểm 4,8 làm căn cứ học lại do chưa đạt”; chỉ nói tích lũy đã cập nhật nếu đã xác nhận hoàn tất |
| Dấu vết | Liên kết quyết định → kết quả cũ/mới → phiên bản quyền → hồ sơ học lại liên quan → lần tính tích lũy; ghi người xử lý và thời điểm thực tế theo UTC+7 |

**Từ đầu vào đến kết quả cuối.** Tiếp nhận quyết định, xác minh phạm vi và hiệu lực, cập nhật 5,2 thành hiện hành rồi đánh giá đạt. Sau đó tính lại căn cứ đăng ký, rà các hồ sơ học lại và dựng lại tích lũy từ nguồn được chọn. Nếu mọi tác động bắt buộc đã được xác nhận theo đúng chương trình và không còn hồ sơ cần giải quyết, phiếu được đánh dấu hoàn tất **phạm vi tác động phúc khảo**, không phải hoàn thành tốt nghiệp. Nếu chưa biết chương trình hoặc còn một đăng ký đã xác nhận chờ quyết định, trạng thái đúng là đã sửa điểm, còn tác động chờ xử lý; phiếu không tự điền một kết quả tích lũy hay quyết định hủy.

Ba lựa chọn thiết kế cần bảo vệ:

1. **Giữ định danh lần học và phiên bản điểm.** Cùng tên CSDL không xác định duy nhất kết quả bị sửa; liên kết gốc ngăn ghi 5,2 cho một sinh viên hoặc lần học khác.
2. **Tách quyền mới khỏi xử lý đăng ký cũ.** Có thể chặn một căn cứ đăng ký không còn đúng ngay khi điểm chính thức đổi, nhưng nghĩa vụ, chỗ học và kết quả của đăng ký đã xác nhận cần quyết định riêng.
3. **Tính lại tập được công nhận thay vì cộng một khoản theo thông báo.** Nhờ vậy cùng quyết định gửi lại vẫn cho cùng tổng, và tín chỉ đã chuyển đổi hoặc học lại không bị cộng lần thứ hai.

**Các nhánh ngoại lệ.** Chỉ có ảnh điểm đề xuất 5,2 thì chưa kích hoạt cập nhật chính thức. Quyết định đúng mã CSDL nhưng sai lần đăng ký thì giữ hồ sơ sai lệch, không ghi vào kết quả không khớp. Điểm đã đổi nhưng quyền đăng ký vẫn dùng 4,8 thì phải chặn quyết định dựa trên bản cũ và theo dõi cập nhật còn thiếu; không đánh dấu toàn chuỗi hoàn tất hoặc bảo người học tự tải lại là xong. Quyết định có hiệu lực hồi tố trong kỳ đã khóa phải đi đường điều chỉnh được cơ sở cho phép, không tự chuyển kỳ và không sửa âm thầm báo cáo đã chốt.

## 4. Tự đối chiếu: xác định đúng điểm bắt đầu thay đổi

### 4.1. Nộp đơn, đề xuất sửa và kết quả chính thức

Một hồ sơ phúc khảo có thể đi qua các mốc:

1. Tiếp nhận yêu cầu.
2. Kiểm tra điều kiện và thực hiện phúc khảo.
3. Ghi nhận đề xuất kết quả.
4. Phê duyệt theo thẩm quyền.
5. Công bố/cập nhật kết quả chính thức theo quy trình của trường.
6. Đồng bộ các tác động học vụ và ghi nhận đã xử lý.

Đây là mô hình phân tích đề xuất, không khẳng định HV-2026.1 quy định tên hoặc số lượng trạng thái như trên. Khi triển khai, cần ánh xạ với quy trình thực của Minh Sơn.

Điểm quan trọng là phải có một mốc xác định rõ **khi nào 5,2 trở thành kết quả có thẩm quyền**. Không dùng ngày nộp đơn hoặc điểm do người học tự khai để thay thế mốc này. Nếu trường tách phê duyệt khỏi công bố, phải chốt mốc nào làm căn cứ học vụ, tránh để mỗi chức năng tự chọn.

Trong lúc đơn đang chờ, không được tự coi sinh viên đã đạt. Mọi cơ chế tạm dừng xử lý học lại khi đang phúc khảo, nếu có, phải là quy tắc riêng được trường xác nhận, không được suy ra từ việc “có đơn”.

### 4.2. Định danh và bằng chứng tối thiểu

Hồ sơ đưa vào xử lý cần cho biết:

- Sinh viên, học phần, kỳ học, lớp học phần và lần đăng ký gốc.
- Lần thi hoặc kết quả bị điều chỉnh; thành phần điểm nếu có.
- Điểm chính thức cũ 4,8 và điểm mới được duyệt 5,2.
- Mã quyết định phúc khảo, người có thẩm quyền và phiên bản kết quả.
- Thời điểm phê duyệt, công bố/có hiệu lực và thời điểm hệ thống ghi nhận, kèm múi giờ.
- Chính sách HV-2026.1 cùng chương trình áp dụng cho khóa của sinh viên.
- Liên kết đến hồ sơ học lại liên quan nếu hồ sơ đó đã tồn tại.

Ngày nhập quyết định muộn không tự làm đổi kỳ học gốc. Với quyết định có hiệu lực hồi tố hoặc kỳ học đã khóa, phải có cơ chế được trường phê duyệt và dấu vết điều chỉnh; không lén sửa báo cáo đã chốt.

## 5. Bảng trước và sau phúc khảo

| Thuộc tính | Trước khi kết quả mới có hiệu lực | Sau khi kết quả mới có hiệu lực |
|---|---|---|
| Điểm làm căn cứ xét đạt | 4,8 | 5,2 |
| Đối chiếu ngưỡng 5,0 | 4,8 < 5,0 | 5,2 ≥ 5,0 |
| Kết quả của lần học đang xét | Chưa đạt | Đạt |
| Lý do “phải học lại vì chưa đạt lần này” | Có căn cứ từ kết quả chưa đạt | Không còn căn cứ từ kết quả này |
| Được đề nghị học lại do chưa đạt | Còn phụ thuộc các điều kiện khác của trường | Không được tiếp tục dựa trên điểm 4,8 đã bị thay thế |
| Học cải thiện | Chưa đủ dữ kiện để kết luận | Vẫn chưa đủ dữ kiện; phải xét chính sách riêng |
| Kết quả cũ | Là kết quả đang có hiệu lực trước điều chỉnh | Được giữ trong lịch sử, không còn là giá trị hiện hành |
| Tín chỉ được công nhận từ lần học này | Chưa được công nhận do điểm 4,8 | Có kết quả đạt để xét công nhận 3 tín chỉ theo quy tắc áp dụng |

Không diễn đạt “đổi quyền học lại từ có sang không” bằng một cờ đơn giản nếu hệ thống còn nhiều căn cứ khác. Nên diễn đạt:

> Quyết định phúc khảo làm mất căn cứ đăng ký học lại **do chưa đạt CSDL ở lần học gốc**. Các quyền khác được đánh giá theo chính sách và hoàn cảnh tương ứng.

Một sinh viên có thể bị chặn đăng ký học lại từ trước vì lý do khác. Khi kết quả chuyển thành đạt, hệ thống không nhất thiết có thay đổi quan sát được từ “được” sang “không được”; điều bắt buộc là quyết định mới không còn dựa vào điểm cũ.

## 6. Thiết kế quyền học lại theo căn cứ, không theo màn hình

### 6.1. Nội dung một quyết định quyền đăng ký

Một kết quả kiểm tra quyền đăng ký có ích cho học vụ cần trả lời được:

| Thông tin | Ví dụ phù hợp với tình huống |
|---|---|
| Loại yêu cầu | Học lại do chưa đạt hoặc học cải thiện |
| Học phần được xét | CSDL |
| Kết quả được dùng | Phiên bản chính thức có điểm 5,2 |
| Chính sách | Minh Sơn, HV-2026.1 |
| Chương trình/khóa | Chương trình thực sự của sinh viên trong hồ sơ |
| Kết luận và lý do | Không còn căn cứ học lại do chưa đạt từ lần học gốc |
| Thời điểm kiểm tra | Thời điểm nhận yêu cầu và mốc chốt xét theo quy định của trường |

Thông báo trên màn hình không phải nguồn quyết định duy nhất. Bộ phận học vụ, cổng sinh viên và bước xác nhận đăng ký phải dựa trên cùng kết quả hiện hành.

### 6.2. Không chuyển ngầm “học lại” thành “học cải thiện”

Hai yêu cầu có thể dùng cùng lớp giảng dạy nhưng mang ý nghĩa học vụ khác nhau:

- **Học lại do chưa đạt:** xuất phát từ một kết quả chưa đạt.
- **Học cải thiện:** thực hiện khi đã đạt, nếu chính sách của trường cho phép.

Sau khi điểm là 5,2, một yêu cầu mang lý do học lại do điểm 4,8 không thể được tiếp tục phê duyệt với lý do cũ. Nếu sinh viên vẫn muốn học, cần kiểm tra khả năng học cải thiện, quy tắc thay thế điểm và sự đồng ý của sinh viên theo quy trình được trường cho phép.

Không tự đổi loại đăng ký để “giúp hồ sơ chạy tiếp”. Cách làm đó có thể tạo ra nghĩa vụ học phí hoặc thay đổi cách tính điểm mà sinh viên chưa lựa chọn.

### 6.3. Kiểm tra lại ở thời điểm chốt

Một kiểm tra lúc mở màn hình có thể đã lỗi thời khi sinh viên bấm xác nhận. Nếu kết quả phúc khảo đổi trong khoảng đó, bước quyết định đăng ký cần sử dụng phiên bản kết quả mới nhất có hiệu lực theo chính sách.

Ví dụ thứ tự nghiệp vụ:

- Yêu cầu học lại được lập khi điểm còn 4,8.
- Kết quả 5,2 chính thức có hiệu lực.
- Hồ sơ học lại mới được đưa tới bước xét duyệt.

Hồ sơ không được duyệt dựa vào ảnh chụp dữ liệu 4,8 chỉ vì đó là điểm lúc lập yêu cầu. Trường cần xác nhận rõ mốc chốt xét; hồ sơ đã được xác nhận trước mốc thay đổi phải đi theo nhánh xử lý hồ sơ hiện hữu, không bị coi như một yêu cầu mới.

## 7. Xử lý hồ sơ học lại đã phát sinh

Việc tính lại quyền và việc xử lý một hồ sơ đã tạo phải được theo dõi riêng.

| Tình trạng hồ sơ học lại khi kết quả 5,2 có hiệu lực | Hành động có thể xác định từ dữ kiện | Phần cần chính sách hoặc quyết định bổ sung |
|---|---|---|
| Chưa có hồ sơ | Cập nhật căn cứ quyền; không cho tạo học lại do kết quả 4,8 cũ | Có cho học cải thiện không |
| Mới lưu nháp | Báo dữ kiện đã thay đổi; kiểm tra lại trước khi nộp | Cách xử lý bản nháp, thời gian giữ nháp |
| Đã nộp, đang chờ xét | Đánh dấu cần xét lại; không phê duyệt bằng kết quả 4,8 | Từ chối, yêu cầu đổi loại hay cho rút theo quy trình nào |
| Đang chờ chỗ | Kiểm tra lại điều kiện trước khi mời/xác nhận; không để hàng chờ vượt qua quy tắc học vụ | Cách kết thúc vị trí chờ và thông báo theo chính sách |
| Đã xác nhận, chưa bắt đầu học | Tạo công việc xử lý tác động, liên kết với quyết định phúc khảo | Có hủy không, ai duyệt, có được chuyển sang cải thiện không, học phí và chỗ học xử lý thế nào |
| Đã bắt đầu hoặc đã có kết quả ở lần học lại | Giữ nguyên dấu vết cả hai lần học; chuyển xử lý học vụ có thẩm quyền | Cách chọn kết quả, công nhận tín chỉ, xử lý nghĩa vụ và báo cáo |

Dữ kiện không cho phép khẳng định mọi lần học lại sẽ bị hủy hoặc mọi khoản phí đều được hoàn. Chính sách rút học phần đúng hạn ở một ca khác không thể tự áp sang hồ sơ này chỉ vì cùng là CSDL.

Nếu có quyết định hủy/chuyển loại hợp lệ, phải cập nhật các hệ quả được quyết định đó bao phủ, chẳng hạn quyền học trên hệ thống và trạng thái chỗ. Không thu hồi quyền học hoặc trả chỗ trước rồi mới tìm căn cứ sau.

Nếu hồ sơ còn chờ xử lý thủ công, trạng thái tổng thể phải thể hiện **đã sửa kết quả, còn tồn đọng tác động đăng ký**. Không gắn nhãn “hoàn tất mọi tác động” chỉ vì bảng điểm đã hiển thị 5,2.

## 8. Tính lại điểm và tín chỉ tích lũy

### 8.1. Phần có thể kết luận bằng số

Với ngưỡng đạt được cho:

- Trước phúc khảo: **4,8 < 5,0**, chưa đạt.
- Sau phúc khảo: **5,2 ≥ 5,0**, đạt.
- Mức điều chỉnh điểm trên thang đang xét: **5,2 − 4,8 = 0,4**.
- Khối lượng học phần CSDL: **3 tín chỉ**.

Nếu trước đó 3 tín chỉ CSDL chưa được tính vào tín chỉ đạt, và không có kết quả khác đã được công nhận thay thế cho cùng yêu cầu, tổng tín chỉ tích lũy tăng **3 tín chỉ**. Đây là kết luận có điều kiện, không phải lệnh cộng 3 vô điều kiện vào mọi hồ sơ.

### 8.2. Phần không thể tính từ đề

Không đủ dữ kiện để đưa ra điểm trung bình tích lũy mới. Ít nhất còn thiếu:

- Bảng quy đổi điểm và cách làm tròn.
- Những lần học được tính hoặc thay thế.
- Tổng tín chỉ tham gia tính trung bình.
- Chính sách xử lý kết quả chuyển đổi, tương đương hoặc học lại.
- Chương trình áp dụng và phạm vi báo cáo cần tính lại.

Không lấy chênh lệch 0,4 cộng thẳng vào điểm trung bình. Chênh lệch đó là thay đổi của một học phần, không phải thay đổi của toàn bộ điểm trung bình.

Nếu chính sách đã được xác nhận dùng trung bình có trọng số và giữ nguyên tập học phần được tính, nguyên tắc là thay đóng góp cũ bằng đóng góp mới theo số tín chỉ; vẫn phải áp dụng đúng quy đổi và làm tròn. Nếu tập học phần được tính cũng đổi, phải tính lại từ tập kết quả được chọn, không chỉ sửa tử số.

### 8.3. Phải tách ba câu hỏi

| Câu hỏi | Ví dụ quyết định cần có |
|---|---|
| Lần học CSDL này có đạt không? | Có, 5,2 ≥ 5,0 trong ca giả lập |
| Chương trình có công nhận thêm 3 tín chỉ không? | Kiểm tra CSDL thuộc yêu cầu nào và đã được đáp ứng bởi kết quả khác chưa |
| Điểm nào tham gia điểm trung bình? | Dùng quy tắc chọn kết quả và thang điểm của đúng chính sách |

Một kết quả tương đương hoặc chuyển đổi có thể đã đáp ứng yêu cầu chương trình. Vì vậy, hệ thống phải phân biệt **tín chỉ của lần học**, **tín chỉ được công nhận cho yêu cầu chương trình** và **tín chỉ dùng tính trung bình**. Ba con số không mặc nhiên có cùng cách cộng.

Với học phần trong nhóm tự chọn, phải kiểm tra cách gắn học phần vào nhóm và quy tắc chống đếm trùng. Bài này không đủ dữ kiện để kết luận sinh viên hoàn thành nhóm tự chọn hoặc đủ điều kiện tốt nghiệp.

### 8.4. Tính lại thay vì cộng dồn sự kiện

Nguyên tắc kiểm soát:

> Kết quả tích lũy được dựng từ tập kết quả chính thức đang có hiệu lực và quy tắc công nhận; việc nhận lại cùng quyết định không làm xuất hiện thêm tín chỉ.

Nếu một quyết định được đồng bộ hai lần, lần thứ hai chỉ xác nhận trạng thái đã đúng. Không cộng thêm 3 tín chỉ lần nữa. Lịch sử vẫn giữ điểm 4,8, nhưng điểm đó không đồng thời đóng góp như một kết quả hiện hành bên cạnh 5,2 của cùng lần học.

## 9. Luồng xử lý liên chức năng

Luồng dưới đây là thiết kế đề xuất để phân tích và thống nhất trách nhiệm; tên bộ phận thực tế cần được Minh Sơn xác nhận.

```mermaid
flowchart TD
    A["Tiếp nhận quyết định phúc khảo"] --> B["Đối chiếu sinh viên, lần học và kết quả gốc"]
    B --> C{"Đủ thẩm quyền và hiệu lực?"}
    C -->|Chưa| D["Chờ xác minh, giữ kết quả hiện hành"]
    D -->|Có căn cứ bổ sung| B
    C -->|Đủ| E["Cập nhật 5,2 hiện hành, giữ lịch sử 4,8"]
    E --> F["Xác định lần học đạt theo HV-2026.1"]
    F --> G["Tính lại căn cứ đăng ký mới"]
    G --> H{"Có hồ sơ học lại hiện hữu?"}
    H -->|Có| I["Phân loại, chuyển xử lý đúng thẩm quyền"]
    H -->|Không| J["Đối chiếu chương trình và tập kết quả được chọn"]
    I --> J
    J --> K["Tính lại tích lũy, không cộng theo số thông báo"]
    K --> L["Đối soát phiên bản ở các chức năng liên quan"]
    L --> M{"Tất cả tác động bắt buộc đã xác nhận?"}
    M -->|Chưa| N["Giữ việc còn mở, ghi người xử lý"]
    N --> L
    M -->|Đủ| O["Thông báo đúng phạm vi và đóng tác động phúc khảo"]
```


| Bước | Trách nhiệm nghiệp vụ | Kết quả cần có |
|---|---|---|
| 1. Kiểm tra quyết định | Bộ phận quản lý phúc khảo/học vụ | Đúng hồ sơ, đúng thẩm quyền, xác định mốc hiệu lực và phiên bản |
| 2. Cập nhật kết quả | Bộ phận quản lý điểm | 5,2 là điểm hiện hành, 4,8 được giữ trong lịch sử |
| 3. Xét kết quả học phần | Học vụ theo HV-2026.1 | Lần học gốc chuyển sang đạt |
| 4. Tính lại quyền | Bộ phận/chức năng đăng ký học phần | Quyền học lại do chưa đạt không còn dựa vào 4,8 |
| 5. Rà hồ sơ liên quan | Học vụ và bộ phận quản lý lớp | Hồ sơ học lại được tái xét hoặc chuyển xử lý đúng thẩm quyền |
| 6. Tính lại tích lũy | Chức năng chương trình và kết quả học tập | Tín chỉ và điểm tích lũy được tính theo chương trình áp dụng |
| 7. Đối soát và thông báo | Đầu mối học vụ | Ghi nhận đã hoàn tất hoặc còn mục nào đang chờ |

Các bất biến nghiệp vụ cần thống nhất:

1. Một lần học chỉ có một phiên bản điểm hiện hành cho cùng chỉ tiêu kết quả.
2. Quyết định chính thức dùng để xác định đạt và quyền đăng ký phải truy vết được về cùng phiên bản kết quả.
3. Không tạo thêm lần thi hay lần học chỉ để ghi điểm phúc khảo.
4. Không duyệt yêu cầu học lại mới bằng điểm 4,8 đã bị thay thế.
5. Không tính trùng 3 tín chỉ khi đồng bộ lại.
6. Không xóa lịch sử hoặc tự hủy hồ sơ học lại đã xác nhận khi chưa có căn cứ.
7. Chỉ đánh dấu hoàn tất toàn chuỗi khi những tác động bắt buộc đã được đối soát.

Trong hệ thống có các chức năng cập nhật không đồng thời, cần có trạng thái theo dõi tác động còn thiếu. Nếu điểm đã đổi mà quyền đăng ký chưa đổi, đây là một việc chưa hoàn tất, không phải một kết quả kinh doanh chấp nhận được lâu dài. Cơ chế ngăn quyết định đăng ký dựa trên dữ liệu cũ phải được thiết kế rõ, thay vì chỉ dặn sinh viên tải lại trang.

## 10. Thông báo và dấu vết phục vụ giải trình

### 10.1. Thông báo kết quả đúng mức chắc chắn

Ví dụ thông báo học vụ:

> Kết quả phúc khảo CSDL của lần học trong kỳ 2026-1 đã được cập nhật từ 4,8 thành 5,2 theo quyết định được phê duyệt. Theo chính sách giả lập HV-2026.1 của Trường Minh Sơn, kết quả này là đạt. Căn cứ học lại do chưa đạt từ lần học này không còn áp dụng.

Nếu sinh viên đã có hồ sơ học lại, thêm thông tin đúng với thực tế:

> Hồ sơ học lại liên quan đang được học vụ xem xét theo trạng thái hiện tại. Chưa có quyết định hủy hoặc chuyển loại đăng ký.

Chỉ thông báo “đã cập nhật điểm tích lũy” khi bước đó thực sự hoàn tất. Nếu còn chờ, nêu rõ phần đang xử lý. Không hứa hoàn học phí hoặc hoàn thành tốt nghiệp từ riêng kết quả này.

### 10.2. Dấu vết cần trả lời được

- Ai phê duyệt điểm 5,2, căn cứ quyết định nào?
- Điểm nào bị thay thế, thuộc lần học và lần thi nào?
- Quy tắc HV-2026.1 và chương trình nào được dùng để xét đạt, công nhận tín chỉ?
- Quyền học lại được tính lại khi nào, lý do trước/sau là gì?
- Hồ sơ học lại nào đã được rà soát; quyết định xử lý là gì?
- Khi nào tích lũy được tính lại và bằng phiên bản dữ liệu nào?
- Còn tác động nào đang chờ, ai chịu trách nhiệm xử lý?

Lưu dấu vết điều chỉnh không có nghĩa mọi vai trò đều được xem toàn bộ hồ sơ phúc khảo. Phạm vi hiển thị phải phù hợp trách nhiệm học vụ và quyền truy cập của từng người.

## 11. Bộ tiêu chí chấp nhận để tự đối chiếu

Đây là các tình huống chấp nhận nghiệp vụ được đề xuất cho bài học, không phải kết quả đã chạy kiểm thử trên một hệ thống.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| PK-01 | Có đơn phúc khảo nhưng chưa có kết quả chính thức | Không tự đổi thành 5,2 hoặc tự công nhận đạt; xử lý tạm thời nếu có phải dựa vào quy định riêng |
| PK-02 | Quyết định hợp lệ cho đúng lần học, điểm chính thức đổi 4,8 → 5,2 | Điểm hiện hành là 5,2, lần học đạt; lịch sử còn 4,8 |
| PK-03 | Sau PK-02, tạo yêu cầu học lại do chưa đạt từ lần học này | Không chấp nhận căn cứ 4,8 cũ; giải thích bằng kết quả hiện hành |
| PK-04 | Sau PK-02, sinh viên muốn học cải thiện | Không tự kết luận được phép hoặc bị cấm; áp dụng chính sách cải thiện đã xác nhận |
| PK-05 | Yêu cầu học lại còn chờ xét được lập trước khi điểm đổi | Tái xét bằng kết quả hợp lệ tại mốc chốt; không phê duyệt máy móc bằng dữ liệu lúc lập |
| PK-06 | Đã có lần đăng ký học lại được xác nhận | Ghi nhận tác động và chuyển xử lý theo thẩm quyền; không tự xóa, hủy, chuyển loại hay hoàn tiền |
| PK-07 | Nhận lại cùng quyết định đã xử lý | Không thêm lần thi, lần học hoặc thêm 3 tín chỉ; trạng thái vẫn nhất quán |
| PK-08 | Quyết định chỉ đúng mã CSDL nhưng sai lần học hoặc sai sinh viên | Không ghi vào hồ sơ không khớp; yêu cầu xử lý sai lệch |
| PK-09 | Có kết quả khác đã công nhận cùng yêu cầu 3 tín chỉ | Không cộng trùng; xét quy tắc chọn và công nhận kết quả của đúng chương trình |
| PK-10 | Điểm đã đổi nhưng chức năng đăng ký/tích lũy còn dùng phiên bản cũ | Chuỗi tác động chưa hoàn tất; phát hiện, đối soát và cập nhật phần còn thiếu |
| PK-11 | Dữ liệu thực tế cho biết 5,2 chỉ là điểm thi thành phần | Tính lại điểm tổng kết theo công thức được duyệt; không áp trực tiếp kết luận của đề cho dữ liệu khác loại |
| PK-12 | Có quyết định hiệu lực hồi tố khi kỳ đã khóa | Theo quy trình điều chỉnh được trường cho phép, giữ dấu vết; không tự đổi kỳ hoặc âm thầm sửa báo cáo đã chốt |

## Bài thực hành

Bốn bài là các ca độc lập, dùng Trường Minh Sơn, HV-2026.1 và dữ kiện học vụ 4,8 → 5,2 của bài. Các giả định bổ sung được nêu ngay tại từng đề; không coi chúng là kết luận cho ca A/B/C hoặc hồ sơ khác.

### Bài 1. Đổi kết quả, giữ đúng lần học

Trong hồ sơ đã xác minh của một người học, quyết định hợp lệ sửa điểm chính thức của đúng lần học CSDL từ 4,8 thành 5,2. Không có yêu cầu học lại hiện hữu, không có kết quả nào khác đáp ứng cùng yêu cầu 3 tín chỉ; chương trình áp dụng đã xác nhận công nhận lần học này. Các tham số tính trung bình chưa được cung cấp.

Lập bảng trước/sau với bốn hàng: kết quả lần học, căn cứ học lại do chưa đạt, tín chỉ được công nhận và khả năng xác định điểm trung bình. Nêu hai bằng chứng cần giữ để không tạo nhầm một lần học mới.

### Bài 2. Quyết định chưa bao phủ hồ sơ đích

Ca độc lập có hai yêu cầu xử lý: PK-X chỉ là ảnh đề xuất 5,2 do người học cung cấp; PK-Y là quyết định đã duyệt cho CSDL nhưng mã lần đăng ký khác với hồ sơ đang được chọn. Chưa có kết luận xác minh thêm cho cả hai. Hãy xác định với mỗi yêu cầu có được đổi điểm, công nhận đạt hay cập nhật tích lũy không; viết lý do, trạng thái xử lý và phần căn cứ phải kiểm tra. Không giả định PK-Y sai pháp lý chỉ vì không khớp hồ sơ đang chọn.

### Bài 3. Đã có đăng ký học lại được xác nhận

Ca độc lập: quyết định 5,2 hợp lệ, nhưng trước đó người học đã có đăng ký học lại được xác nhận. Chưa biết chính sách hủy, cải thiện hoặc học phí; nguồn điểm đã đổi trong khi chức năng đăng ký vẫn dùng bản 4,8. Hãy lập ba đầu việc độc lập cho kết quả học phần, quyền tạo yêu cầu mới và đăng ký hiện hữu; ghi việc nào làm được ngay, việc nào cần quyết định bổ sung. Soạn hai câu thông báo không hứa hoàn phí hay tự trả chỗ.

### Bài 4. Thiết kế nghiệm thu đồng bộ và chống lặp

Ca độc lập dùng các điều kiện công nhận của Bài 1. Cùng một quyết định hợp lệ được gửi lại ba lần. Lần đầu nguồn điểm đã ghi 5,2 nhưng quyền đăng ký và tích lũy chưa được cập nhật; lần sau hai chức năng phụ thuộc xác nhận đã dùng cùng phiên bản mới. Viết ít nhất bốn tiêu chí Given–When–Then phủ: bản cập nhật chưa hoàn tất, xử lý lặp, trạng thái cuối và tình huống nguồn đổi trước bước phê duyệt yêu cầu đăng ký. Nêu bộ dấu vết phải lưu và con số thay đổi tín chỉ sau khi toàn bộ chuỗi hoàn tất.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** trước là chưa đạt vì 4,8 < 5,0, sau là đạt vì 5,2 ≥ 5,0. Căn cứ học lại do chưa đạt từ lần này không còn dùng được; không suy ra quyền học cải thiện. Tín chỉ công nhận tăng 3 trong phạm vi giả định đã nêu, điểm trung bình mới chưa xác định vì thiếu quy đổi, tập tính và trọng số. Giữ liên kết sinh viên/lần đăng ký/lần thi gốc và quyết định/phiên bản điểm cũ–mới; vẫn là cùng một lần học, không tạo một kết quả cộng thêm.
2. **Bài 2:** PK-X chưa cho phép đổi chính thức, công nhận đạt hoặc tính tích lũy theo 5,2; cần kiểm chứng quyết định có thẩm quyền và mốc hiệu lực. PK-Y không được ghi vào hồ sơ đang chọn vì sai liên kết đích; cần tìm đúng sinh viên, lần đăng ký, kết quả gốc và phạm vi quyết định hoặc chuyển xử lý sai lệch. Giữ kết quả hiện hành của hồ sơ đang chọn, ghi trạng thái chờ xác minh; một quyết định có thể hợp lệ cho hồ sơ khác nên không tự hủy nó.
3. **Bài 3:** nguồn điểm giữ 5,2 hiện hành và lịch sử 4,8; quyền tạo yêu cầu mới phải tính lại để không duyệt bằng căn cứ đã thay thế, không chờ xử lý đăng ký cũ mới sửa phần này. Đăng ký đã xác nhận được liên kết vào hồ sơ tác động và chuyển thẩm quyền kết luận hủy, đổi loại hoặc giữ theo chính sách, chưa tự thu hồi quyền/chỗ hoặc hoàn tiền. Thông báo: “Kết quả CSDL của lần học gốc đã cập nhật thành 5,2 và đạt theo HV-2026.1; căn cứ học lại do chưa đạt từ điểm cũ không còn áp dụng. Đăng ký học lại đã xác nhận đang được xem xét, chưa có quyết định hủy, chuyển loại hoặc hoàn học phí.”
4. **Bài 4:** các tiêu chí mẫu:
   - **Given** điểm là 5,2 nhưng hai chức năng phụ thuộc chưa xác nhận, **When** đối soát, **Then** báo chuỗi tác động chưa hoàn tất và không phê duyệt đăng ký mới bằng 4,8.
   - **Given** cùng quyết định, cùng kết quả đích và phiên bản đã được ghi nhận, **When** nhận lại thông báo, **Then** không tạo thêm lần học, lần thi hay khoản cộng 3 tín chỉ; vẫn theo dõi những tác động chưa xác nhận.
   - **Given** điểm, quyền và tích lũy đã đối soát cùng phiên bản, **When** đóng xử lý, **Then** kết quả đạt, căn cứ học lại cũ không còn dùng và tổng tín chỉ chỉ tăng 3 so với trước, không phải 9; không tuyên bố đủ tốt nghiệp.
   - **Given** yêu cầu đăng ký được lập trên 4,8, **When** đến bước quyết định đã có 5,2 hợp lệ, **Then** kiểm tra lại trên kết quả có hiệu lực theo chính sách, không kế thừa kết luận từ màn hình cũ.
   - Dấu vết gồm định danh nguồn và lần học, quyết định, điểm/phiên bản cũ–mới, căn cứ chương trình, từng trạng thái xác nhận, người xử lý, mốc thực tế và lý do việc còn mở; giữ lịch sử chứ không ghi đè lần đầu thành đã hoàn tất ngay.

</details>

## Câu hỏi tự kiểm tra

### Sáu câu hỏi tự giải

1. Sinh viên vừa nộp đơn và gửi ảnh cho thấy điểm đề xuất là 5,2. Có được mở ngay trạng thái đạt không?
2. Điểm 5,2 đã chính thức, nhưng màn hình đăng ký còn ghi “chưa đạt 4,8”. Nguồn nào cần làm căn cứ?
3. Sinh viên chưa có hồ sơ học lại và không có kết quả tương đương hoặc lần học khác đã được công nhận. Tín chỉ đạt thay đổi thế nào?
4. Sinh viên đã xác nhận một lần học lại. Có nên tự động hủy và hoàn học phí không?
5. Quyết định phúc khảo được gửi lại ba lần. Có phát sinh ba kết quả đạt hoặc 9 tín chỉ không?
6. Có thể kết luận điểm trung bình tích lũy mới hoặc đủ điều kiện tốt nghiệp chỉ từ 5,2 và 3 tín chỉ không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Không.** Điểm đề xuất và tài liệu người học cung cấp chưa thay thế được kết quả chính thức theo thẩm quyền.
2. **Kết quả chính thức hiện hành.** Cần sửa dữ liệu phụ thuộc và không cho phép bước quyết định đăng ký sử dụng điểm 4,8 đã hết hiệu lực.
3. **Tăng 3 tín chỉ**, với điều kiện kết quả được công nhận trong chương trình áp dụng và trước đó chưa được tính. Không suy ra điểm trung bình mới.
4. **Không từ dữ kiện hiện có.** Phải xử lý hồ sơ đã xác nhận theo chính sách và quyết định có thẩm quyền; cập nhật quyền tạo yêu cầu mới là việc riêng.
5. **Không.** Đây vẫn là một quyết định đối với cùng kết quả. Việc xử lý lặp không làm thay đổi tổng sau lần xử lý hợp lệ đầu tiên.
6. **Không.** Còn thiếu quy tắc tính điểm, tập kết quả được chọn và toàn bộ điều kiện chương trình. Đạt một học phần không đồng nghĩa hoàn thành chương trình.

</details>

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ sửa ô bảng điểm và báo hoàn tất | Quyền đăng ký vẫn dùng 4,8 hoặc tích lũy không khớp nguồn | Đối soát điểm, quyền và tích lũy theo cùng quyết định/phiên bản, giữ việc còn chờ đến khi có xác nhận |
| Coi phúc khảo là lần thi mới | Tăng sai số lần thi và tạo một kết quả mới để cộng | Ghi bản điều chỉnh của đúng kết quả gốc, giữ định danh lần đăng ký và lần thi |
| Tự chuyển học lại thành học cải thiện | Áp quyền hoặc nghĩa vụ chưa có chính sách và người học chưa chọn | Tính riêng căn cứ chưa đạt và chính sách cải thiện; chỉ chuyển loại khi đủ căn cứ/quy trình |
| Tự hủy mọi đăng ký học lại rồi hoàn phí | Không phân biệt nháp, chờ xét, đã xác nhận và đã học; ghép quy tắc rút đúng hạn của ca khác | Dùng bảng trạng thái ở mục 7, chuyển hồ sơ hiện hữu tới thẩm quyền và chỉ áp tác động được quyết định bao phủ |
| Cộng 3 tín chỉ theo mỗi thông báo | Đồng bộ lại cùng nguồn tạo tín chỉ ảo, hoặc trùng với công nhận đã có | Tính lại từ tập kết quả được chọn và căn cứ chương trình; nhận lại cùng quyết định không làm tổng tăng lần hai |
| Cộng trực tiếp 0,4 vào điểm trung bình | Nhầm độ tăng một học phần với trung bình có trọng số của toàn chương trình | Xác nhận quy đổi, trọng số, tập kết quả và làm tròn; thiếu thông tin thì không đưa ra GPA mới |
| Dùng một quy tắc thay điểm cho mọi khóa | Chương trình hoặc phiên bản chính sách khác bị áp nhầm | Chọn đúng hồ sơ chương trình và chính sách có hiệu lực; không mặc định CT2024 và CT2025 có cùng quy tắc |
| Xóa điểm 4,8 sau khi ghi 5,2 | Không giải thích được căn cứ của quyết định học vụ trước đó | Giữ lịch sử kết quả và quan hệ thay thế, tách bản hiện hành khỏi bản được dùng tại thời điểm cũ |

## Checklist nghiệm thu / rà soát

- [ ] Xác định đúng sinh viên, chương trình, kỳ, lớp học phần, lần đăng ký và kết quả bị phúc khảo.
- [ ] Quyết định chỉ rõ điểm thành phần hay điểm làm căn cứ tổng kết; không tự dùng nhầm loại điểm.
- [ ] Có căn cứ thẩm quyền và mốc hiệu lực cho 5,2; đơn hoặc ảnh đề xuất không thay nguồn chính thức.
- [ ] Điểm hiện hành 5,2 đạt theo ngưỡng 5,0; lịch sử vẫn giữ 4,8 và liên kết điều chỉnh.
- [ ] Không tạo thêm lần thi, lần học hoặc đổi kỳ chỉ vì ngày ghi nhận phúc khảo.
- [ ] Quyền đăng ký mới không tiếp tục dùng căn cứ 4,8 của lần học đã được thay thế.
- [ ] Học lại do chưa đạt và học cải thiện được xét riêng; không chuyển loại âm thầm.
- [ ] Hồ sơ học lại hiện hữu được phân loại trạng thái, có người xử lý và căn cứ quyết định tác động.
- [ ] Tín chỉ được dựng từ tập công nhận hợp lệ, không đếm lại 3 tín chỉ khi cùng quyết định gửi lặp.
- [ ] GPA chỉ tính khi đủ quy đổi, trọng số, tập kết quả và quy tắc làm tròn của chương trình áp dụng.
- [ ] Các chức năng liên quan xác nhận cùng phiên bản; việc chưa hoàn tất vẫn hiển thị rõ và chặn quyết định dùng bản cũ.
- [ ] Thông báo đúng mức chắc chắn, không hứa hoàn phí/tốt nghiệp và không lộ toàn bộ hồ sơ phúc khảo cho vai trò không liên quan.

## 14. Kết luận

Trong ca giả lập của Trường Minh Sơn, HV-2026.1, điểm CSDL đổi chính thức từ **4,8 lên 5,2** làm lần học chuyển từ **chưa đạt sang đạt**. Căn cứ học lại do chưa đạt của lần học đó phải được cập nhật; quyền học cải thiện và cách xử lý một lần học lại đã tồn tại là các quyết định riêng.

Một hồ sơ hoàn chỉnh phải nối được quyết định phúc khảo với kết quả hiện hành, quyền đăng ký và cách tính tích lũy. Giữ đúng lần học, đúng chương trình, đúng phiên bản chính sách và không đếm trùng quan trọng hơn việc chỉ hiển thị một con điểm mới.

## Tài liệu tham khảo

Các quy tắc HV-2026.1, mức 4,8/5,2 và tác động minh họa là dữ kiện giả lập của Minh Sơn. Khi triển khai thật cần kiểm tra văn bản sửa đổi, chuyển tiếp, quy chế phúc khảo và cách chọn kết quả của đúng cơ sở/chương trình; không dùng bài học thay quyết định học vụ.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung đánh giá kết quả học tập và trách nhiệm cụ thể hóa quy chế của cơ sở để xác nhận nguồn quyết định, cách xét đạt và xử lý điều chỉnh; không suy cách quy đổi GPA hoặc quyền hoàn phí từ dữ kiện của bài. [Trang văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra nguyên tắc minh bạch tích lũy, công nhận tín chỉ và hồ sơ kết quả để tách kết quả học phần khỏi tín chỉ được chương trình dùng; đây là tham khảo mô hình, không quy đổi trực tiếp đơn vị hoặc thang điểm Việt Nam sang ECTS. [Hướng dẫn trên European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-DM: The PROV Data Model.** Tra quan hệ nguồn dữ liệu, hoạt động tạo/cập nhật, trách nhiệm và dẫn xuất để mô tả phiên bản điểm trước/sau cùng các tác động phụ thuộc; không dùng chuẩn dấu vết làm căn cứ thay quyền phê duyệt của nhà trường. [Đặc tả chính thức W3C](https://www.w3.org/TR/prov-dm/).

