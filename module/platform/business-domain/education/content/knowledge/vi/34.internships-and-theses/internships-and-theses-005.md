# Thỏa thuận thực tập và lịch làm việc ngoài trường

> **Trọng tâm bài học:** thiết kế thỏa thuận và lịch thực tập gắn với đúng lần đăng ký, chương trình của khóa và phiên bản chính sách tại cơ sở đào tạo. **Nguyên tắc cốt lõi:** xác nhận phải gắn với phiên bản nội dung; lịch đã duyệt, giờ được xác nhận và kết quả học phần là ba lớp bằng chứng riêng, không được tự suy diễn từ lớp này sang lớp khác.

## Mục tiêu học tập

1. Phân biệt hồ sơ tiếp nhận, thỏa thuận, phương án thực tập, lịch làm việc và giờ thực hiện được xác nhận.
2. Xác định đúng phiên bản chương trình và chính sách để kiểm tra điều kiện thực tập.
3. Mô hình hóa vòng đời thỏa thuận và việc sửa đổi lịch ngoài trường.
4. Phát hiện xung đột lịch, tranh suất tiếp nhận, ghi trùng giờ và công nhận trùng kết quả.
5. Đặc tả quy tắc đủ rõ để các bên không phải giải quyết bằng những ghi chú tự do khó kiểm chứng.

## 1. Thỏa thuận thực tập giải quyết bài toán nào?

Một sinh viên được doanh nghiệp đồng ý tiếp nhận chưa có nghĩa là sinh viên đã đủ điều kiện thực tập theo chương trình đào tạo. Một lịch làm việc đã được doanh nghiệp xác nhận cũng chưa có nghĩa là lịch đó tương thích với lịch học, lịch thi và các hoạt động bắt buộc tại trường.

Trong quản lý đào tạo, thỏa thuận thực tập là điểm nối giữa ba nhóm cam kết:

- **Cam kết học thuật:** thực tập thuộc học phần nào, đáp ứng yêu cầu nào của chương trình áp dụng cho khóa, ai hướng dẫn và căn cứ nào để đánh giá.
- **Cam kết tiếp nhận:** đơn vị nào tiếp nhận, tại địa điểm nào, trong khoảng thời gian nào, ai hỗ trợ và xác nhận công việc.
- **Cam kết tổ chức:** sinh viên làm việc theo lịch nào, xử lý nghỉ hoặc đổi lịch ra sao, ai được phê duyệt và bằng chứng nào được lưu.

Bài học này tập trung vào việc phân tích các cam kết và sự nhất quán giữa chúng. Không xem thỏa thuận như một tệp PDF đơn lẻ, không xem lịch làm việc như bản sao của thời khóa biểu, và không tự suy ra hiệu lực pháp lý của một mẫu văn bản.

## 2. Phân biệt những đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa trong nghiệp vụ | Không được suy ra |
|---|---|---|
| Học phần thực tập | Đơn vị học thuật có mã học phần, tín chỉ, chuẩn đầu ra và yêu cầu hoàn thành | Một nơi tiếp nhận riêng cho từng học phần |
| Lớp học phần thực tập | Lần tổ chức học phần trong một kỳ, có người phụ trách và danh sách người học | Tất cả sinh viên cùng địa điểm và cùng giờ làm |
| Kỳ học | Khung tổ chức đào tạo để mở lớp, đăng ký, đánh giá và ghi nhận kết quả | Thời gian thực tập luôn trùng hoàn toàn ngày bắt đầu, kết thúc kỳ |
| Lần đăng ký | Một lần sinh viên đăng ký học phần/lớp học phần, có trạng thái và lịch sử riêng | Học lại là sửa đè lần đăng ký trước |
| Lần thi hoặc lần đánh giá | Một lần tổ chức đánh giá theo quy định của học phần | Ký thỏa thuận hoặc nộp nhật ký đã tạo ra điểm đạt |
| Hồ sơ tiếp nhận | Thông tin đơn vị tiếp nhận đồng ý xem xét hoặc nhận sinh viên | Đã có thỏa thuận đầy đủ và đủ điều kiện bắt đầu |
| Thỏa thuận thực tập | Các điều khoản và cam kết giữa các bên theo mẫu, thẩm quyền, phiên bản quy định của trường | Mặc nhiên là hợp đồng lao động hoặc bảo đảm được công nhận tín chỉ |
| Phương án thực tập cá nhân | Nơi thực tập, người hướng dẫn, thời gian, nhiệm vụ và liên kết với lần đăng ký | Chỉ cần thỏa thuận chung của trường với doanh nghiệp là đủ |
| Lịch làm việc | Các khoảng thời gian dự kiến thực hiện công việc, kèm địa điểm và hình thức | Số giờ thực tế hoặc số giờ được tính để hoàn thành |
| Nhật ký và xác nhận giờ | Bằng chứng về công việc, thời gian thực hiện và kết quả kiểm tra | Toàn bộ thời gian có mặt đều được tính là giờ hợp lệ |

Một trường có thể dùng thỏa thuận chung với doanh nghiệp và phụ lục riêng cho từng sinh viên. Trường khác có thể yêu cầu thỏa thuận riêng cho mỗi đợt. Mô hình dữ liệu phải thể hiện cấu trúc thực tế của cơ sở đào tạo, không ép mọi trường vào một mẫu.

Nếu một lần đăng ký có nhiều nơi thực tập nối tiếp nhau, cần quy định rõ cách gắn nhiều phương án vào lần đăng ký đó. Không tự tạo thêm lần đăng ký chỉ vì sinh viên đổi doanh nghiệp; cũng không mặc nhiên cho phép nhiều nơi thực tập đồng thời.

### Ranh giới với khóa luận

Sinh viên làm thực tập và khóa luận tại cùng doanh nghiệp vẫn có thể phải đáp ứng hai tập yêu cầu khác nhau. Không dùng cùng một báo cáo hoặc cùng một khoảng giờ để tính hai lần nếu chính sách không cho phép. Việc doanh nghiệp giữ bí mật dữ liệu cũng không tự động miễn báo cáo hoặc bảo vệ; phải có cơ chế học thuật được trường chấp thuận, chẳng hạn báo cáo đã ẩn thông tin hoặc phiên đánh giá giới hạn người tham dự.

## 3. Bộ dữ kiện minh họa và nguồn quy tắc

Các dữ kiện dưới đây **hoàn toàn giả định để học phân tích**, không phải quy chế hiện hành của một trường cụ thể.

| Thành phần | Giá trị minh họa |
|---|---|
| Cơ sở đào tạo | Cơ sở GD-01 |
| Khóa và chương trình | Khóa K2025, chương trình CT-CNTT-K2025, phiên bản 2 |
| Chính sách thực tập | TT-GD01-2027.1, áp dụng cho đợt đang xét |
| Kỳ học | HK1-2027-2028 |
| Học phần, lớp học phần | TT401, 4 tín chỉ; lớp TT401-01 |
| Lần đăng ký của sinh viên SV01 | DK-SV01-TT401-01 |
| Cửa sổ thực tập | Từ 06/09/2027 đến hết 28/11/2027, 12 tuần |
| Yêu cầu trước khi bắt đầu | Lần đăng ký còn hiệu lực; đạt HP301 theo chương trình phiên bản 2; phương án và thỏa thuận đã được duyệt đầy đủ |
| Yêu cầu về thời gian | Ít nhất 240 giờ được xác nhận hợp lệ; tối đa 8 giờ/ngày và 24 giờ/tuần trong phương án minh họa |
| Lịch cơ sở | Thứ Ba, thứ Năm, thứ Sáu; 08:00–12:00 và 13:00–17:00 |
| Múi giờ | Asia/Ho_Chi_Minh |
| Hoạt động bắt buộc tại trường | Thứ Tư hằng tuần, 09:00–11:00; ngoài ra có sự kiện được công bố riêng |
| Di chuyển trường ↔ nơi thực tập | Tối thiểu 60 phút cho mỗi lần chuyển địa điểm; không tính vào giờ thực tập |
| Thay đổi lịch | Phải được người có thẩm quyền của trường và đầu mối đơn vị tiếp nhận chấp thuận trước khi áp dụng |
| Bắt đầu thực tập | Không sớm hơn thời điểm hiệu lực đã xác định của bộ hồ sơ được duyệt |

Trong 12 tuần, lịch cơ sở có:

- 3 ngày/tuần × 8 giờ/ngày = **24 giờ/tuần**.
- 12 tuần × 24 giờ/tuần = **288 giờ dự kiến trước ngoại lệ**.
- So với ngưỡng 240 giờ, kế hoạch ban đầu có **48 giờ dự phòng**, nhưng chưa phải 48 giờ đã được công nhận.

Những giới hạn giờ ở ví dụ chỉ là quy tắc của phương án học tập giả định. Khi triển khai thực tế, phải xác minh quy chế của cơ sở đào tạo, điều kiện của đơn vị tiếp nhận và các yêu cầu pháp lý liên quan bằng nguồn phù hợp; không lấy số liệu minh họa làm tiêu chuẩn chung.

