# Nghiệm thu không hoàn thành thực tập trong kỳ dự kiến tốt nghiệp

> **Trọng tâm bài học:** Phân tích kết quả thực tập chưa đạt và tác động tới đúng đợt xét tốt nghiệp, từ xác minh giờ, phê duyệt đến cập nhật nguồn xét. **Nguyên tắc cốt lõi:** Chỉ công nhận tín chỉ từ kết quả có hiệu lực theo chương trình của khóa và phiên bản chính sách của cơ sở; đơn kiến nghị, điểm cao hay tên trong danh sách dự kiến không thay thế bằng chứng hoàn thành.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt kết luận không đạt với hồ sơ chưa đủ căn cứ kết luận.
2. Đặc tả luồng nghiệm thu thực tập không hoàn thành sát thời điểm xét tốt nghiệp.
3. Xác định đúng lần đăng ký, chương trình của khóa và phiên bản chính sách áp dụng.
4. Thiết kế các kiểm soát khi bổ sung hồ sơ, phúc khảo, học lại hoặc công nhận tín chỉ.
5. Viết tiêu chí nghiệm thu nghiệp vụ cho việc cập nhật kết quả học tập và tái xét tốt nghiệp.

## 1. Bài toán nghiệp vụ

Một sinh viên đã được đưa vào danh sách dự kiến tốt nghiệp nhưng kết quả nghiệm thu thực tập chưa đạt. Nhà trường cần xác định đồng thời:

- Thực tập thực sự không đạt hay hồ sơ chỉ đang thiếu xác minh?
- Kết quả nào có hiệu lực, thuộc lần đăng ký nào và dựa trên chính sách nào?
- Sinh viên được bổ sung minh chứng, đề nghị xem xét lại, gia hạn hay phải học lại?
- Kết quả đó ảnh hưởng thế nào tới số tín chỉ được công nhận và đợt xét tốt nghiệp?

Trong phạm vi phân tích nghiệp vụ giáo dục, nghiệm thu là quá trình kiểm tra minh chứng và đánh giá việc hoàn thành yêu cầu thực tập. Biên bản nghiệm thu không thay thế quyết định công nhận kết quả học phần. Danh sách **dự kiến tốt nghiệp** cũng không phải quyết định tốt nghiệp.

Điểm khó là các mốc nộp hồ sơ, đánh giá, công bố điểm, giải quyết kiến nghị và chốt danh sách có thể khác nhau. Hệ thống phải giữ được trạng thái trung gian, căn cứ quyết định và lịch sử thay đổi, thay vì dùng một cờ `hoanThanh = false` cho mọi tình huống.

## 2. Phân biệt các đối tượng trước khi xử lý

| Đối tượng | Ý nghĩa trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị trong chương trình, ví dụ `TTDN`, Thực tập doanh nghiệp, 4 tín chỉ | Đồng nhất mã học phần với một đợt thực tập cụ thể |
| Lớp học phần | Lần tổ chức học phần cho một nhóm sinh viên, có chỉ tiêu, lịch, đơn vị phụ trách | Đổi lớp tổ chức thành đổi nội dung yêu cầu của chương trình |
| Kỳ học | Khoảng thời gian đào tạo chứa lần tổ chức thực tập | Cho rằng kỳ học kết thúc là mọi hồ sơ tự động đạt hoặc trượt |
| Lần đăng ký | Quan hệ sinh viên đăng ký một học phần trong một lần học cụ thể | Ghi đè lần học cũ khi sinh viên học lại |
| Lần đánh giá nghiệm thu | Một lượt kiểm tra/đánh giá gắn với lần đăng ký, có biên bản và minh chứng | Coi mọi lượt bổ sung hồ sơ là một lần thi mới |
| Lần thi | Một lần dự thi nếu quy chế của cơ sở thực sự tổ chức hoạt động đó như kỳ thi | Tự sinh “thi lại thực tập” dù chính sách chỉ cho học lại hoặc đánh giá bổ sung |
| Đợt xét tốt nghiệp | Một đợt rà soát điều kiện và ra quyết định riêng | Đồng nhất với kỳ học hoặc ngày hoàn thành thực tập |

Với thực tập, có thể không tồn tại lần thi theo mô hình thi học phần thông thường. Khi đó, lần đánh giá nghiệm thu vẫn cần được quản lý riêng, còn liên kết lần thi để trống. Nếu cơ sở quy định bảo vệ hoặc thi cuối kỳ cho thực tập, phải ghi rõ cách ánh xạ và phiên bản quy định áp dụng.

Khóa luận là học phần khác nếu chương trình quy định như vậy. Việc không hoàn thành thực tập không tự tạo quyền thay bằng khóa luận, học phần tự chọn hay chứng nhận làm việc tại doanh nghiệp.

## 3. Tình huống học tập và bộ quy tắc giả lập

> Toàn bộ tên cơ sở, mã và mốc thời gian dưới đây là dữ liệu giả lập để phân tích. Đây không phải quy định chung của các trường hay hướng dẫn pháp lý. Khi triển khai, phải thay bằng văn bản của đúng cơ sở đào tạo, phạm vi áp dụng, hiệu lực và quy định chuyển tiếp đã được phê duyệt.

### 3.1. Hồ sơ đào tạo

| Dữ kiện | Giá trị giả lập |
|---|---|
| Cơ sở đào tạo | Cơ sở đào tạo Minh Hòa, mã `MH` |
| Chương trình của khóa | `CT-CNTT-K2022`, phiên bản `1.3` |
| Chính sách thực tập | `MH-HV-TT`, phiên bản `2026.2`, áp dụng cho lần đăng ký trong kỳ `2026-T1` của chương trình này |
| Chính sách xét tốt nghiệp | `MH-XTN`, phiên bản `2026.1`, áp dụng đợt `TN-2027-01` |
| Sinh viên | `SV22015`, khóa 2022, ngành Công nghệ thông tin |
| Học phần / lớp học phần | `TTDN`, 4 tín chỉ / `TTDN-2026T1-03` |
| Lần đăng ký hiện tại | `DK-TT-22015-01`, trạng thái đang đánh giá |
| Điều kiện trước khi đăng ký | Ít nhất 90 tín chỉ hợp lệ theo chương trình; đã được kiểm tra tại thời điểm đăng ký |
| Tín chỉ hợp lệ trước kết quả thực tập | 116 trên tổng yêu cầu 120; trong tình huống này mọi yêu cầu khác đã đáp ứng |
| Đợt dự kiến tốt nghiệp | `TN-2027-01` |

Điều kiện đạt học phần theo `MH-HV-TT/2026.2` gồm **đồng thời**: ít nhất 320 giờ được xác minh hợp lệ, báo cáo được tiếp nhận đúng hạn hoặc có gia hạn được duyệt, và điểm tổng kết ít nhất 5,0/10. Điểm nhận xét cao không bù được điều kiện số giờ bắt buộc.

Các kết quả trung gian như điểm của doanh nghiệp, điểm của giảng viên và số giờ xác minh phải được lưu riêng. Kết luận học phần chỉ được ban hành sau khi kiểm tra toàn bộ điều kiện bắt buộc.

### 3.2. Các mốc áp dụng

Mọi mốc dưới đây dùng giờ địa phương của cơ sở, múi giờ `Asia/Ho_Chi_Minh`. Hệ thống lưu cả thời điểm và múi giờ, không chỉ ngày.