### Phiên bản nào được dùng để ra quyết định?

Một kết quả kiểm tra cần ghi được ít nhất:

- Sinh viên thuộc khóa nào, áp dụng chương trình nào và phiên bản nào.
- Quyết định chuyển chương trình hoặc công nhận tương đương, nếu có.
- Mã chính sách, phiên bản, phạm vi áp dụng và ngày hiệu lực.
- Phiên bản phương án, thỏa thuận và lịch đã được xét.
- Thời điểm kiểm tra và người hoặc cơ chế ra quyết định.

Ví dụ, HP301 là điều kiện của CT-CNTT-K2025 phiên bản 2. Không được thay bằng điều kiện của khóa K2026 chỉ vì danh mục mới đang hiển thị trên giao diện.

Khi chính sách thay đổi giữa đợt, không mặc nhiên dùng ngày ký để chọn quy định. Cần quy tắc chuyển tiếp cụ thể: áp dụng theo khóa, đợt, ngày bắt đầu hay nhóm hồ sơ nào. Lưu căn cứ đã chọn và chỉ kiểm tra lại các hồ sơ bị ảnh hưởng theo quyết định được ban hành.

## 4. Cấu trúc một bộ thỏa thuận có thể vận hành

Một bộ hồ sơ đủ để quản lý cần trả lời các câu hỏi sau.

### 4.1. Ai cam kết và ai có quyền quyết định?

- Bên tiếp nhận là pháp nhân hoặc đơn vị nào? Địa điểm làm việc có khác địa chỉ hành chính không?
- Ai đại diện trường, ai đại diện bên tiếp nhận, ai là sinh viên tham gia?
- Ai hướng dẫn học thuật, ai hướng dẫn tại nơi thực tập?
- Ai được xác nhận giờ, duyệt nghỉ, duyệt chuyển địa điểm, quyết định dừng thực tập?
- Người ký có được ủy quyền cho loại hồ sơ và khoảng thời gian này không?
- Trường hợp đầu mối nghỉ việc hoặc thay người hướng dẫn được xử lý thế nào?

Người hướng dẫn có thể được xác nhận nhật ký nhưng không có quyền thay đổi điều khoản thỏa thuận. Hệ thống phải tách các quyền này. Không dùng một trường “người phụ trách” để đại diện cho tất cả thẩm quyền.

### 4.2. Sinh viên sẽ làm gì, ở đâu, trong bao lâu?

Cần mô tả:

- Mục tiêu học thuật và nhóm nhiệm vụ phù hợp chuyên môn.
- Ngày bắt đầu, ngày kết thúc, thời gian được phép làm việc.
- Địa điểm cụ thể, làm trực tiếp, từ xa hoặc kết hợp.
- Cơ chế giao việc, hỗ trợ và báo cáo.
- Lịch dự kiến; trường hợp nào cần phụ lục thay vì chỉ thông báo.
- Yêu cầu về báo cáo, minh chứng, đánh giá và thời hạn nộp.

Không cần biến thỏa thuận thành nhật ký mọi đầu việc hằng ngày. Tuy nhiên, mô tả “thực tập theo sắp xếp của doanh nghiệp” là quá rộng nếu trường cần kiểm soát trùng lịch và tính phù hợp của nhiệm vụ.

### 4.3. Điều kiện đặc biệt cần được xác nhận

Tùy cơ sở đào tạo và loại hình thực tập, danh mục xác minh có thể gồm an toàn tại nơi làm việc, bảo hiểm, hỗ trợ chi phí, đi lại, bảo mật, sử dụng dữ liệu, sở hữu sản phẩm và xử lý sự cố. Bài học không xác định thay các bên nội dung pháp lý của các điều khoản này.

Về nghiệp vụ, cần biết:

1. Mục nào bắt buộc theo mẫu và chính sách đang áp dụng.
2. Mục nào cần bộ phận có thẩm quyền xem xét.
3. Bằng chứng xác nhận nằm ở đâu.
4. Mục chưa giải quyết có chặn phê duyệt hoặc bắt đầu thực tập không.

Không suy ra có phụ cấp từ việc có lịch làm việc; không suy ra quyền công bố dữ liệu doanh nghiệp từ việc cần nộp báo cáo.

### 4.4. Hồ sơ chung và hồ sơ cá nhân

Nếu thỏa thuận chung có thời hạn đến 30/11 nhưng phụ lục của sinh viên kết thúc ngày 15/12, hệ thống phải phát hiện phần thời gian chưa được bao phủ. Có thể cần gia hạn thỏa thuận chung hoặc giới hạn lại phụ lục theo quy định, không chỉ sửa một ngày trên màn hình lịch.

Tương tự, việc đơn vị tiếp nhận đồng ý nhận 10 sinh viên không chứng minh lớp học phần còn 10 suất, và lớp còn suất không chứng minh doanh nghiệp còn năng lực tiếp nhận.

## 5. Vòng đời: tách hồ sơ, lịch và kết quả

Một mô hình tham khảo cho **phiên bản thỏa thuận**:

```mermaid
flowchart TD
    N["Nháp"] --> C["Chờ xác nhận"]
    C -->|Đủ xác nhận đúng phiên bản| D["Đủ xác nhận"]
    C -->|Nội dung cần điều chỉnh| S["Yêu cầu sửa"]
    S --> V["Nháp phiên bản mới"]
    V --> C
    D --> K{"Đến ngày hiệu lực và kiểm tra lại đạt?"}
    K -->|Có| H["Có hiệu lực"]
    K -->|Chưa| X["Chờ xử lý điều kiện chặn"]
    X --> K
    H -->|Hết thời gian theo quyết định| E["Kết thúc thỏa thuận"]
    H -->|Có quyết định tạm dừng| T["Tạm dừng"]
    T -->|Được cho tiếp tục| H
    T -->|Có quyết định chấm dứt| M["Chấm dứt"]
    N -->|Hủy trước hiệu lực| U["Hủy trước hiệu lực"]
    C -->|Hủy trước hiệu lực| U
    D -->|Hủy trước hiệu lực| U
```

“Đủ xác nhận” và “có hiệu lực” có thể trùng thời điểm tại một trường nhưng không nên mặc định như vậy. Ví dụ, hồ sơ đủ xác nhận ngày 01/09, nhưng ngày bắt đầu đã duyệt là 06/09 và còn điều kiện học thuật phải kiểm tra trước khi kích hoạt.

Cần định nghĩa ai được thực hiện mỗi chuyển trạng thái, điều kiện chặn và thời điểm ghi nhận. Không dựa riêng vào một ngày trên văn bản để suy ra trạng thái.

### Ba vòng đời không được gộp thành một

| Vòng đời | Ví dụ trạng thái | Câu hỏi nó trả lời |
|---|---|---|
| Thỏa thuận/phương án | Nháp, chờ xác nhận, có hiệu lực, tạm dừng, kết thúc | Sinh viên được phép thực tập theo cam kết nào? |
| Lịch và yêu cầu đổi lịch | Đề xuất, đang duyệt, được duyệt, bị từ chối, bị thay thế | Khoảng làm việc nào đang được chấp thuận? |
| Nhật ký và đánh giá | Chưa nộp, chờ xác nhận, hợp lệ, cần sửa; kết quả chờ duyệt/đã chốt | Đã thực hiện gì và đã đạt yêu cầu hay chưa? |

“Kết thúc thỏa thuận” chỉ nói thời gian hoặc cam kết đã kết thúc. Nó không đồng nghĩa “đạt học phần”. Có đủ giờ cũng chưa chắc đạt chuẩn đầu ra; điểm đạt cũng không cho phép bỏ qua việc xử lý hồ sơ thiếu theo quy định.

### Sửa đổi không phải sửa đè

Một thay đổi về địa điểm, thời gian, nhiệm vụ hoặc bên tham gia phải được phân loại theo chính sách:

- Chỉ cập nhật đầu mối liên hệ?
- Yêu cầu đổi lịch?
- Phụ lục điều chỉnh?
- Thỏa thuận mới?
- Quyết định chuyển nơi thực tập?

Dù dùng hình thức nào, phải giữ được nội dung trước và sau, lý do, người duyệt, ngày ký/xác nhận, ngày có hiệu lực. Chữ ký hoặc xác nhận phải gắn với **đúng phiên bản nội dung**. Một bên đã xác nhận bản 1 không mặc nhiên xác nhận bản 2 có lịch hoặc điều khoản khác.

Nếu ngày thực hiện xảy ra trước ngày phê duyệt, ghi nhận sự việc theo thời gian thực tế và chuyển quy trình ngoại lệ. Không lùi ngày duyệt để hồ sơ trông hợp lệ.

## 6. Mô hình lịch ngoài trường

### 6.1. Lịch phải là tập khoảng thời gian có nguồn gốc

Một dòng “làm thứ Ba, Năm, Sáu” chưa đủ để kiểm tra nghiệp vụ. Mỗi khoảng lịch cần có:

- Ngày, giờ bắt đầu và kết thúc, múi giờ.
- Loại thời gian: làm việc, nghỉ, di chuyển, hoạt động học thuật.
- Địa điểm và hình thức làm việc.
- Nguồn tạo: quy tắc lặp, ngoại lệ ngày cụ thể, yêu cầu đổi lịch.
- Phiên bản lịch, trạng thái phê duyệt, thời gian hiệu lực.
- Liên kết với phương án và lần đăng ký.

Tách 08:00–12:00 và 13:00–17:00 thay vì ghi một khoảng 08:00–17:00 rồi tính đủ 9 giờ. Giờ nghỉ trưa không nằm trong số giờ học tập hợp lệ của ví dụ.

Có thể biểu diễn khoảng thời gian theo quy ước **[bắt đầu, kết thúc)**: gồm thời điểm bắt đầu, không gồm thời điểm kết thúc. Hai hoạt động kết thúc/bắt đầu lúc 12:00 không giao nhau về thời gian, nhưng vẫn có thể không khả thi vì cần di chuyển.

### 6.2. Lịch lặp phải kết hợp với ngoại lệ

Lịch thực tế được suy ra từ:

1. Khung ngày được phê duyệt.
2. Quy tắc lặp trong tuần.
3. Ngày nghỉ của bên tiếp nhận và các ngoại lệ liên quan.
4. Lịch học, thi và hoạt động bắt buộc của chính sinh viên.
5. Các thay đổi lịch đã được duyệt và có hiệu lực.

Phải quy định thứ tự áp dụng. Một cách dùng trong ví dụ là sinh lịch cơ sở, áp dụng ngày hủy hoặc điều chỉnh đã duyệt, rồi thêm các buổi bù đã duyệt. Không cộng cả lịch cũ và lịch thay thế.

Ngày nghỉ của trường không tự động là ngày nghỉ của doanh nghiệp. Ngược lại, doanh nghiệp nghỉ không có nghĩa là học phần không còn yêu cầu giờ. Một lịch làm từ xa vẫn cần được phê duyệt, không mặc nhiên phát sinh chỉ vì ngày đó không đến văn phòng.

### 6.3. Ba loại xung đột

**Xung đột trực tiếp:** hai hoạt động bắt buộc có khoảng thời gian giao nhau. Với hai khoảng [a, b) và [c, d), chúng giao nhau khi a < d và c < b.

**Xung đột di chuyển:** hoạt động trước kết thúc quá muộn để đến hoạt động sau đúng giờ. Kiểm tra theo chiều di chuyển, địa điểm và khoảng đệm đã được quy định.

**Xung đột giới hạn:** lịch không trùng nhưng tổng giờ vượt mức ngày/tuần, nằm ngoài cửa sổ được phép hoặc nằm trong thời gian tạm dừng.

Ví dụ, làm tại doanh nghiệp đến 12:30 rồi có buổi học tại trường lúc 13:00 không giao nhau trực tiếp. Với yêu cầu di chuyển tối thiểu 60 phút, lịch vẫn không khả thi.

Quy tắc di chuyển cần một nguồn đã được chấp thuận cho bài toán, chẳng hạn bảng thời gian theo cặp địa điểm. Không coi một ước lượng bản đồ biến động là quyết định học vụ tự động.

### 6.4. Kiểm tra lịch nào của sinh viên?

- Lịch các lớp học phần gắn với những lần đăng ký đang có hiệu lực.
- Các buổi học bắt buộc ngoài lịch tuần, nếu có.
- Lịch thi, bảo vệ hoặc đánh giá gắn với đúng sinh viên và lần thi/lần đánh giá.
- Các khoảng không được thực tập theo quyết định tạm dừng hay điều kiện riêng.

Không kiểm tra toàn bộ lịch thi của trường; cũng không bỏ qua lịch thi lại chỉ vì nó không nằm trong thời khóa biểu lớp. Khi học phần thực tập không có “lần thi” theo mô hình của trường, dùng lần đánh giá phù hợp, không tạo kỳ thi giả.

Hoạt động khuyến nghị hoặc tự chọn nên tạo cảnh báo khác với hoạt động bắt buộc. Quy tắc nào chặn, quy tắc nào chỉ cảnh báo phải có chủ sở hữu và căn cứ chính sách.

## 7. Quy trình từ đề xuất đến được phép bắt đầu

### Bước 1. Tạo phương án theo đúng lần đăng ký

Chọn lần đăng ký học phần còn hiệu lực, chương trình áp dụng và đợt thực tập. Lấy dữ liệu hồ sơ cần thiết thay vì yêu cầu sinh viên nhập lại toàn bộ.

Nếu sinh viên chưa đăng ký hoặc đang ở danh sách chờ của lớp học phần, hệ thống có thể cho lưu nháp theo quy định, nhưng không tự chuyển sang “đủ điều kiện bắt đầu”.

### Bước 2. Kiểm tra điều kiện học thuật

Kiểm tra điều kiện tiên quyết dựa trên chương trình của khóa và các quyết định công nhận tương đương đã có hiệu lực.

Ví dụ, SV01 chưa có kết quả HP301 nhưng có đề nghị công nhận tín chỉ đang chờ duyệt thì chưa thể coi là đã đạt HP301. Kết quả phúc khảo đang chờ cũng không tự động thay đổi trạng thái hiện hành. Nếu chính sách cho phép tham gia có điều kiện, phải có quyết định rõ ràng, hạn hoàn tất và cách xử lý khi điều kiện không được đáp ứng.

### Bước 3. Kiểm tra đơn vị tiếp nhận và năng lực tiếp nhận

Xác minh đầu mối, phạm vi công việc, địa điểm, thời gian, năng lực hướng dẫn và số sinh viên được nhận theo từng đợt hoặc khoảng ngày.

Năng lực có thể giới hạn theo địa điểm và người hướng dẫn, không chỉ theo tên doanh nghiệp. Đơn vị có hai địa điểm không có nghĩa là sinh viên được tự chuyển giữa hai nơi.

### Bước 4. Lập và kiểm tra lịch

Tạo lịch cơ sở, ngoại lệ và danh mục hoạt động bắt buộc; kiểm tra giao nhau, di chuyển, khung giờ, giới hạn và tổng giờ dự kiến.

Khi tổng giờ dưới 240 trong ví dụ, yêu cầu điều chỉnh phương án hoặc quyết định ngoại lệ theo thẩm quyền. Không “làm tròn” giờ để đạt điều kiện.

### Bước 5. Lấy các xác nhận cần thiết

Mỗi xác nhận phải chỉ ra người xác nhận, vai trò, phiên bản tài liệu và thời điểm. Một thư chấp nhận chung không thay thế tất cả các xác nhận cá nhân nếu chính sách yêu cầu phụ lục riêng.

### Bước 6. Kiểm tra lại trước kích hoạt

Giữa lúc nộp và lúc hồ sơ đủ xác nhận, có thể đã xảy ra:

- Lần đăng ký bị hủy hoặc chuyển lớp.
- Lịch thi hoặc lịch học bắt buộc thay đổi.
- Suất tiếp nhận cuối đã được phân cho hồ sơ khác.
- Điều kiện học thuật thay đổi sau khi chốt kết quả.
- Thỏa thuận chung hết hạn hoặc thay đổi.

Vì vậy cần kiểm tra lại trên phiên bản nguồn mới nhất phù hợp trước khi kích hoạt, không dùng mãi kết quả “đã hợp lệ” từ lúc lưu nháp. Lưu kết quả kiểm tra để có thể giải thích quyết định.

### Bước 7. Theo dõi, điều chỉnh và kết thúc

Khi có thay đổi, chỉ mở lại các phần phê duyệt bị ảnh hưởng theo quy định. Khi đợt kết thúc, đối soát lịch, giờ, báo cáo và đánh giá; lưu phần việc còn thiếu riêng với trạng thái kết thúc thỏa thuận.

## 8. Suất cuối, danh sách chờ và thay đổi đồng thời

Có ít nhất hai năng lực độc lập:

1. **Năng lực lớp học phần:** do trường quản lý.
2. **Năng lực tiếp nhận:** do đơn vị tiếp nhận và trường xác nhận cho địa điểm, khoảng thời gian, người hướng dẫn hoặc nhóm công việc.

Một sinh viên đứng đầu danh sách chờ của doanh nghiệp có thể chưa đủ điều kiện vào lớp thực tập. Ngược lại, đã đăng ký lớp thành công không bảo đảm có chỗ ở doanh nghiệp mong muốn.

### Tranh suất cuối

Giả sử nơi tiếp nhận DN-A chỉ còn một suất trong cùng đợt, hai sinh viên cùng gửi xác nhận cuối:

- Không chỉ đếm số chỗ còn lại khi mở màn hình.
- Việc cấp suất và ghi nhận hồ sơ phải được bảo vệ như một quyết định nhất quán.
- Chỉ một hồ sơ được cấp suất; hồ sơ còn lại nhận kết quả rõ ràng như hết suất hoặc vào danh sách chờ.
- Nếu có cơ chế giữ chỗ, cần thời hạn, điều kiện gia hạn, cách giải phóng và cách xử lý xác nhận đến muộn.

Giữ chỗ không phải thỏa thuận có hiệu lực. Thời điểm doanh nghiệp gửi xác nhận và thời điểm hệ thống nhận được cũng cần được lưu riêng nếu chúng ảnh hưởng việc xét hạn.

### Danh sách chờ không được thăng hạng mù

Khi có suất trống, kiểm tra lại thứ tự và điều kiện:

- Sinh viên còn mong muốn chỗ này không?
- Lần đăng ký còn hiệu lực không?
- Điều kiện tiên quyết theo chương trình của khóa đã đạt chưa?
- Lịch mới nhất có phù hợp không?
- Hồ sơ có đang có nơi thực tập khác hoặc giới hạn số phương án đồng thời không?

Không tự hủy chỗ đang có để nhận chỗ từ danh sách chờ, trừ khi sinh viên đã lựa chọn và quy trình cho phép.

### Hai người cùng sửa lịch

Nếu đầu mối trường và đơn vị tiếp nhận cùng sửa từ lịch phiên bản 3, không cho lần lưu sau âm thầm đè lần trước. Yêu cầu đối chiếu phiên bản nền, chỉ ra thay đổi và duyệt bản hợp nhất. Lịch đang hiệu lực vẫn là lịch đã duyệt gần nhất trong khi bản mới chờ xử lý.

## 9. Từ giờ dự kiến đến giờ được công nhận

Cần tách ít nhất ba đại lượng:

| Đại lượng | Nguồn | Cách sử dụng |
|---|---|---|
| Giờ dự kiến | Các khoảng làm việc trong lịch đã duyệt sau ngoại lệ | Đánh giá phương án có khả năng đáp ứng yêu cầu |
| Giờ thực hiện khai báo | Nhật ký của sinh viên hoặc dữ liệu hiện diện được phép sử dụng | Đầu vào chờ kiểm tra |
| Giờ được xác nhận hợp lệ | Kết quả đối soát theo quy tắc và thẩm quyền | Kiểm tra yêu cầu hoàn thành về thời gian |

Quy tắc tính phải nêu rõ loại thời gian được tính, đơn vị phút/giờ, cách xử lý nghỉ giữa ca, trùng khoảng và độ chính xác. Chỉ làm tròn theo chính sách đã xác định, không làm tròn tùy từng màn hình.

Trong ví dụ, thời gian di chuyển, nghỉ trưa và khoảng không thực hiện không được tính. Một ngày có hai bản ghi 08:00–12:00 và 10:00–12:00 không tạo ra 6 giờ hợp lệ. Phải phát hiện chồng lấn, xác định bản ghi đúng và lưu lịch sử sửa.

Làm ngoài lịch được duyệt là một ngoại lệ cần xử lý, không tự động tính bằng không cũng không tự động chấp nhận. Ghi nhận sự kiện thực tế và chuyển người có thẩm quyền quyết định theo TT-GD01-2027.1, kèm lý do và minh chứng.

### Học lại, đổi nơi và công nhận tín chỉ

- **Học lại:** tạo lần đăng ký mới. Giờ từ lần trước chỉ được chuyển sang nếu có quy định và quyết định bảo lưu/công nhận; giữ liên kết nguồn, không sao chép như giờ mới thực hiện.
- **Đổi nơi:** chốt phần công việc đã xác nhận ở nơi cũ; xác định phần được bảo lưu, phần phải bổ sung, ngày kết thúc nơi cũ và ngày bắt đầu nơi mới.
- **Công nhận tín chỉ:** kết quả công nhận là quyết định học thuật có phạm vi cụ thể. Không lấy thỏa thuận doanh nghiệp làm bằng chứng duy nhất để miễn toàn bộ học phần.
- **Phúc khảo:** xử lý theo lần đánh giá và chính sách tương ứng. Việc điểm thay đổi không cho phép sửa ngầm lịch sử xác nhận giờ hoặc chữ ký.
- **Thực tập kết hợp khóa luận:** gắn minh chứng với các yêu cầu tương ứng; đánh dấu việc dùng chung được phép nếu có. Không nhân đôi giờ chỉ vì có hai liên kết học phần.

## 10. Những thay đổi phải có người chịu trách nhiệm

| Sự kiện | Kiểm tra chính | Kết quả nghiệp vụ cần có |
|---|---|---|
| Trường thêm lịch thi bắt buộc | Đúng sinh viên/lần thi, khoảng giao và di chuyển | Tạo hồ sơ xung đột và yêu cầu điều chỉnh, không chỉ gửi thông báo |
| Doanh nghiệp thay giờ làm | Hiệu lực, số giờ, hoạt động trường, người duyệt | Lịch mới được duyệt hoặc giữ lịch cũ kèm quyết định khác |
| Sinh viên xin nghỉ | Lý do, ngày nghỉ, thiếu giờ, thời hạn hoàn thành | Quyết định nghỉ và phương án xử lý phần thiếu nếu cần |
| Doanh nghiệp nghỉ đột xuất | Các khoảng bị hủy, ảnh hưởng mốc hoàn thành | Ngoại lệ lịch và điều chỉnh dự báo giờ |
| Chuyển địa điểm | Thời gian di chuyển, điều kiện địa điểm, phạm vi thỏa thuận | Phụ lục/phương án đã duyệt trước áp dụng theo quy định |
| Người hướng dẫn thay đổi | Thẩm quyền xác nhận và phạm vi bàn giao | Mốc chuyển trách nhiệm, quyền truy cập phù hợp |
| Sinh viên hủy học phần | Ngày hiệu lực và nghĩa vụ còn tồn tại | Dừng hoặc xử lý phương án, thông báo cho các bên theo quy trình |
| Tạm dừng vì sự cố | Phạm vi thời gian và điều kiện tiếp tục | Quyết định tạm dừng; lịch không tiếp tục được tính như bình thường |
| Đề nghị kéo dài thực tập | Cửa sổ học vụ, thỏa thuận chung, lịch đánh giá, suất tiếp nhận | Quyết định gia hạn hoặc phương án khác, không chỉ tăng ngày kết thúc |
| Nhận xác nhận muộn | Thời điểm sự kiện và thời điểm ghi nhận | Đối soát có dấu vết, không sửa lịch sử để che việc trễ |

Nếu lịch thi được công bố sau khi phương án thực tập đã duyệt, đó không phải lỗi nhập lịch ban đầu của sinh viên. Tuy nhiên, hồ sơ vẫn cần được xử lý. Hệ thống phải chỉ ra phần bị ảnh hưởng, chủ thể giải quyết, hạn xử lý và trạng thái trong khi chờ, thay vì âm thầm đổi một trong hai lịch.

## 11. Dữ liệu tối thiểu để kiểm chứng quyết định

Mô hình tham khảo sau là dữ liệu nghiệp vụ, không bắt buộc là cấu trúc bảng triển khai.

### Nhóm học thuật

- Mã sinh viên, khóa, chương trình áp dụng và phiên bản.
- Mã kỳ học, học phần, lớp học phần và lần đăng ký.
- Mã điều kiện tiên quyết và bằng chứng kết quả/công nhận có hiệu lực.
- Chính sách học vụ, thực tập, đánh giá áp dụng cùng căn cứ chuyển tiếp nếu có.

### Nhóm thỏa thuận và phương án

- Mã hồ sơ, phiên bản, trạng thái; phiên bản nền khi sửa.
- Các bên, vai trò, người được ủy quyền và phạm vi thẩm quyền.
- Đơn vị, địa điểm, đầu mối, người hướng dẫn.
- Khoảng ngày áp dụng, ngày hiệu lực và ngày kết thúc thực tế.
- Mục tiêu, nhiệm vụ, yêu cầu báo cáo và đánh giá.
- Các xác nhận gắn với phiên bản nội dung.
- Hồ sơ gốc, phụ lục, quyết định tạm dừng/gia hạn/chấm dứt và quan hệ thay thế.

### Nhóm lịch và thực hiện

- Phiên bản lịch cơ sở, quy tắc lặp và múi giờ.
- Ngoại lệ, buổi bù, nguồn lịch học/thi và phiên bản nguồn.
- Địa điểm, hình thức, khoảng đệm di chuyển.
- Yêu cầu đổi lịch, lý do, người duyệt và thời điểm áp dụng.
- Nhật ký, giờ khai báo, giờ xác nhận, lý do loại hoặc điều chỉnh.
- Nguồn giờ bảo lưu, phạm vi công nhận và quyết định cho phép.

### Nhóm dấu vết quyết định

- Ai làm gì, khi nào và trên phiên bản nào.
- Thời điểm sự kiện thực tế, thời điểm ký, thời điểm ghi nhận.
- Kết quả kiểm tra, quy tắc vi phạm và người xử lý ngoại lệ.
- Thông báo đã gửi, bên nhận và trạng thái xử lý liên quan.