| Mốc | Quy định giả lập |
|---|---|
| Hạn đề nghị gia hạn | 17:00 ngày 06/01/2027 |
| Hạn nộp hồ sơ thông thường | 17:00 ngày 08/01/2027 |
| Nghiệm thu ban đầu | Ngày 09/01/2027 |
| Hạn cập nhật kết quả để đưa vào nguồn xét đợt này | 17:00 ngày 12/01/2027 |
| Hạn tiếp nhận đề nghị xem xét lại | 17:00 ngày 15/01/2027 |
| Chốt dữ liệu xét tốt nghiệp | 17:00 ngày 18/01/2027 |

Trong bộ quy tắc này:

- Gia hạn không được tự động cấp. Quyết định phải có người có thẩm quyền, lý do, hạn mới và phạm vi được bổ sung.
- Phúc khảo hoặc xem xét lại kết luận có thể sửa sai về minh chứng, cách tính hoặc thủ tục. Nó không tự cho phép thực hiện thêm giờ sau thời hạn được phép.
- Kết quả xem xét lại đã được duyệt, công bố và đưa vào sổ kết quả trước thời điểm chốt có thể kích hoạt tái xét trong đợt hiện tại. Đơn còn đang xử lý tại thời điểm chốt chưa phải kết quả đạt.
- Quyết định có hiệu lực sau thời điểm chốt được xét ở đợt phù hợp kế tiếp. Mở lại đợt đã chốt cần quyết định ngoại lệ riêng, không phải thao tác sửa ngày trên hệ thống.
- Nếu phải học lại, sinh viên đăng ký lần mới trong lớp được phép mở; kết quả cũ vẫn được bảo toàn.

### 3.3. Kết quả ban đầu của sinh viên

Sinh viên nộp báo cáo đúng hạn. Điểm tổng hợp dự kiến là 6,8/10. Doanh nghiệp nhận xét tích cực nhưng hồ sơ chỉ xác minh được **280/320 giờ**. Chưa có quyết định gia hạn, chưa có quyết định công nhận tín chỉ thay thế, và chưa có hồ sơ kiến nghị được giải quyết.

Kết quả nghiệp vụ cần rút ra là không đạt điều kiện số giờ theo chính sách đã chọn, không phải “đạt vì điểm 6,8”. Khi kết luận được phê duyệt, sinh viên vẫn có 116 tín chỉ hợp lệ và chưa đáp ứng yêu cầu 120 tín chỉ của chương trình. Không được ghi nhận 4 tín chỉ thực tập chỉ vì sinh viên có tên trong danh sách dự kiến tốt nghiệp.

## 4. Các trạng thái phải tách riêng

Một hồ sơ có thể thiếu minh chứng nhưng chưa có kết luận học vụ. Một kết luận đã công bố có thể đang bị kiến nghị. Một sinh viên chưa đủ điều kiện ở lần rà soát đầu có thể đủ ở lần tái xét. Ba chiều trạng thái này không nên gộp lại.

| Chiều trạng thái | Giá trị minh họa | Điều cần bảo toàn |
|---|---|---|
| Hồ sơ thực tập | Nháp, đã nộp, cần bổ sung, đủ hồ sơ, đã khóa | Phiên bản tài liệu và hạn nộp áp dụng |
| Đánh giá nghiệm thu | Chờ đánh giá, chờ xác minh, đề xuất không đạt, đã phê duyệt không đạt, đã phê duyệt đạt | Căn cứ, người đánh giá, người phê duyệt |
| Kết quả học phần | Chưa công bố, đã công bố không đạt, đã công bố đạt, đã được điều chỉnh | Kết quả có hiệu lực và các phiên bản bị thay thế |
| Đề nghị xem xét lại | Đã nhận, đủ điều kiện thụ lý, đang xử lý, giữ nguyên, điều chỉnh, không thụ lý | Thời điểm nhận, phạm vi, quyết định giải quyết |
| Xét tốt nghiệp | Dự kiến, chờ kết quả, chưa đủ điều kiện, đủ điều kiện trình duyệt, đã có quyết định | Đợt xét, nguồn dữ liệu và thời điểm chốt |

### Ví dụ chuyển trạng thái của nhánh không đạt

```mermaid
flowchart TD
    A[Hồ sơ đã nộp] --> B[Đánh giá và xác minh]
    B --> C{Đủ căn cứ kết luận?}
    C -->|Chưa| D[Chờ xác minh hoặc bổ sung đúng quyền hạn]
    D --> B
    C -->|Đủ| E{Đáp ứng toàn bộ điều kiện?}
    E -->|Có| F[Trình phê duyệt đạt]
    E -->|Không| G[Trình phê duyệt không đạt]
    F --> H[Công bố kết quả và lý do]
    G --> H
    H --> I{Có đề nghị được thụ lý?}
    I -->|Có| J[Xử lý xem xét lại]
    J --> K[Ban hành quyết định giữ nguyên hoặc điều chỉnh]
    I -->|Không| L[Lập phương án hoàn thành ở lần sau]
    K --> M[Cập nhật kết quả có hiệu lực và tái xét theo mốc đợt]
```

Sơ đồ không cho phép hệ thống tự chuyển sang đạt khi hết hạn kiến nghị. Hết hạn chỉ đóng một quyền tiếp nhận theo chính sách, không thay đổi bản chất kết quả.

## 5. Quy trình xử lý từ nghiệm thu đến xét tốt nghiệp

### Bước 1. Xác định đúng hồ sơ và phạm vi chính sách

Cán bộ phụ trách mở hồ sơ từ `DK-TT-22015-01`, đối chiếu sinh viên, học phần, lớp học phần, kỳ học và chương trình khóa 2022 phiên bản 1.3. Không chọn chính sách mới nhất chỉ vì nó mới được nhập vào hệ thống.

Ghi lại bộ chính sách áp dụng và quy tắc chuyển tiếp nếu có. Nếu sinh viên chuyển ngành hoặc chuyển chương trình, cần căn cứ quyết định chuyển và bản đối chiếu yêu cầu còn thiếu; không âm thầm dùng chương trình của khóa hiện tuyển.

### Bước 2. Phân loại vấn đề trước khi đề xuất không đạt

| Tình huống | Phân loại đúng | Xử lý nghiệp vụ |
|---|---|---|
| Đã thực hiện đủ giờ nhưng giấy xác nhận chưa được xác minh | Thiếu căn cứ xác minh | Giữ trạng thái chờ; kiểm tra quyền bổ sung và thời hạn |
| Chỉ thực hiện 280 giờ, hồ sơ đã đủ căn cứ | Không đạt điều kiện bắt buộc | Lập đề xuất không đạt, nêu thiếu 40 giờ |
| Báo cáo nộp ngoài hạn nhưng có quyết định gia hạn hợp lệ | Nộp theo hạn được duyệt | So thời điểm nộp với hạn mới, không dùng hạn mặc định |
| Có tranh chấp cách cộng giờ, thiếu biên bản hoặc người đánh giá chưa xác nhận | Chưa đủ căn cứ kết luận | Làm rõ dữ liệu; không mặc định cho đạt hoặc không đạt |
| Đã có kết quả không đạt, sinh viên gửi kiến nghị | Kết quả có hiệu lực kèm hồ sơ xem xét lại | Theo dõi song song, không xóa kết quả đã công bố |

Cần tách số giờ sinh viên khai báo, số giờ doanh nghiệp xác nhận, số giờ bị trùng và số giờ được nhà trường chấp nhận. Ví dụ 320 giờ khai báo với 40 giờ chưa được chấp nhận không đồng nghĩa đã có 320 giờ hợp lệ.

### Bước 3. Lập và phê duyệt kết luận

Hồ sơ trình duyệt tối thiểu gồm:

- Mã lần đăng ký và lần đánh giá.
- Minh chứng được sử dụng, phiên bản và thời điểm tiếp nhận.
- Số giờ được chấp nhận, các khoảng không được chấp nhận và lý do.
- Điểm thành phần, công thức theo chính sách và kết quả kiểm tra các điều kiện bắt buộc.
- Đề xuất kết luận, căn cứ chính sách, người đề xuất và người phê duyệt theo phân quyền của cơ sở.

Không lấy một ô ghi chú tự do “thiếu giờ” làm toàn bộ căn cứ quyết định. Lý do nên có mã nghiệp vụ như `INSUFFICIENT_VERIFIED_HOURS` kèm diễn giải đọc được: “Đã xác minh 280 giờ, yêu cầu 320 giờ; còn thiếu 40 giờ”.

### Bước 4. Công bố kết quả và thông báo tác động

Sau khi phê duyệt, công bố kết quả cho sinh viên qua kênh được cơ sở quy định. Thông tin phải phân biệt rõ:

1. Kết luận học phần và lý do.
2. Tín chỉ được công nhận: 0 trong lần hiện tại nếu kết quả không đạt.
3. Ảnh hưởng: chưa đủ điều kiện học phần bắt buộc cho đợt dự kiến, chưa phải quyết định buộc thôi học hay kết luận vĩnh viễn không được tốt nghiệp.
4. Quyền đề nghị xem xét lại, hạn tiếp nhận, nơi tiếp nhận và loại minh chứng cần có.
5. Phương án tiếp theo nếu kết quả được giữ nguyên, cùng những nội dung còn chờ xác nhận.

Ví dụ thông báo nghiệp vụ:

> Lần đăng ký DK-TT-22015-01 được kết luận không đạt do chỉ có 280/320 giờ thực tập được xác minh. Kết quả này chưa đáp ứng học phần TTDN theo CT-CNTT-K2022 phiên bản 1.3. Hồ sơ dự kiến tốt nghiệp TN-2027-01 đang thiếu yêu cầu thực tập. Bạn có thể gửi đề nghị xem xét lại đến 17:00 ngày 15/01/2027 theo hướng dẫn của cơ sở. Việc gửi đơn không tự làm thay đổi kết quả hiện hành.

Thông báo không nên hứa chắc kịp tốt nghiệp khi kết quả xem xét lại, lịch hội đồng hoặc khả năng mở lớp vẫn chưa được quyết định.

### Bước 5. Xử lý nhánh khắc phục phù hợp

Mỗi nhánh cần một căn cứ độc lập. Không dùng nút chung “cho qua để tốt nghiệp”.

| Nhánh | Khi nào có thể dùng | Không được suy diễn |
|---|---|---|
| Bổ sung minh chứng | Hoạt động đã thực hiện hợp lệ nhưng hồ sơ thiếu, còn quyền bổ sung theo chính sách/quyết định | Nộp giấy mới không chứng minh đã làm thêm giờ đúng hạn |
| Gia hạn | Có hồ sơ, thẩm quyền và quyết định cho phép, nêu rõ thời gian và phạm vi | Đang dự kiến tốt nghiệp không tự được gia hạn |
| Phúc khảo/xem xét lại | Có cơ sở xem xét điểm, số giờ, chứng cứ hoặc thủ tục theo quy định của cơ sở | Không tự chuyển thành đợt thực tập mới hoặc thi lại |
| Học lại | Lần hiện tại không đạt và chương trình yêu cầu hoàn thành học phần | Không sửa mã kỳ học của lần cũ thành kỳ sau |
| Công nhận tín chỉ | Có quy trình đánh giá tương đương và quyết định công nhận được phép áp dụng | Kinh nghiệm làm việc hoặc lời đồng ý của doanh nghiệp chưa phải tín chỉ |

### Bước 6. Cập nhật nguồn xét tốt nghiệp và kết thúc hồ sơ

Bộ phận quản lý kết quả phải công bố phiên bản kết quả có hiệu lực trước khi bộ phận xét tốt nghiệp dùng nó. Nguồn xét cần cho biết đã nhận phiên bản nào và ở thời điểm nào.

Với kết quả không đạt còn hiệu lực, giữ yêu cầu `TTDN` ở trạng thái chưa đáp ứng. Nếu đến mốc chốt vẫn như vậy, loại khỏi danh sách đủ điều kiện của **đợt này** với lý do cụ thể. Giữ hồ sơ dự kiến và lịch sử xét, không xóa sinh viên khỏi toàn bộ hệ thống đào tạo.

Nếu kết quả được điều chỉnh thành đạt đúng điều kiện và đúng thời điểm, chạy lại kiểm tra toàn bộ chương trình. Không chỉ cộng 4 tín chỉ rồi mặc định tốt nghiệp; các điều kiện khác vẫn phải được kiểm chứng từ dữ liệu có hiệu lực của đợt xét.

## 6. Quy tắc quyết định cần đặc tả

### 6.1. Bảng quyết định cốt lõi

Các dòng sau áp dụng bộ chính sách giả lập ở mục 3, không áp dụng mặc định cho cơ sở khác.

| Điều kiện được xác minh | Quyết định học phần | Xử lý xét tốt nghiệp |
|---|---|---|
| 280 giờ, báo cáo đúng hạn, điểm 6,8 | Không đạt do thiếu giờ sau phê duyệt | Không công nhận 4 tín chỉ; chưa đủ yêu cầu thực tập |
| Chưa xác minh xong 40 giờ, chưa có đủ căn cứ | Chờ xử lý trong thời hạn được phép | Chờ kết quả; không đưa vào danh sách đủ điều kiện |
| Đã có quyết định điều chỉnh đạt và nguồn xét đã cập nhật trước mốc chốt | Dùng phiên bản đạt mới có hiệu lực | Tái xét toàn bộ điều kiện cho đợt hiện tại |
| Đơn xem xét lại còn đang xử lý tại mốc chốt | Kết quả hiện hành chưa thay đổi | Chưa đủ điều kiện tại thời điểm chốt |
| Quyết định điều chỉnh đạt có hiệu lực sau mốc chốt | Cập nhật học tập theo quyết định | Xét ở đợt tiếp theo, trừ khi có quyết định mở lại đợt |
| Có quyết định công nhận tương đương hợp lệ và dữ liệu đã vào nguồn xét đúng hạn | Yêu cầu có thể được đáp ứng theo quyết định đó | Kiểm tra ánh xạ chương trình, chống tính tín chỉ hai lần rồi tái xét |

Khi quy định dùng hai mốc “hạn cập nhật thông thường” và “mốc chốt sau giải quyết kiến nghị”, phải đặc tả loại quyết định nào được đi qua khoảng giữa hai mốc. Trong ví dụ này, kết quả nghiệm thu thông thường phải vào nguồn trước 12/01; quyết định xem xét lại được duyệt có đường cập nhật riêng trước 18/01. Không mở đường đó cho mọi sửa điểm muộn.