Thông tin học vụ và đánh giá chỉ chia sẻ cho đơn vị tiếp nhận trong phạm vi cần thiết và được phép. Doanh nghiệp không cần toàn bộ bảng điểm để xác nhận một buổi làm việc. Sinh viên không được xem hồ sơ cá nhân của người khác để biết thứ tự danh sách chờ; có thể hiển thị vị trí hoặc trạng thái phù hợp mà không lộ danh tính.

Khi đổi người hướng dẫn hoặc chấm dứt thực tập, phải điều chỉnh quyền truy cập. Thời hạn lưu hồ sơ và minh chứng cần theo chính sách của cơ sở, không tự đặt thời hạn chung cho mọi dữ liệu.

## Sản phẩm mẫu: bộ quyết định cho một đợt thực tập

### Bối cảnh và dữ kiện đầu vào

Dùng nguyên bộ dữ kiện GD-01 ở mục 3. SV01 đã đạt HP301 theo CT-CNTT-K2025 phiên bản 2, DK-SV01-TT401-01 còn hiệu lực và lớp TT401-01 còn chỗ. Phương án PA-SV01 bản 1, thỏa thuận TT-SV01 bản 1 và lịch L-SV01 bản 1 cùng ghi DN-A, cửa sổ 06/09–28/11/2027 và lịch cơ sở 288 giờ. Thỏa thuận chung bao phủ toàn bộ khoảng này. DN-A chỉ còn một suất tiếp nhận cho cùng địa điểm và đợt.

Trong riêng ca minh họa này, TT-GD01-2027.1 yêu cầu xác nhận của đại diện trường có thẩm quyền, đại diện DN-A và sinh viên; cả ba đã xác nhận đúng bộ bản 1 vào 01/09/2027. Chính sách giả định cho phép hồ sơ không được cấp suất vào danh sách chờ theo thứ tự hợp lệ, sau khi sinh viên đồng ý. Không dùng các giả định này làm mẫu bắt buộc cho cơ sở khác.

Ngày 06/09, kiểm tra lại cho thấy điều kiện học thuật, lần đăng ký, lịch và thỏa thuận chung vẫn hợp lệ. SV01 được cấp suất DN-A. Ngày 13/09, DN-A đề nghị từ tuần tiếp theo chuyển buổi thứ Ba 13:00–17:00 sang thứ Tư 09:00–13:00. Đến 28/11, giờ thực hiện đã đối soát là 244 giờ hợp lệ, nhưng báo cáo và lần đánh giá cuối còn chờ xử lý.

### Sản phẩm đầu ra: bộ quy tắc quyết định

Các quy tắc dưới đây được kiểm tra theo giai đoạn; một kết quả chặn không xóa những vi phạm khác cần thông báo. Chỉ nhóm quy tắc Q1–Q4 cùng đạt mới cho phép kích hoạt.

| Mã | Điều kiện kiểm chứng | Quyết định và bằng chứng phải lưu |
|---|---|---|
| Q1 | Lần đăng ký còn hiệu lực; đạt HP301 theo chương trình khóa K2025 bản 2 hoặc có quyết định tương đương hiệu lực | Ghi mã lần đăng ký, phiên bản chương trình, căn cứ kết quả; nếu thiếu thì chặn bắt đầu, không dùng điểm phúc khảo dự kiến |
| Q2 | Thỏa thuận, phương án và lịch thuộc đúng bộ phiên bản đã được các vai trò yêu cầu xác nhận; thỏa thuận chung bao phủ thời gian | Ghi từng xác nhận và phạm vi; nếu lịch đổi thì xác định lại những xác nhận bị ảnh hưởng, không lấy chữ ký bản 1 duyệt bản 2 |
| Q3 | Đến ngày hiệu lực; không trùng hoạt động bắt buộc, đủ thời gian di chuyển, không vượt 8 giờ/ngày và 24 giờ/tuần; kế hoạch đáp ứng 240 giờ | Lưu nguồn lịch học/thi đã đối chiếu, tổng 288 giờ trước ngoại lệ và kết quả từng kiểm tra; chưa đến 06/09 thì chỉ giữ trạng thái đủ xác nhận |
| Q4 | Suất lớp của lần đăng ký vẫn hợp lệ và việc cấp suất DN-A được xác nhận nhất quán tại thời điểm kích hoạt | Cấp đúng một suất tiếp nhận kèm mã hồ sơ, không cấp lại suất lớp đã có; nếu mất suất DN-A thì không kích hoạt và trả kết quả hết suất hoặc chờ theo chính sách, dù các chữ ký đã đủ |
| Q5 | Yêu cầu đổi lịch giao với hoạt động bắt buộc tại trường | Không áp dụng lịch đề xuất; ghi ngày, hai khoảng giao, người xử lý và phương án cần sửa; lịch bản 1 còn hiệu lực |
| Q6 | Hai người gửi sửa từ cùng phiên bản nền nhưng đã có thay đổi được ghi nhận | Yêu cầu đối chiếu và hợp nhất; không để lần lưu sau khôi phục buổi đã hủy hoặc xóa điều chỉnh trước |
| Q7 | Hết cửa sổ thực tập, đã đối soát giờ nhưng đánh giá chưa chốt | Kết thúc thỏa thuận theo quyết định; ghi riêng tổng giờ hợp lệ và kết quả học phần còn chờ, không tự công nhận tín chỉ |
| Q8 | Có yêu cầu dùng lại giờ từ lần đăng ký trước | Chỉ đưa phần được quyết định bảo lưu/công nhận vào phạm vi cho phép; giữ nguồn giờ, không tạo nhật ký mới cho thời gian cũ |

### Hồ sơ kết quả đầu-cuối của SV01

| Mốc | Trạng thái và kết quả đầy đủ |
|---|---|
| 01/09/2027 | TT-SV01 bản 1 đủ ba xác nhận; PA-SV01 bản 1 và L-SV01 bản 1 đã duyệt; chưa cho bắt đầu vì chưa đến ngày hiệu lực |
| 06/09/2027 | Q1–Q4 đạt sau kiểm tra lại; TT-SV01 có hiệu lực, một suất DN-A gắn với DK-SV01-TT401-01; lịch hiệu lực là L-SV01 bản 1, dự kiến 288 giờ |
| 13/09/2027 | Yêu cầu đổi lịch YC-01 bị chặn theo Q5: thứ Tư 09:00–13:00 giao hoạt động trường 09:00–11:00. YC-01 chuyển yêu cầu sửa, chưa có bản lịch thay thế được duyệt; tổng dự kiến vẫn là 288 giờ |
| 28/11/2027 | Thỏa thuận kết thúc theo thời hạn; đối soát ghi 244 giờ hợp lệ, đạt yêu cầu thời gian 240 giờ. Báo cáo và lần đánh giá cuối còn chờ, nên không ghi học phần đạt hoặc cấp 4 tín chỉ chỉ từ số giờ |

**Ngoại lệ có thể kiểm thử:** nếu một sinh viên khác giành được suất DN-A trước quyết định Q4 của SV01, SV01 không được kích hoạt. Hồ sơ đủ xác nhận vẫn được giữ, nhưng phải nhận kết quả hết suất/chờ hoặc chọn nơi khác theo quy trình; không âm thầm tăng năng lực DN-A. Nếu đang giữ chỗ, phải kiểm tra thêm hạn giữ chỗ và không đánh đồng giữ chỗ với có hiệu lực.

Bốn lựa chọn thiết kế cần bảo vệ:

1. **Khóa căn cứ theo sinh viên và phiên bản:** HP301 được xét theo chương trình của K2025, giúp giải thích quyết định khi khóa sau đổi điều kiện hoặc sau này có công nhận tín chỉ.
2. **Kiểm tra lại lúc kích hoạt:** kết quả đúng ngày nộp không bảo đảm còn suất hoặc lịch không đổi ngày bắt đầu; vì vậy lưu một quyết định mới thay vì tái sử dụng dấu hợp lệ cũ.
3. **Giữ lịch hiệu lực khi thay đổi chưa đạt:** YC-01 không làm mất lịch bản 1; nhờ đó dự báo giờ và nghĩa vụ của các bên không dao động theo một đề xuất chưa duyệt.
4. **Chốt từng lớp bằng chứng:** 244 giờ đủ ngưỡng thời gian nhưng chưa thay thế báo cáo và lần đánh giá. Kết thúc thỏa thuận không tạo một kết quả học phần hay lần thi giả.

## Bài thực hành

Các bài dưới đây là các ca độc lập, không cộng dồn thay đổi hoặc số giờ giữa các bài. Tất cả dùng chính sách giả định TT-GD01-2027.1, không phải quy định chung của ngành.

### Bài 1. Chọn căn cứ học thuật và phiên bản hồ sơ