### 6.2. Quy tắc bất biến

- Một kết quả chỉ thuộc đúng một lần đăng ký. Đánh giá bổ sung cùng lần phải có liên kết, không tạo bản ghi vô chủ.
- Một lần đăng ký chỉ có một phiên bản kết quả hiện hành tại một thời điểm. Các phiên bản cũ vẫn tra cứu được.
- Không công nhận tín chỉ từ kết luận đang chờ phê duyệt, từ đơn kiến nghị hoặc từ danh sách dự kiến tốt nghiệp.
- Không tính lặp 4 tín chỉ nếu vừa có kết quả học lại đạt vừa có quyết định công nhận tương đương cho cùng yêu cầu.
- Không sửa thời điểm nộp, công bố hay hiệu lực để đưa hồ sơ vượt qua mốc chốt.
- Điểm, số giờ, quyết định và thời điểm chốt là các dữ kiện khác nhau; thay một dữ kiện không tự sửa các dữ kiện còn lại.
- Thay đổi chính sách không được làm mất dấu phiên bản từng dùng để ra kết luận.

## 7. Dữ liệu tối thiểu để truy vết và tái xét

| Nhóm dữ liệu | Trường nghiệp vụ quan trọng |
|---|---|
| Phạm vi áp dụng | Cơ sở, khóa, chương trình và phiên bản, chính sách và phiên bản, phạm vi chuyển tiếp |
| Định danh học tập | Sinh viên, học phần, lớp học phần, kỳ học, lần đăng ký, lần đánh giá; lần thi nếu thực sự có |
| Hồ sơ thực tập | Đơn vị tiếp nhận, khoảng thời gian thực tập, số giờ khai báo/xác minh/chấp nhận, báo cáo, xác nhận |
| Minh chứng | Mã tài liệu, phiên bản, nguồn cung cấp, thời điểm nhận, người xác minh, trạng thái chấp nhận, lý do loại |
| Kết quả | Điểm thành phần, điểm tổng hợp, các điều kiện bắt buộc, kết luận đề xuất/được duyệt/công bố |
| Điều chỉnh | Kết quả trước, kết quả thay thế, quyết định, lý do, người có thẩm quyền, thời điểm ban hành và hiệu lực |
| Khắc phục | Đơn gia hạn, hồ sơ xem xét lại, lần học lại liên quan, hồ sơ công nhận tín chỉ và phạm vi được công nhận |
| Xét tốt nghiệp | Đợt, mốc chốt, phiên bản dữ liệu nguồn, kết quả kiểm tra từng yêu cầu, lý do chưa đủ, lần tái xét |

Tài liệu xác nhận của doanh nghiệp có thể chứa dữ liệu cá nhân hoặc thông tin công việc. Phân quyền cần cho doanh nghiệp xem và xác nhận phần thuộc trách nhiệm của họ, không mặc định cho xem toàn bộ điểm, học phí hay hồ sơ tốt nghiệp của sinh viên. Nhật ký thao tác cần đủ chứng minh ai thay đổi gì mà không phát tán hồ sơ cho người không liên quan.

### Kiểm soát hai người sửa cùng lúc

Ví dụ cán bộ A đang giữ kết luận không đạt phiên bản 2, cán bộ B đã duyệt điều chỉnh lên phiên bản 3. Khi A lưu tiếp, hệ thống phải phát hiện phiên bản đã thay đổi và yêu cầu đọc lại. Không cho bản lưu cũ ghi đè kết quả mới chỉ vì gửi đến sau.

Đợt xét cũng cần giữ phiên bản nguồn. Một kết quả được điều chỉnh nhưng chưa truyền sang nguồn xét chưa đủ để báo “đã vào danh sách tốt nghiệp”. Cần nhận biết lỗi đồng bộ, thử lại không tạo trùng và đối soát kết quả mới nhất đã được tiếp nhận.

## 8. Học lại: kiểm tra chương trình và khả năng tổ chức thực tế

Nếu kết quả không đạt được giữ nguyên, cán bộ học vụ lập phương án cho lần đăng ký tiếp theo, ví dụ `DK-TT-22015-02` trong kỳ `2026-T2`. Đây là lần học mới, không phải đổi trạng thái lần 01 thành chưa học.

Trước khi xác nhận phương án, cần kiểm tra:

1. **Chương trình áp dụng:** TTDN còn là học phần bắt buộc của khóa 2022 hay đã có quyết định thay thế? Nếu mã học phần đổi, phải có bảng tương đương được duyệt.
2. **Điều kiện tiên quyết:** Dùng yêu cầu của chương trình và chính sách áp dụng cho lần đăng ký mới. Nếu điều kiện dựa trên học phần cụ thể, tổng số tín chỉ đủ chưa chắc thay được điều kiện đó.
3. **Trùng lịch:** Kiểm tra lịch thực tập bắt buộc, buổi hướng dẫn, bảo vệ hoặc nghiệm thu với các lớp học phần khác đã đăng ký. Không chỉ kiểm tra ngày bắt đầu và kết thúc kỳ học.
4. **Chỉ tiêu và suất cuối:** Khi hai sinh viên cùng xin suất cuối của lớp thực tập, chỉ một lần đăng ký được xác nhận theo quy tắc phân bổ của cơ sở. Việc một người đang chậm tốt nghiệp không tự tạo quyền vượt chỉ tiêu.
5. **Danh sách chờ:** Theo dõi thứ tự/ưu tiên, thời hạn nhận suất và cơ chế chuyển từ chờ sang đăng ký. Có tên trong danh sách chờ chưa phải đã có suất học lại.
6. **Kết quả cũ và học phí:** Giữ kết quả không đạt của lần 01. Áp dụng chính sách tính học phí, hoàn/khấu trừ nếu có cho lần mới; không tự thu hoặc tự miễn theo cảm tính.
7. **Đợt xét tiếp theo:** Chỉ ghi ngày dự kiến nếu lịch tổ chức và khả năng cập nhật kết quả đã được xác nhận. Không cam kết ngày tốt nghiệp từ riêng lịch mở lớp.

Nếu không có lớp phù hợp, kết quả đúng là “chưa có phương án đăng ký được xác nhận”, kèm đơn vị cần xử lý. Không tạo lớp ảo hoặc ghi hoàn thành để làm sạch danh sách chờ tốt nghiệp.

## 9. Phúc khảo và công nhận tín chỉ không được làm mất lịch sử

### 9.1. Phân biệt ba loại đề nghị

- **Sửa sai dữ liệu:** Nhập 280 thay vì 320 trong khi tài liệu đã được xác minh hợp lệ. Cần quy trình sửa dữ liệu có chứng cứ, thẩm quyền và lịch sử trước/sau.
- **Xem xét lại chuyên môn:** Tranh chấp 40 giờ bị loại hoặc cách chấm báo cáo. Cần người giải quyết theo quy định, phạm vi đánh giá và quyết định giữ nguyên/điều chỉnh.
- **Xin hoàn thành thêm sau hạn:** Xin làm thêm 40 giờ vì biết chưa đạt. Đây là yêu cầu gia hạn hoặc phương án học lại nếu chính sách cho phép, không giả dạng thành sửa dữ liệu.

Trong mọi nhánh, hồ sơ kiến nghị được giữ liên kết với kết quả bị kiến nghị. Khi quyết định thay đổi kết quả, phiên bản mới thay thế phiên bản cũ; không xóa biên bản ban đầu để tạo cảm giác sinh viên đã luôn đạt.

### 9.2. Công nhận tín chỉ theo yêu cầu chương trình

Một giấy xác nhận đã làm việc tại doanh nghiệp không đủ để tự cộng 4 tín chỉ. Hồ sơ công nhận cần xác định nội dung, khối lượng, chuẩn đầu ra, loại minh chứng, thẩm quyền và chính sách công nhận áp dụng cho khóa của sinh viên.

Nếu được phê duyệt, phải biết quyết định đáp ứng yêu cầu `TTDN` nào trong chương trình. Khi sinh viên đồng thời giữ chỗ học lại, cần xử lý lần đăng ký mới, học phí và chỉ tiêu theo quy trình đã được cho phép. Không tự hủy lớp hoặc thu hồi suất mà không có căn cứ.

Trường hợp chỉ công nhận một phần không được tự suy ra toàn bộ học phần đã đạt. Phải theo đúng cách chương trình và quyết định biểu diễn phần đã đáp ứng cùng phần còn thiếu.

## 10. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng chính dữ kiện và chính sách giả lập của bài.

| Ca kiểm tra | Đầu vào / sự kiện | Kết quả mong đợi |
|---|---|---|
| Điểm cao nhưng thiếu giờ | 280 giờ hợp lệ, báo cáo đúng hạn, điểm 6,8 | Đề xuất không đạt do thiếu 40 giờ; chỉ công bố sau duyệt; không cộng 4 tín chỉ |
| Hồ sơ chưa xác minh xong | Có thêm tài liệu cho 40 giờ nhưng chưa được chấp nhận | Chờ xác minh, không tự chuyển đạt và không bỏ qua hạn áp dụng |
| Minh chứng hợp lệ trước chốt | Quyết định xem xét lại chấp nhận đủ 320 giờ, các điều kiện khác đạt; đã công bố và vào nguồn xét trước 17:00 ngày 18/01 | Tạo phiên bản đạt, tái xét đợt hiện tại từ nguồn mới; giữ lịch sử không đạt |
| Kiến nghị chưa giải quyết | Đơn nhận ngày 14/01, còn xử lý lúc chốt | Không coi đơn là kết quả đạt; hồ sơ chưa đủ điều kiện ở mốc chốt |
| Điều chỉnh sau chốt | Quyết định điều chỉnh có hiệu lực ngày 19/01, không có quyết định mở lại đợt | Cập nhật học tập, chuyển rà soát sang đợt phù hợp kế tiếp, không âm thầm sửa danh sách đã chốt |
| Lưu từ màn hình cũ | Bản đang sửa dùng phiên bản 2, dữ liệu hiện tại là phiên bản 3 | Chặn ghi đè và yêu cầu đối chiếu bản mới |
| Tranh suất học lại cuối | Hai yêu cầu đồng thời cho một suất trống | Chỉ một yêu cầu được xác nhận; yêu cầu còn lại xử lý theo danh sách chờ/quy tắc của cơ sở |
| Trùng lịch buổi nghiệm thu | Lớp học lại có buổi bắt buộc trùng lớp đã đăng ký | Phát hiện xung đột trước xác nhận hoặc chuyển hồ sơ xử lý ngoại lệ đúng thẩm quyền |
| Hai nguồn đáp ứng cùng yêu cầu | Học lại đạt và quyết định công nhận cùng nhắm vào TTDN | Không cộng 8 tín chỉ cho yêu cầu 4 tín chỉ; giữ cả nguồn và cách chọn nguồn hợp lệ |
| Đồng bộ chậm | Kết quả mới đã công bố nhưng nguồn xét còn dùng phiên bản cũ | Ghi nhận chưa đồng bộ; không thông báo đã đủ điều kiện trước đối soát |

Ngoài trường hợp thuận lợi, cần kiểm tra sát ranh giới thời gian: trước mốc một giây, đúng mốc và sau mốc một giây. Chính sách phải nói rõ mốc bao gồm hay loại trừ đúng thời điểm hết hạn. Với ví dụ này, “đến 17:00” bao gồm thời điểm 17:00:00; thời điểm sau đó là muộn.

## Sản phẩm mẫu: hồ sơ xử lý đầu-cuối

### Bối cảnh và đầu vào

Dùng đúng cơ sở `MH`, sinh viên `SV22015`, chương trình `CT-CNTT-K2022/1.3`, hai chính sách và các hạn ở mục 3. Lần đăng ký `DK-TT-22015-01` thuộc lớp `TTDN-2026T1-03`, kỳ `2026-T1`; không có lần thi riêng. Trước thực tập sinh viên có 116 tín chỉ, báo cáo đúng hạn, điểm 6,8, số giờ đang được xác minh là 280. Trong nhánh mẫu này, kết quả không đạt đã được phê duyệt và công bố ngày 11/01/2027.

Ngày 14/01, sinh viên nộp đề nghị xem xét lại do 40 giờ đã thực hiện hợp lệ trước hạn bị nhập thiếu. Minh chứng lưu từ trước được xác minh đủ 320 giờ; người có thẩm quyền duyệt điều chỉnh và công bố ngày 16/01. Nguồn xét xác nhận tiếp nhận phiên bản mới cùng ngày. Đây là sửa sai trong cùng lần đăng ký, không phải cho phép làm thêm sau hạn.

### Bộ quy tắc và hồ sơ đầu ra đã điền

| Mã / bước | Căn cứ và hành động | Đầu ra hoàn chỉnh của nhánh mẫu |
|---|---|---|
| Q1. Định danh | Đối chiếu cơ sở, khóa, chương trình, lần đăng ký và chính sách | Gắn `MH-HV-TT/2026.2` với lần 01; `MH-XTN/2026.1` với `TN-2027-01`; không đổi sang chương trình khóa mới |
| Q2. Nghiệm thu ban đầu | 280 < 320 giờ, dù điểm 6,8 ≥ 5,0 và báo cáo đúng hạn | Kết quả `KQ-TT-22015-01/v1`: không đạt, lý do `INSUFFICIENT_VERIFIED_HOURS`, thiếu 40 giờ; công bố 11/01; TTDN tính 0 tín chỉ |
| Q3. Thụ lý | Đề nghị nhận 14/01, trong hạn 15/01; tranh chấp dữ liệu đã có | Hồ sơ `XN-TT-22015-01` liên kết v1 và các minh chứng gốc; chưa tự đổi kết quả khi vừa nhận đơn |
| Q4. Điều chỉnh | Chấp nhận đủ 320 giờ; các điều kiện báo cáo và điểm đều đạt; có quyết định 16/01 | Kết quả `KQ-TT-22015-01/v2`: đạt, thay thế v1 trong cùng lần 01; lưu quyết định, người duyệt, thời điểm hiệu lực/công bố và lý do sửa |
| Q5. Đối soát nguồn xét | Nguồn xét xác nhận đã nhận v2 ngày 16/01, trước mốc chốt 18/01 | Yêu cầu TTDN được đáp ứng 4 tín chỉ; tổng hợp lệ 116 + 4 = 120, không cộng thêm lần nữa từ v1 |
| Q6. Tái xét và kết thúc | Rà lại toàn bộ yêu cầu chương trình, với giả định các điều kiện khác vẫn đạt | Lưu lần tái xét dùng v2: đủ điều kiện trình duyệt đợt `TN-2027-01`; bảo toàn kết quả rà soát trước và v1; chưa ghi “đã tốt nghiệp” khi chưa có quyết định tốt nghiệp |