SV02 thuộc khóa K2025, CT-CNTT-K2025 bản 2 yêu cầu đạt HP301; chương trình khóa K2026 thay bằng HP302. SV02 đã đạt HP301, chưa học HP302, đăng ký DK-SV02-TT401-01 còn hiệu lực trong lớp TT401-01 ở HK1-2027-2028. Thỏa thuận bản 1 đã đủ xác nhận. Bản 2 đổi địa điểm làm việc, chưa được xác nhận lại; sinh viên yêu cầu bắt đầu ngay theo bản 2. Chính sách yêu cầu xác nhận lại phần địa điểm trước áp dụng.

Yêu cầu: lập một dòng liên kết sinh viên → kỳ học → học phần → lớp học phần → lần đăng ký; kết luận điều kiện tiên quyết và chỉ ra bản nào chưa đủ điều kiện áp dụng. Không cần tính lịch di chuyển khi chưa có địa điểm hợp lệ được duyệt.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

- Liên kết: SV02 → HK1-2027-2028 → TT401 → TT401-01 → DK-SV02-TT401-01; chương trình áp dụng là CT-CNTT-K2025 bản 2.
- Điều kiện học thuật đạt theo HP301; không chặn vì chưa có HP302 của khóa khác. Phải lưu nguồn kết quả HP301 gắn với quyết định kiểm tra.
- Bản 2 chưa được áp dụng vì địa điểm đã đổi nhưng chưa có xác nhận cần thiết. Xác nhận bản 1 không chuyển sang bản 2. Bản 1 chỉ tiếp tục làm căn cứ nếu vẫn còn hiệu lực và các điều kiện khác đạt; dữ kiện chưa đủ để kết luận SV02 được bắt đầu ngay ở địa điểm mới.

</details>

### Bài 2. Tranh suất cuối và kiểm tra lại danh sách chờ

DN-B còn đúng một suất cho cùng địa điểm và đợt. SV03 và SV04 đều đã đủ điều kiện học thuật, lịch hợp lệ, đăng ký lớp thành công và đồng thời đề nghị nhận suất. Quy trình giả định của ca này cấp suất cho hồ sơ được xác nhận nhất quán trước; hồ sơ còn lại vào danh sách chờ nếu đồng ý. Quyết định cấp của SV03 hoàn tất trước và SV04 đồng ý chờ. Sau đó SV03 rút trước khi bắt đầu, nhưng khi xét suất trống, lần đăng ký của SV04 đã bị hủy. Không có người chờ khác.

Yêu cầu: ghi kết quả cho hai hồ sơ lúc tranh suất, số suất đã cấp, và kết quả khi xét SV04 sau đó. Nêu dữ liệu phải kiểm tra lại thay vì tự động kích hoạt theo thứ tự cũ.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

- SV03 được cấp một suất; SV04 ở danh sách chờ, không phải được cấp suất thứ hai. Tại thời điểm đó số suất đã cấp là 1, không vượt năng lực DN-B.
- SV03 rút làm giải phóng suất theo quyết định có hiệu lực. Không cấp cho SV04 vì lần đăng ký đã hủy; ghi lý do không đủ điều kiện, xử lý mục chờ theo chính sách và giữ suất trống khi không có ứng viên hợp lệ khác.
- Ngoài trạng thái đăng ký, cần kiểm tra lại mong muốn nhận chỗ, điều kiện tiên quyết/công nhận, lịch học và lần thi liên quan, cùng nơi thực tập đang giữ. Thứ tự danh sách chờ chỉ quyết định ưu tiên xét, không thay thế điều kiện học thuật và lịch mới nhất.

</details>

### Bài 3. Lịch tuần có hai ngoại lệ

Tiếp tục dùng dữ kiện GD-01 và TT-GD01-2027.1 ở mục 3. SV01 đã có thỏa thuận hợp lệ, đạt HP301 và có lịch cơ sở 24 giờ/tuần tại DN-A.

Xét riêng tuần từ **20/09 đến 26/09/2027**:

1. Thứ Ba 21/09, DN-A nghỉ cả ngày; các buổi 08:00–12:00 và 13:00–17:00 bị hủy.
2. Thứ Năm 23/09, trường thêm một buổi đánh giá bắt buộc 13:00–15:00.
3. Sáng thứ Năm tại DN-A vẫn là 08:00–12:00. Di chuyển từ DN-A đến trường cần ít nhất 60 phút.
4. Thứ Sáu 24/09, hai buổi 08:00–12:00 và 13:00–17:00 đã được duyệt chuyển sang làm từ xa, vẫn giữ nguyên nhiệm vụ và số giờ.
5. SV01 đề nghị bù thêm thứ Bảy 25/09, 08:00–12:00. Phương án minh họa cho phép thêm thứ Bảy khi được cả hai đầu mối có thẩm quyền duyệt; tại thời điểm xét, yêu cầu này **đang chờ duyệt**.
6. Các tuần còn lại giữ nguyên 24 giờ dự kiến/tuần; chưa có nhật ký thực hiện nào được xác nhận.

Giả định hai khoảng thứ Năm 13:00–17:00 và buổi đánh giá không được thực hiện đồng thời. Các ngoại lệ hủy thứ Ba, bỏ buổi làm chiều thứ Năm và chuyển từ xa thứ Sáu đã được duyệt trong bản lịch mới. Không tính giờ di chuyển hay buổi đánh giá vào giờ thực tập.

Hãy xác định:

- Xung đột nào xuất hiện khi trường công bố buổi đánh giá?
- Sáng thứ Năm có đáp ứng điều kiện di chuyển không?
- Tuần này có bao nhiêu giờ dự kiến đã duyệt?
- Buổi bù đang chờ có được cộng vào con số đó không?
- Tổng dự kiến toàn đợt thay đổi thế nào trước và sau khi duyệt buổi bù?
- Có thể kết luận SV01 hoàn thành yêu cầu 240 giờ chưa?
- Nếu một người sửa tiếp từ phiên bản lịch cũ, cần xử lý gì?

<details>
<summary>Đáp án gợi ý Bài 3</summary>

**1. Xung đột:** buổi làm thứ Năm 13:00–17:00 giao trực tiếp với buổi đánh giá 13:00–15:00. Cần điều chỉnh lịch; không coi việc có tên trong lịch doanh nghiệp là lý do miễn buổi đánh giá.

**2. Di chuyển:** kết thúc lúc 12:00, cộng 60 phút, đến trường lúc 13:00. Theo đúng giả định tối thiểu của bài, điều kiện được đáp ứng. Đây là sát giới hạn, không phải có thêm một giờ dự phòng.

**3. Giờ trong tuần đã duyệt:**

| Khoảng | Giờ dự kiến đã duyệt |
|---|---:|
| Thứ Ba | 0 |
| Thứ Năm sáng | 4 |
| Thứ Năm chiều | 0 |
| Thứ Sáu, hai buổi từ xa | 8 |
| Thứ Bảy đang chờ | 0 |
| **Tổng** | **12** |

So với tuần cơ sở 24 giờ, giảm 8 giờ thứ Ba và 4 giờ chiều thứ Năm: 24 − 8 − 4 = **12 giờ**. Việc chuyển từ xa thứ Sáu không làm tăng hoặc giảm giờ trong dữ kiện này.

**4. Buổi bù:** chỉ được cộng sau khi duyệt và có hiệu lực. Khi được duyệt, tuần này có 12 + 4 = **16 giờ**, không vượt giới hạn 8 giờ/ngày và 24 giờ/tuần của ví dụ.

**5. Toàn đợt:**

- Trước duyệt buổi bù: 11 tuần × 24 + 12 = **276 giờ dự kiến**.
- Sau duyệt buổi bù: 11 tuần × 24 + 16 = **280 giờ dự kiến**.
- Phần dự phòng trên ngưỡng 240 tương ứng là **36 giờ** và **40 giờ**.

Không tính buổi bù hai lần và không cộng các buổi đã hủy. Số liệu này chỉ đúng với giả định không có ngoại lệ nào khác.

**6. Hoàn thành:** chưa thể kết luận. Chưa có giờ thực hiện được xác nhận, chưa kiểm tra báo cáo và đánh giá. 276 hoặc 280 giờ chỉ cho thấy kế hoạch còn khả năng đáp ứng yêu cầu thời gian.

**7. Sửa từ bản cũ:** từ chối ghi đè im lặng, yêu cầu đối chiếu với bản mới, giải quyết chênh lệch và lấy lại những phê duyệt cần thiết. Không khôi phục buổi đã hủy chỉ vì bản cũ còn chứa buổi đó.

</details>

### Bài 4. Học lại, bảo lưu giờ và đánh giá đang chờ

SV05 học lại TT401 bằng lần đăng ký mới DK-SV05-TT401-02. Lần đăng ký trước có 100 giờ hợp lệ. Quyết định QD-05 đã có hiệu lực cho phép bảo lưu đúng 80 giờ từ lần trước để xét thời gian cho lần mới; không chuyển điểm và không miễn báo cáo. Lần mới có 150 giờ khai báo, trong đó 140 giờ đã xác nhận hợp lệ, 10 giờ còn chờ xác nhận. Ngưỡng thời gian vẫn là 240 giờ. SV05 xin công nhận thêm 20 giờ từ một đợt khác nhưng hồ sơ chưa duyệt, đồng thời đang phúc khảo kết quả lần đánh giá trước. Không có quyết định cho tham gia hoặc công nhận có điều kiện.