**Tiêu chí chấp nhận cho sản phẩm mẫu:**

1. **Cho trước** lần 01 đã công bố không đạt và đơn nhận 14/01, **khi** tiếp nhận đơn, **thì** chỉ tạo hồ sơ xem xét lại; tín chỉ vẫn là 116 vì chưa có quyết định điều chỉnh.
2. **Cho trước** đủ minh chứng 320 giờ và quyết định hợp lệ ngày 16/01, **khi** công bố v2, **thì** lưu v2 thay v1, giữ nguyên lần đăng ký và lịch sử; không tạo lần học lại hoặc lần thi giả.
3. **Cho trước** nguồn xét xác nhận v2 đúng hạn, **khi** tái xét, **thì** chỉ tính TTDN một lần 4 tín chỉ, lưu nguồn/phiên bản và kết luận đủ điều kiện trình duyệt theo giả định trên.
4. **Cho trước** v2 đã công bố nhưng nguồn xét vẫn giữ v1 lúc chốt, **khi** cán bộ hỏi kết quả, **thì** ghi nhận chênh lệch cần đối soát, không thông báo đã đủ điều kiện của đợt; xử lý sau chốt cần đúng thẩm quyền chứ không lùi ngày tiếp nhận.

### Vì sao thiết kế như vậy và cách xử lý ngoại lệ

- **Tách kết quả khỏi đơn:** Đơn tạo quyền được xem xét chứ không chứng minh đã đạt. Nhờ vậy sinh viên không được cộng tín chỉ chỉ bằng thao tác nộp đơn.
- **Giữ một lần đăng ký, nhiều phiên bản kết quả:** Sai sót dữ liệu được sửa ở v2, còn v1 giải thích quyết định đã thông báo trước đó. Học lại, nếu phát sinh, mới tạo lần đăng ký khác.
- **Tách thời điểm công bố khỏi xác nhận nguồn xét:** Bộ phận xét tốt nghiệp chỉ khẳng định điều kiện trên phiên bản thực sự đã nhận; thông báo công bố điểm không chứng minh đồng bộ đã xong.
- **Chốt theo yêu cầu chương trình:** Đạt 120 tín chỉ chưa tự tạo quyết định tốt nghiệp; phải kiểm tra đủ các yêu cầu và qua bước trình duyệt của đợt.

**Ngoại lệ độc lập:** Nếu 40 giờ chỉ dự định thực hiện từ 15/01 và không có gia hạn hợp lệ, không áp dụng Q4. Giữ v1 không đạt, tổng 116, ghi chưa đủ điều kiện của đợt và lập phương án học lại theo mục 8. Nếu quyết định điều chỉnh chỉ có hiệu lực sau 17:00 ngày 18/01, cập nhật học tập nhưng không tự mở lại đợt đã chốt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cho đạt vì điểm 6,8 hoặc doanh nghiệp nhận xét tốt | Chỉ kiểm tra điểm, bỏ điều kiện giờ; sinh viên được công nhận 4 tín chỉ dù chưa đủ yêu cầu | Sai: `điểm ≥ 5 → đạt`. Đúng: kiểm tra đồng thời giờ hợp lệ ≥ 320, báo cáo đúng hạn/gia hạn và điểm ≥ 5 theo `MH-HV-TT/2026.2` |
| Đổi “chờ xác minh” thành không đạt ngay | Gộp thiếu bằng chứng với thiếu khối lượng; có thể công bố kết luận chưa đủ căn cứ | Giữ trạng thái chờ, chỉ rõ minh chứng cần xác minh và hạn xử lý; chỉ trình không đạt khi đủ căn cứ hoặc xử lý đúng quy định hết hạn |
| Cộng tín chỉ ngay khi nhận đơn xem xét lại | Đồng nhất hồ sơ kiến nghị với quyết định; nguồn xét báo đủ điều kiện sai | Liên kết đơn với v1, giữ v1 có hiệu lực cho đến khi có quyết định và kết quả thay thế được công bố hợp lệ |
| Ghi đè điểm hoặc đổi kỳ của lần 01 thành kỳ học lại | Chỉ lưu một dòng kết quả cho cả quá trình; mất căn cứ xét và lịch sử học phí | Sửa sai tạo v2 có quyết định trong lần 01; học lại tạo lần 02, lớp/kỳ riêng và liên kết lần trước |
| Đã công bố đạt là báo ngay “đã tốt nghiệp” | Bỏ qua đồng bộ, mốc chốt và bước công nhận tốt nghiệp; thông báo vượt thẩm quyền | Đối soát phiên bản nguồn xét, tái xét toàn bộ điều kiện, thông báo “đủ điều kiện trình duyệt” nếu đúng; chỉ công nhận tốt nghiệp sau quyết định |
| Dùng phúc khảo để hợp thức hóa 40 giờ làm sau hạn | Nhầm sửa sai với gia hạn; làm thay đổi điều kiện áp dụng cho sinh viên sát tốt nghiệp | Phân loại yêu cầu: minh chứng cho hoạt động trước hạn, gia hạn hợp lệ hoặc học lại. Không lùi ngày hoạt động/nộp hồ sơ |
| Xác nhận hai người cùng suất cuối hoặc tính 8 tín chỉ từ hai nguồn | Kiểm tra chỉ tiêu rời rạc và không ánh xạ nguồn vào yêu cầu chương trình; quá sĩ số hoặc tốt nghiệp sai | Xác nhận suất bằng một quyết định phân bổ nhất quán, đưa người còn lại vào chờ; ánh xạ học lại/công nhận cùng yêu cầu TTDN và giới hạn đóng góp 4 tín chỉ |

## Bài thực hành

### Đề bài

Dùng dữ kiện ở mục 3. Xét ba biến thể **độc lập**, không cộng dồn dữ kiện của biến thể này sang biến thể khác:

**Bài 1. Giữ nguyên kết luận (cơ bản):** Đến thời điểm chốt 18/01, sinh viên vẫn chỉ có 280 giờ hợp lệ, không có quyết định điều chỉnh hoặc công nhận tín chỉ.

**Bài 2. Sai sót khi nhập (điều chỉnh đúng hạn):** Ngày 14/01 sinh viên gửi đề nghị; hồ sơ lưu từ trước chứng minh 320 giờ hợp lệ. Ngày 16/01 người có thẩm quyền phê duyệt điều chỉnh, công bố và đưa kết quả đạt vào nguồn xét. Các điều kiện khác đều đáp ứng như tình huống gốc.

**Bài 3. Cần làm thêm (ngoại lệ thời hạn):** Ngày 14/01 sinh viên đề nghị thực hiện thêm 40 giờ từ 15/01. Không có quyết định gia hạn hợp lệ; trong giả định này cơ sở không mở ngoại lệ gia hạn muộn. Sinh viên đang có tên chờ lớp học lại, chưa được xác nhận suất.