Yêu cầu: lập bảng nguồn giờ dùng được/chưa dùng được, tính số giờ tối thiểu còn thiếu theo bằng chứng hiện hành và nếu 10 giờ đang chờ được xác nhận hợp lệ. Đề xuất ít nhất bốn trường dấu vết để tránh đếm trùng; kết luận có được chốt học phần đạt từ phúc khảo đang chờ không.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Nguồn | Được tính hiện tại | Căn cứ |
|---|---:|---|
| Giờ từ lần đăng ký trước | 80 | QD-05 chỉ cho dùng 80 trong 100 giờ, phải giữ liên kết nguồn |
| Giờ mới đã xác nhận | 140 | Có xác nhận hợp lệ cho lần đăng ký mới |
| Giờ mới còn chờ | 0 | Chưa có kết quả đối soát; theo dõi riêng 10 giờ đề xuất |
| Hồ sơ công nhận từ đợt khác | 0 | 20 giờ đang chờ không phải quyết định hiệu lực |
| **Tổng hiện tại** | **220** | Không cộng 100 và 80 như hai nguồn độc lập |

Hiện thiếu 240 − 220 = **20 giờ hợp lệ**. Nếu toàn bộ 10 giờ đang chờ được xác nhận hợp lệ, tổng là 230 và còn thiếu **10 giờ**, không phải tự động đủ 240. Hai mươi giờ đề nghị công nhận không được cộng trong cả hai phép tính này.

Dấu vết tối thiểu gồm mã lần đăng ký nguồn, mã lần đăng ký đích, mã/phiên bản quyết định QD-05, mã khoảng giờ gốc và số giờ được phép dùng, trạng thái xác nhận, phạm vi không chuyển điểm, người quyết định và thời điểm hiệu lực. Liên kết nguồn giúp đối soát việc sử dụng lại, thay vì sao chép giờ thành nhật ký mới.

Không chốt học phần đạt: thời gian hiện chưa đủ, báo cáo chưa được miễn và phúc khảo đang chờ chưa thay đổi kết quả đã có hiệu lực. Khi có kết quả phúc khảo, lưu vào đúng lần đánh giá và xét lại theo phạm vi chính sách, không tự chuyển kết quả sang lần học lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thỏa thuận chung còn hiệu lực chưa đủ chứng minh SV01 được bắt đầu thực tập?
2. Hồ sơ đủ chữ ký ngày 01/09 nhưng ngày hiệu lực là 06/09: hai trạng thái này khác nhau ở điểm nào?
3. Hai khoảng hoạt động không giao nhau có bảo đảm lịch ngoài trường khả thi không? Vì sao?
4. Danh sách chờ lớp học phần và danh sách chờ nơi tiếp nhận có thể gộp thành một danh sách không?
5. Lịch thi lại được công bố sau khi lịch thực tập đã duyệt làm phát sinh trách nhiệm gì, và phải gắn với đối tượng nào?
6. Thỏa thuận đã kết thúc và có đủ giờ hợp lệ thì vì sao chưa được tự công nhận tín chỉ hoặc miễn bảo vệ khóa luận?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Thỏa thuận chung chỉ chứng minh phạm vi cam kết giữa trường và đơn vị. SV01 vẫn cần lần đăng ký hiệu lực, điều kiện theo chương trình khóa, phương án cá nhân, lịch, xác nhận đúng phiên bản và suất tiếp nhận phù hợp; thiếu một điều kiện chặn thì chưa được bắt đầu.
2. Đủ xác nhận chứng minh các bên đã chấp thuận đúng nội dung, còn có hiệu lực cần đến mốc đã quy định và vượt kiểm tra trước kích hoạt. Không được dùng ngày ký để cho thực tập sớm hoặc lùi ngày hiệu lực nhằm hợp thức hóa giờ đã làm.
3. Không. Cần thêm thời gian di chuyển, địa điểm, giới hạn giờ ngày/tuần, ngày nghỉ, cửa sổ thực tập và quyết định tạm dừng. Ví dụ kết thúc ở DN-A lúc 12:30 rồi học ở trường lúc 13:00 không đủ đệm 60 phút.
4. Không nên gộp vì chúng thuộc hai nguồn năng lực và điều kiện xét khác nhau. Được cấp một suất ở doanh nghiệp không tạo ra một lần đăng ký lớp thành công; khi có suất phải kiểm tra cả hai phạm vi.
5. Cần kiểm tra lại xung đột, ghi nhận khoảng bị ảnh hưởng và người chịu trách nhiệm giải quyết, không coi gửi thông báo là đã xử lý. Chỉ xét lịch gắn với chính sinh viên và đúng lần thi/lần đánh giá, không lấy mọi lịch thi của trường để chặn lịch.
6. Đủ giờ chỉ đáp ứng một yêu cầu về thời gian; kết quả học phần còn cần minh chứng chuẩn đầu ra, báo cáo và đánh giá theo chính sách. Công nhận tín chỉ hay dùng chung minh chứng cho khóa luận cần quyết định có phạm vi rõ, không tự nhân đôi giờ hoặc miễn bảo vệ từ thỏa thuận doanh nghiệp.

</details>

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây dùng chính phạm vi giả định, cần thay bằng chính sách thực tế khi triển khai.

| Tình huống | Kết quả mong đợi |
|---|---|
| SV01 đạt HP301 theo chương trình khóa K2025 phiên bản 2; chương trình khóa sau có điều kiện khác | Kiểm tra theo chương trình áp dụng cho SV01, lưu phiên bản và căn cứ |
| Một bên xác nhận bản 1, lịch trong bản 2 đã thay đổi nhưng chưa được xác nhận | Không coi bản 2 đủ xác nhận bằng dấu vết của bản 1 |
| Hồ sơ đủ xác nhận ngày 01/09, ngày bắt đầu được duyệt là 06/09 | Không tự kích hoạt thực tập từ 01/09 |
| Làm đến 12:30 tại DN-A, học ở trường từ 13:00, yêu cầu di chuyển 60 phút | Phát hiện xung đột di chuyển dù hai khoảng không giao trực tiếp |
| Hai hồ sơ cùng tranh một suất còn lại của DN-A | Chỉ một hồ sơ được cấp suất; hồ sơ còn lại có kết quả rõ ràng, không vượt năng lực |
| Sinh viên lên đầu danh sách chờ nhưng lần đăng ký đã hủy | Không tự cấp suất; xử lý theo quy tắc danh sách chờ và lưu lý do |
| Một buổi bù còn đang chờ duyệt | Không cộng vào tổng giờ dự kiến đã duyệt; có thể hiển thị riêng phần đang đề xuất |
| Trường công bố lịch thi lại gắn với sinh viên sau khi lịch thực tập được duyệt | Kiểm tra lại, tạo hồ sơ xung đột có người chịu trách nhiệm |
| Hai nhật ký chồng thời gian của cùng sinh viên | Không cộng kép; yêu cầu đối soát và giữ dấu vết điều chỉnh |
| Sinh viên học lại và có giờ đã xác nhận ở lần đăng ký trước | Không tự chuyển giờ; chỉ dùng khi có quyết định bảo lưu/công nhận phù hợp |
| Kết quả phúc khảo còn chờ nhưng sinh viên cần điều kiện tiên quyết để bắt đầu | Không coi kết quả mong đợi là đã có hiệu lực; dùng cơ chế có điều kiện nếu chính sách cho phép |
| Thỏa thuận đã kết thúc nhưng báo cáo chưa được đánh giá | Giữ riêng trạng thái thỏa thuận và trạng thái hoàn thành học phần |
| Hai người gửi thay đổi từ cùng phiên bản lịch nền | Không để lần lưu sau xóa thay đổi đã được ghi nhận; yêu cầu đối chiếu phiên bản |
| Xác nhận bổ sung được ghi nhận sau ngày thực tập | Lưu đúng các thời điểm, chuyển xử lý ngoại lệ, không lùi ngày duyệt |