Với mỗi bài 1–3, lập một phiếu xử lý trả lời đủ năm ý sau. Các mốc tháng 01 đều thuộc năm 2027; ở các bài này kết quả không đạt ban đầu đã được phê duyệt và công bố:

1. Kết quả học phần có hiệu lực là gì, thuộc lần đăng ký nào?
2. Tín chỉ được công nhận cho TTDN là bao nhiêu, tổng hợp lệ là bao nhiêu?
3. Trạng thái xét đợt TN-2027-01 cần ghi như thế nào?
4. Cần tạo hoặc cập nhật những hồ sơ nào mà không làm mất kết quả ban đầu?
5. Điều gì có thể thông báo chắc chắn cho sinh viên, điều gì vẫn chỉ là dự kiến?

**Bài 4. Phân bổ học lại và chống tính trùng (tổng hợp):** Đây là nhánh độc lập, vẫn dùng sinh viên và chương trình ở mục 3. Sau đợt `TN-2027-01`, lần 01 vẫn không đạt. Một lớp TTDN trong kỳ `2026-T2` còn đúng một suất; hai sinh viên đều đủ tiên quyết theo chương trình áp dụng, không trùng lịch. Quy tắc phân bổ giả lập `MH-DKTT/2026.3` của cơ sở `MH`, áp dụng cho chương trình `CT-CNTT-K2022/1.3` trong kỳ này, xác nhận yêu cầu hợp lệ nhận trước; `SV22015` đến trước, sinh viên còn lại vào danh sách chờ có thứ tự. Hệ thống phải xử lý như hai yêu cầu đồng thời, không thể chỉ dựa vào việc cả hai cùng thấy một suất trống trên màn hình.

Sau khi được xác nhận, `SV22015` học lại đạt ở lần `DK-TT-22015-02`. Độc lập với kết quả này, một quyết định công nhận tương đương hợp lệ cũng đáp ứng toàn bộ yêu cầu TTDN 4 tín chỉ của `CT-CNTT-K2022/1.3`. Chính sách công nhận giả lập `MH-CNTC/2026.1` của cơ sở `MH`, áp dụng cho chương trình này, chọn kết quả học lại đạt làm nguồn tính chính khi cả hai nguồn cùng hợp lệ, lưu quyết định công nhận để truy vết nhưng không cộng thêm; các yêu cầu khác vẫn được đáp ứng, 116 tín chỉ ngoài TTDN không đổi.

**Đầu ra:** Lập bảng gồm (a) kết quả phân bổ hai yêu cầu và cách xử lý khi gửi lại yêu cầu cũ; (b) lịch sử lần 01/lần 02; (c) nguồn đóng góp tín chỉ, tổng tín chỉ và điều chưa thể kết luận về đợt tốt nghiệp kế tiếp nếu chưa biết mốc chốt. Nêu một phép kiểm tra để chứng minh không vượt chỉ tiêu và một phép kiểm tra để chứng minh không cộng trùng tín chỉ.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1:** Sau phê duyệt/công bố, lần `DK-TT-22015-01` vẫn không đạt. TTDN đóng góp 0 tín chỉ, tổng hợp lệ 116. Sinh viên chưa đủ yêu cầu của đợt hiện tại. Cần giữ lý do thiếu giờ, kết quả rà soát của đợt và phương án học lại; chưa được hứa có lớp hoặc ngày tốt nghiệp, vì chưa có nguồn hợp lệ đáp ứng yêu cầu thực tập.

**Bài 2:** Phiên bản đạt thay thế kết quả không đạt trong cùng lần đăng ký 01, có quyết định và lịch sử điều chỉnh. TTDN được tính 4 tín chỉ, tổng hợp lệ 120. Vì nguồn đã cập nhật trước chốt, hệ thống tái xét toàn bộ điều kiện. Với giả định các điều kiện khác đều đạt, hồ sơ đủ điều kiện trình duyệt trong đợt hiện tại. Chưa gọi là đã tốt nghiệp khi chưa có quyết định tốt nghiệp; giữ cả đơn, minh chứng, quyết định, v1/v2 và lần tái xét để giải thích thay đổi.

**Bài 3:** Không thể lấy giờ dự định thực hiện sau hạn để sửa kết luận cũ. Lần 01 không đạt, TTDN được 0 tín chỉ, tổng hợp lệ 116; chưa đủ điều kiện trong đợt này. Danh sách chờ không tạo lần đăng ký đã xác nhận. Cần lưu đề nghị và lý do không đủ căn cứ điều chỉnh, lập phương án học lại thực tế, kiểm tra chương trình khóa, điều kiện tiên quyết, lịch, chỉ tiêu và thời điểm có kết quả cho đợt sau. Chỉ thông báo chắc chắn kết quả hiện hành và trạng thái chờ; lớp học lại và ngày tốt nghiệp vẫn chưa được xác nhận.

**Bài 4:**

| Nội dung | Kết quả và lý do |
|---|---|
| Phân bổ | Xác nhận `SV22015` theo quy tắc nhận trước đã cho; sinh viên còn lại vào chờ, không đồng thời cấp hai suất. Cấp suất phải kiểm tra và ghi nhận nhất quán, không xác nhận dựa trên số trống đã đọc trước đó |
| Gửi lại yêu cầu | Nhận diện cùng yêu cầu/lần đăng ký để trả kết quả cũ; không giảm thêm một suất hoặc tạo thêm vị trí chờ |
| Lịch sử | Lần 01 giữ không đạt; lần 02 ở lớp/kỳ mới giữ đạt. Không đổi kết quả lần 01 thành đạt vì đây là học lại, không phải điều chỉnh |
| Tính tín chỉ | Nguồn chính là kết quả đạt lần 02 theo giả định; quyết định công nhận cùng yêu cầu được lưu nhưng đóng góp thêm 0. TTDN = 4, tổng = 116 + 4 = 120, không phải 124 |
| Xét tốt nghiệp | Chưa hứa đợt kế tiếp hoặc ngày tốt nghiệp: phải đối soát nguồn, mốc chốt, kiểm tra toàn bộ điều kiện và quyết định của đợt đó |
| Kiểm chứng | Gửi đồng thời hai yêu cầu rồi gửi lặp: đúng một suất được cấp, một vị trí chờ không trùng. Tổng hợp cả hai nguồn đáp ứng TTDN: yêu cầu chỉ nhận 4 tín chỉ, mọi lần chạy lại vẫn cho cùng tổng 120 |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thực tập có lần đánh giá nghiệm thu nhưng có thể không có lần thi?
2. Một sinh viên chuyển chương trình có được tự động áp dụng chính sách mới nhất không? Căn cứ nào phải tra trước?
3. Vì sao “đã công bố đạt”, “nguồn xét đã nhận đạt” và “đã có quyết định tốt nghiệp” là ba kết quả khác nhau?
4. Điều gì xảy ra nếu một cán bộ lưu v1 sau khi cán bộ khác đã công bố v2?
5. Vì sao giấy xác nhận làm việc tại doanh nghiệp không tự thay thế yêu cầu thực tập hoặc khóa luận?
6. Trong bộ quy tắc giả lập, đúng 17:00:00 ngày 18/01 và sau đó một giây khác nhau thế nào khi tiếp nhận kết quả xem xét lại đã được duyệt?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. **Lần đánh giá không mặc nhiên là lần thi.** Nghiệm thu có thể dựa trên giờ và hồ sơ, không tổ chức thi; chỉ liên kết lần thi nếu quy chế của cơ sở quy định hoạt động đó, tránh tạo quyền “thi lại” không tồn tại.
2. **Không tự chọn bản mới nhất.** Phải tra quyết định chuyển, chương trình áp dụng cho sinh viên, bảng đối chiếu yêu cầu và điều khoản chuyển tiếp của chính sách; thời điểm nhập văn bản không chứng minh phạm vi áp dụng.
3. **Mỗi kết quả thuộc một bước có thẩm quyền và nguồn dữ liệu riêng.** Công bố xác định kết quả học phần; nguồn xét phải tiếp nhận đúng phiên bản; quyết định tốt nghiệp còn cần đủ điều kiện và phê duyệt nên không thể suy diễn từ một thông báo điểm.
4. **Phải chặn bản lưu cũ và yêu cầu đọc lại.** Nếu cho v1 ghi đè v2, kết quả có hiệu lực và tín chỉ sẽ bị lùi sai; mọi điều chỉnh tiếp theo cần đối chiếu phiên bản hiện hành và có căn cứ.
5. **Giấy xác nhận chỉ là minh chứng đầu vào.** Công nhận cần đánh giá tương đương về nội dung, khối lượng, chuẩn đầu ra và quyết định đúng thẩm quyền; thực tập và khóa luận còn là hai yêu cầu khác nhau nếu chương trình quy định riêng.
6. **Mốc chốt của ví dụ có tính cả 17:00:00, không tính 17:00:01.** Tại mốc vẫn phải đủ điều kiện về hiệu lực, công bố và tiếp nhận nguồn; sau mốc không tự tái xét đợt cũ nếu thiếu quyết định mở lại. Không áp dụng quy tắc bao gồm mốc này cho cơ sở khác khi chưa kiểm tra chính sách.