Ngoài thông báo lỗi, mỗi kết quả chặn nên trả lời được: vi phạm khoảng nào, căn cứ quy tắc nào, ai có thể xử lý và cần thay đổi dữ kiện gì. Không hiển thị chung “lịch không hợp lệ” cho cả trùng giờ, thiếu thời gian di chuyển và hết suất.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu tệp thỏa thuận, không gắn lần đăng ký hoặc phiên bản | Không truy ra phạm vi hiệu lực và nội dung từng người đã xác nhận; tệp mới có thể che mất bản cũ | Lưu mã hồ sơ, phiên bản, liên kết lần đăng ký, bên ký, thời điểm ký và hiệu lực; giữ tệp của từng bản thay vì thay thế tệp cũ |
| Đủ chữ ký ngày 01/09 là cho bắt đầu ngay | Bỏ qua ngày hiệu lực 06/09, điều kiện học thuật và suất tiếp nhận; phát sinh giờ ngoài phương án hợp lệ | Giữ trạng thái đủ xác nhận, chặn kích hoạt đến ngày hiệu lực và kiểm tra lại cả học thuật, lịch, năng lực tại quyết định kích hoạt |
| Lấy chương trình mới nhất để xét HP302 cho SV01 | Không xác định chương trình áp dụng theo khóa; chặn sai người đã đạt HP301 hoặc cho qua sai điều kiện | Tra CT-CNTT-K2025 bản 2 và quyết định chuyển tiếp của SV01; lưu căn cứ thay vì chỉ lưu kết quả đạt/không đạt |
| Ghi 288 giờ kế hoạch thành 288 giờ thực hiện | Gộp dự kiến, khai báo và xác nhận; báo cáo tiến độ sai và có thể công nhận khi chưa thực tập | Hiển thị ba chỉ tiêu riêng; chỉ cộng nhật ký đã xác nhận hợp lệ vào ngưỡng 240, còn lịch chỉ dùng dự báo khả năng đáp ứng |
| Hai buổi không giao nhau thì coi lịch hợp lệ | Không xét địa điểm, đệm di chuyển, ngày nghỉ và giới hạn giờ; sinh viên không thể đến đúng giờ hoặc vượt khung cho phép | Kiểm tra giao khoảng rồi kiểm tra di chuyển và giới hạn; kết thúc tại DN-A 12:30, học tại trường 13:00 với đệm 60 phút phải bị chặn |
| Sửa lịch lặp nhưng vẫn cộng các buổi cũ | Thiếu quan hệ thay thế và thứ tự áp dụng ngoại lệ; hai lịch cùng tồn tại làm cộng kép giờ hoặc phục hồi buổi đã hủy | Gắn buổi với nguồn và phiên bản; sinh lịch hiệu lực theo lịch cơ sở cộng ngoại lệ hợp lệ, không cộng thêm cả lịch bị thay thế |
| Cho buổi bù vào tổng đã duyệt chỉ vì người xác nhận nhật ký đồng ý | Gộp thẩm quyền xác nhận thực hiện với thẩm quyền đổi lịch; giờ dự báo dựa trên đề xuất chưa hợp lệ | Tách vai trò và bằng chứng duyệt; buổi bù 4 giờ đang chờ hiển thị riêng, chỉ cộng vào tổng sau đủ phê duyệt cần thiết |
| Sao chép toàn bộ giờ học lại hoặc miễn thực tập vì sinh viên đã đi làm | Không có quyết định bảo lưu/công nhận đúng phạm vi; giờ cũ biến thành giờ mới và bị tính hai lần | Tạo lần đăng ký mới, liên kết nguồn giờ, quyết định và số giờ cho phép; kinh nghiệm làm việc chỉ là đầu vào để xét, không tự sinh tín chỉ |
| Gửi thông báo lịch thi mới rồi đóng hồ sơ xung đột | Coi truyền tin là xử lý xong; sinh viên vẫn phải có mặt ở hai nơi và không ai nhận trách nhiệm | Gắn đúng lần thi/lần đánh giá, khoảng giao và người xử lý; chỉ đóng khi có phương án được duyệt hoặc quyết định học vụ giải quyết nghĩa vụ |
| Kết thúc thỏa thuận hoặc đủ giờ thì đánh dấu học phần đạt | Gộp vòng đời cam kết, bằng chứng thời gian và kết quả học thuật; bỏ qua báo cáo, đánh giá hoặc kết quả phúc khảo chưa hiệu lực | Chốt từng trạng thái riêng; 244 giờ hợp lệ cho kết luận đủ thời gian, không cho kết luận đạt học phần khi đánh giá còn chờ |

## Checklist nghiệm thu

- [ ] Mỗi phương án truy được đúng sinh viên, kỳ học, học phần, lớp học phần và lần đăng ký; hồ sơ học lại không ghi đè lần cũ.
- [ ] Kết quả kiểm tra tiên quyết lưu chương trình theo khóa, phiên bản chính sách, căn cứ công nhận/chuyển tiếp và thời điểm hiệu lực.
- [ ] Mỗi xác nhận gắn với đúng phiên bản nội dung và vai trò có thẩm quyền; sửa địa điểm hoặc lịch làm vô hiệu phần xác nhận bị ảnh hưởng theo quy trình.
- [ ] Kích hoạt kiểm tra lại đăng ký, ngày hiệu lực, lịch bắt buộc và cả năng lực lớp lẫn năng lực tiếp nhận; thử hai hồ sơ tranh suất cuối chỉ cấp một suất.
- [ ] Lịch hiệu lực thể hiện được múi giờ, địa điểm, quy tắc lặp, ngoại lệ và quan hệ thay thế; buổi hủy không còn được cộng giờ.
- [ ] Bộ kiểm tra phân biệt giao giờ, thiếu đệm di chuyển và vượt giới hạn; thử đúng biên đến trường lúc 13:00 và trường hợp đến muộn hơn.
- [ ] Buổi bù đang chờ duyệt không làm tăng tổng giờ đã duyệt; sau phê duyệt được cộng đúng một lần và kiểm tra lại giới hạn ngày/tuần.
- [ ] Sự kiện đổi lịch học hoặc lịch thi lại của đúng sinh viên mở hồ sơ xung đột có người xử lý; không tự đóng khi mới gửi thông báo.
- [ ] Danh sách chờ kiểm tra lại điều kiện khi có suất; hồ sơ hủy đăng ký không được tự kích hoạt và không tự hủy chỗ khác của sinh viên.
- [ ] Giờ khai báo, giờ hợp lệ và giờ bảo lưu tách nguồn; hai nhật ký chồng lấn và quyết định chỉ cho dùng một phần giờ không gây đếm kép.
- [ ] Sửa từ phiên bản nền cũ không ghi đè lịch mới; xác nhận muộn lưu riêng ngày sự kiện, ngày ký và ngày ghi nhận, không lùi ngày duyệt.
- [ ] Kết thúc thỏa thuận, đủ thời gian và đạt học phần có bằng chứng riêng; quyền xem hồ sơ được giới hạn theo vai trò và thu hồi phù hợp khi bàn giao hoặc kết thúc.

## 15. Tóm tắt

Thỏa thuận thực tập cần gắn đúng sinh viên, lần đăng ký, chương trình của khóa, cơ sở đào tạo và phiên bản chính sách. Mọi xác nhận phải gắn với nội dung cụ thể, không trôi sang một bản đã sửa.

Lịch ngoài trường phải biểu diễn được khoảng thời gian, ngoại lệ, địa điểm và di chuyển; đồng thời đối chiếu với lịch học, thi và đánh giá của chính sinh viên. Suất tiếp nhận và suất lớp học phần là hai giới hạn khác nhau.

Cuối cùng, **lịch được duyệt không phải giờ đã làm; giờ được xác nhận không tự động là điểm đạt; thỏa thuận kết thúc không tự động là công nhận tín chỉ**. Tách những ranh giới này giúp quản lý thực tập minh bạch và xử lý thay đổi mà không làm mất lịch sử học vụ.

## Tài liệu tham khảo

Các nguồn chính thống sau dùng để đối chiếu cấu trúc thỏa thuận, ghi nhận kết quả và biểu diễn lịch. Đây không phải căn cứ áp dụng tự động quy tắc Erasmus+/ECTS cho mọi cơ sở tại Việt Nam. GD-01, CT-CNTT-K2025 và TT-GD01-2027.1 là dữ kiện giả định của bài; khi triển khai phải có quy chế và phiên bản chính sách thật của cơ sở.

1. **European Commission, Erasmus+ — Guidelines on how to use the Learning Agreement for Traineeships (KA131).** Tra cứu nội dung cam kết của các bên, kế hoạch theo dõi/đánh giá, thay đổi trong đợt và xác nhận sau thực tập; chỉ áp dụng trực tiếp trong đúng phạm vi chương trình đó. [Hướng dẫn chính thức](https://erasmus-plus.ec.europa.eu/resources-and-tools/mobility-and-learning-agreements/learning-agreements/traineeships-agreement-guidelines-ka131).
2. **European Commission — ECTS Users’ Guide (2015), phần Work Placements và các khái niệm về công nhận tín chỉ.** Tra cứu thành phần của thỏa thuận thực tập, nhiệm vụ/chuẩn đầu ra, giờ làm hằng tuần, cơ chế sửa đổi và ghi nhận kết quả; không dùng để đổi máy móc 240 giờ thành tín chỉ của GD-01. [Trang tài liệu chính thức](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **IETF — RFC 5545, Internet Calendaring and Scheduling Core Object Specification (iCalendar).** Tra cứu DTSTART, DTEND, TZID, RRULE, RDATE, EXDATE và RECURRENCE-ID khi cần trao đổi lịch lặp, múi giờ và ngoại lệ; chuẩn lịch không quyết định thay thẩm quyền duyệt hoặc điều kiện hoàn thành học phần. [Đặc tả chính thức](https://www.rfc-editor.org/rfc/rfc5545.html).