</details>

## Những câu hỏi cần chốt với cơ sở đào tạo

Trước khi biến bài toán thành chức năng, cần có câu trả lời được phê duyệt cho các điểm sau:

- Ai có quyền xác nhận giờ, kết luận nghiệm thu, công bố kết quả và điều chỉnh sau công bố?
- Chính sách nào áp dụng cho từng khóa, kỳ đăng ký, trường hợp chuyển chương trình và học lại?
- “Không hoàn thành” là thiếu hồ sơ, không đủ giờ, điểm không đạt hay một mã kết quả chính thức? Có bắt buộc phân biệt từng lý do không?
- Hoạt động nào được gọi là phúc khảo, hoạt động nào là xác minh minh chứng; các hạn có khác nhau không?
- Nộp đơn đúng hạn nhưng giải quyết sau chốt có được giữ quyền xét đợt cũ không? Nếu có, điều kiện và người quyết định là ai?
- Điều kiện công nhận tín chỉ, giới hạn sử dụng một minh chứng và cách chống tính trùng là gì?
- Khi không còn suất học lại, cơ chế ưu tiên, chờ và mở lớp bổ sung được phê duyệt ra sao?
- Có được mở lại đợt đã chốt không, và cách lưu phiên bản danh sách, thông báo thay đổi cùng quyết định mới như thế nào?

Kết quả phân tích tốt phải chỉ ra sinh viên đang thiếu yêu cầu nào, quyết định nào đang có hiệu lực, ai được giải quyết và còn cơ hội hợp lệ nào trước từng mốc. Không dùng áp lực tốt nghiệp để thay thế bằng chứng hoàn thành thực tập.

## Checklist nghiệm thu / rà soát

- [ ] Đối chiếu đúng cơ sở, chương trình của khóa, phiên bản chính sách thực tập và chính sách xét tốt nghiệp, có căn cứ chuyển tiếp nếu sinh viên chuyển chương trình.
- [ ] Từ một kết quả truy ngược được học phần, lớp học phần, kỳ học, lần đăng ký và lần đánh giá; không tự sinh lần thi cho quy trình chỉ nghiệm thu hồ sơ.
- [ ] Kiểm tra riêng số giờ hợp lệ, báo cáo đúng hạn/gia hạn và điểm; ca 280 giờ, điểm 6,8 không được công nhận 4 tín chỉ.
- [ ] Ca thiếu căn cứ xác minh vẫn giữ được trạng thái chờ, người xử lý và hạn áp dụng, không bị đồng nhất với kết luận không đạt.
- [ ] Mỗi kết quả công bố có người phê duyệt, lý do, minh chứng và phiên bản; điều chỉnh giữ được giá trị trước/sau, bản lưu cũ không ghi đè bản mới.
- [ ] Tách thụ lý xem xét lại, sửa sai, gia hạn và học lại; yêu cầu làm thêm giờ sau hạn không đi qua đường sửa sai dữ liệu.
- [ ] Thử trước/đúng/sau từng mốc chốt với múi giờ cơ sở; lưu được thời điểm hiệu lực, công bố và tiếp nhận nguồn xét, không sửa lùi ngày.
- [ ] Tái xét chỉ dùng phiên bản nguồn đã đối soát; ca chậm đồng bộ được báo chênh lệch và thử lại không tạo kết quả trùng.
- [ ] Phương án học lại kiểm tra tiên quyết, xung đột buổi bắt buộc, suất cuối và danh sách chờ; hai yêu cầu đồng thời không làm vượt chỉ tiêu.
- [ ] Học lại và công nhận tương đương cùng đáp ứng TTDN chỉ đóng góp 4 tín chỉ; giữ được cả hai nguồn cùng quyết định chọn nguồn áp dụng.
- [ ] Thông báo phân biệt chưa đủ điều kiện của một đợt, đủ điều kiện trình duyệt và đã có quyết định tốt nghiệp; không hứa ngày khi chưa có căn cứ.
- [ ] Doanh nghiệp chỉ xem/xác nhận phần hồ sơ thuộc trách nhiệm; lịch sử điểm, học phí và hồ sơ tốt nghiệp không bị chia sẻ mặc định.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu khung đào tạo và cách xác định yêu cầu, không biến bộ quy tắc giả lập `MH` thành quy định áp dụng chung. Khi triển khai phải tra văn bản và các sửa đổi còn áp dụng cho đúng cơ sở, khóa và thời điểm, kèm quy chế thực tập/xét tốt nghiệp đã được cơ sở phê duyệt.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học**. Tra phần đánh giá kết quả học tập, công nhận kết quả/chuyển đổi tín chỉ và xét công nhận tốt nghiệp để xác định những căn cứ cơ sở cần cụ thể hóa cho thực tập chưa hoàn thành. Cổng chính thức: [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học**. Tra chuẩn đầu ra, cấu trúc/nội dung chương trình và đánh giá để đối chiếu yêu cầu thực tập của từng chương trình, tránh lấy riêng tổng tín chỉ thay cho yêu cầu bắt buộc. Tra cứu theo số văn bản tại [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **European Commission, ECTS Users’ Guide (2015)**. Tra các phần về thực tập, đánh giá/cấp tín chỉ và công nhận kết quả học tập để tham khảo cách liên kết minh chứng với chuẩn đầu ra; không dùng hướng dẫn ECTS thay cho chính sách của cơ sở Việt Nam. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).

