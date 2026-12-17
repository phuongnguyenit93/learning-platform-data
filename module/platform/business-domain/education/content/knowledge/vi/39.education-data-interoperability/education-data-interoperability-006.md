# Phạm vi tham khảo QTI cho câu hỏi, đề thi và kết quả đánh giá

> **Trọng tâm bài học:** Kiểm chứng ý nghĩa của câu hỏi, đề và kết quả khi trao đổi theo phạm vi QTI đã thống nhất, rồi gắn từng báo cáo vào đúng hồ sơ đào tạo. **Nguyên tắc cốt lõi:** Nhập đúng cấu trúc chỉ là bước đầu; chưa chấm đủ, chưa rõ phiên bản hoặc chưa có phê duyệt thì không tự biến dữ liệu trao đổi thành điểm học phần chính thức.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt câu hỏi, cấu trúc đề và báo cáo kết quả trong phạm vi tham khảo QTI.
- Tách dữ liệu trao đổi theo chuẩn khỏi quy tắc đánh giá do từng cơ sở đào tạo ban hành.
- Xác định liên kết giữa học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- Mô tả tiêu chí nghiệm thu khi chuyển đề, nhận điểm, chấm bổ sung và xử lý phúc khảo.
- Thiết kế hồ sơ đối soát phiên bản, trạng thái chấm và thẩm quyền để tránh cập nhật điểm trùng hoặc sai người.

## 1. QTI giải quyết phần nào của liên thông giáo dục?

Khi chuyển ngân hàng câu hỏi từ công cụ biên soạn sang hệ thống thi, điều cần bảo toàn không chỉ là dòng chữ của câu hỏi. Đáp án, cách ghi nhận câu trả lời, quy tắc cho điểm, tài nguyên đi kèm và cấu trúc đề cũng có thể ảnh hưởng đến kết quả đánh giá. QTI, viết tắt của **Question & Test Interoperability**, là chuẩn của 1EdTech phục vụ trao đổi nội dung và dữ liệu đánh giá giữa các hệ thống. Phạm vi này bao gồm câu hỏi, đề thi và báo cáo kết quả; không nên hiểu QTI chỉ là một định dạng tải câu trắc nghiệm. [Tổng quan QTI 3.0 của 1EdTech](https://www.imsglobal.org/spec/qti/v3p0/oview/).

Trong phân tích nghiệp vụ đào tạo, QTI là **điểm tham chiếu cho hợp đồng trao đổi đánh giá**, không phải mô hình thay thế toàn bộ hệ thống quản lý đào tạo. Bài này tập trung vào ba câu hỏi:

1. Khi nhận câu hỏi hoặc đề thi, cơ sở đào tạo cần bảo toàn ý nghĩa gì?
2. Khi nhận kết quả, làm sao gắn đúng người học, lần đăng ký và lần thi?
3. Ai có quyền biến kết quả đánh giá thành điểm học phần và quyết định học vụ?

Các quy trình tuyển sinh, nhập học, xây dựng chương trình, mở lớp, đăng ký học phần, xếp lịch, học phí và xét tốt nghiệp vẫn cần mô hình nghiệp vụ riêng. QTI chỉ tham gia tại những điểm trao đổi đánh giá phù hợp trong chuỗi đó.

## 2. Chốt phiên bản trước khi nói “hỗ trợ QTI”

Không dùng nhãn “QTI” như một cam kết bao quát mọi chức năng. Trong yêu cầu tích hợp, cần ghi rõ ít nhất: phiên bản đặc tả, tài liệu thành phần áp dụng, vai trò xuất/nhập, loại nội dung được hỗ trợ và các giới hạn đã chấp thuận.

Bài này tham khảo nội dung của họ QTI 3, không mặc định sản phẩm đang dùng hỗ trợ toàn bộ họ chuẩn. Tài liệu **Best Practices and Implementation Guide** tại đường dẫn tham khảo ghi Spec Version 3.0.1, Document Version 2.0, ngày 01/10/2024. Đây là mốc tài liệu cho việc đọc, không phải khẳng định đó luôn là phiên bản mới nhất. [Hướng dẫn triển khai QTI 3 của 1EdTech](https://www.imsglobal.org/spec/qti/v3p0/impl/).

Riêng tài liệu Results Reporting 3.0 được dẫn trong bài ghi **Candidate Final Public**, Version 1.0, ngày 01/11/2022. Vì vậy, nếu sử dụng chính tài liệu này, hai bên phải thống nhất rõ trạng thái và phạm vi chấp nhận; không gộp nó thành một tuyên bố “mọi thành phần QTI 3 đều cùng trạng thái phát hành”. [Tài liệu Results Reporting 3.0](https://www.imsglobal.org/sites/default/files/spec/qti/v3/rr-bind/index.html).

Một thỏa thuận phạm vi do dự án tự lập có thể như sau:

| Mục cần chốt | Ví dụ yêu cầu nghiệp vụ của dự án |
|---|---|
| Chiều trao đổi | Công cụ biên soạn xuất, hệ thống thi nhập; hệ thống thi gửi kết quả về vùng tiếp nhận điểm |
| Loại câu hỏi | Một lựa chọn đúng; tự luận cần chấm người |
| Cách tính điểm | Không đổi điểm tối đa, không tự bỏ điểm từng phần nếu nguồn có sử dụng |
| Tài nguyên | Hình, công thức và mô tả thay thế phải có cách kiểm chứng sau nhập |
| Báo cáo kết quả | Chốt tài liệu áp dụng riêng, không suy từ khả năng nhập đề |
| Phần không hỗ trợ | Chặn phát hành hoặc chuyển xử lý có phê duyệt, không âm thầm làm đơn giản câu hỏi |
| Bằng chứng | Bộ đề mẫu, kết quả thử, danh sách sai khác và người phê duyệt |

Bảng này là hồ sơ thỏa thuận của cơ sở đào tạo, **không phải các trường bắt buộc có sẵn trong một tệp QTI**.

## 3. Ba lớp thông tin phải phân biệt

### 3.1. Câu hỏi đánh giá: nội dung và ý nghĩa chấm điểm

Một assessment item có thể chứa nội dung trình bày, vùng tương tác để người học trả lời, khai báo dữ liệu trả lời và thông tin phục vụ xử lý đáp án, điểm hoặc phản hồi. Trong QTI 3, các khái niệm response, response processing và outcome giúp phân biệt câu trả lời với kết quả xử lý. Một item có thể có nhiều tương tác, nên không nên đồng nhất item với một ô trả lời trên màn hình. [QTI 3 Beginner’s Guide](https://www.imsglobal.org/spec/qti/v3p0/guide/).

Ở góc độ nghiệp vụ, cần hỏi:

- Người học phải thực hiện nhiệm vụ gì? Nội dung nào bắt buộc nhìn, nghe hoặc đọc được?
- Một hay nhiều đáp án được chấp nhận? Có điểm từng phần hoặc điểm trừ không?
- Khi nào hiển thị phản hồi? Nội dung nào chỉ giảng viên được xem?
- Câu này được chấm tự động hay cần giảng viên chấm tiếp?
- Câu hỏi thuộc phiên bản nào, đã được phép sử dụng trong kỳ đánh giá nào?

Không suy luận “nhập được nội dung” nghĩa là “bảo toàn cách chấm”. Một câu nhiều lựa chọn bị đổi thành câu một lựa chọn có thể vẫn hiển thị đẹp nhưng đã thay đổi nhiệm vụ đánh giá.

### 3.2. Đề thi: tổ chức nội dung, không phải lịch thi của nhà trường

QTI có mô hình tổ chức test, test part, section và tham chiếu đến item. Mô hình đề có thể thể hiện những quy tắc về tổ chức, điều hướng hoặc giới hạn trong phạm vi đánh giá. [Mô hình Assessment, Section and Item QTI 3.0.1](https://www.imsglobal.org/sites/default/files/spec/qti/v3/info/imsqti_asi_v3p0p1_infomodel_v1p0.html).

Từ đó cần tách hai đối tượng nghiệp vụ:

- **Định nghĩa đề:** các phần, câu hỏi hoặc quy tắc chọn câu, điểm và phiên bản nội dung.
- **Đợt tổ chức thi:** lớp được dự thi, danh sách thí sinh đủ điều kiện, phòng, lịch, giám thị và các quyết định riêng của cơ sở đào tạo.

Cùng một định nghĩa đề có thể được sử dụng trong nhiều đợt tổ chức thi. Ngược lại, một đợt có thể dùng nhiều mã đề hoặc tập câu hỏi đã được lựa chọn khác nhau. Hồ sơ lần thi cần truy vết nội dung thực sự đã giao, không chỉ ghi tên một ngân hàng câu hỏi đang tiếp tục được chỉnh sửa.

### 3.3. Báo cáo kết quả: bằng chứng đánh giá, chưa phải quyết định học vụ

Results Reporting mô tả kết quả tương tác của thí sinh với đề và/hoặc các item. Tài liệu có các khái niệm như assessment result, test result và item result; việc biểu diễn báo cáo này không bắt buộc nội dung gốc phải được biên soạn bằng QTI 3. [Phạm vi Results Reporting 3.0](https://www.imsglobal.org/sites/default/files/spec/qti/v3/rr-bind/index.html).

Khi tiếp nhận báo cáo, cơ sở đào tạo vẫn phải trả lời: đây là kết quả của ai, của lần thi nào, đã chấm đủ chưa, đang ở phiên bản nào và được phép sử dụng vào bảng điểm nào? Tên biến điểm hoặc một con số đơn lẻ không giải quyết những câu hỏi đó.

## 4. Ranh giới giữa chuẩn trao đổi và quy định học vụ

Phần dưới là **phân tích và đề xuất kiểm soát nghiệp vụ của bài học**, không phải tuyên bố mọi quy tắc đều được QTI định nghĩa.

| Vấn đề | QTI có thể là điểm tham chiếu ở đâu? | Cơ sở đào tạo phải quyết định thêm gì? |
|---|---|---|
| Chuyển câu hỏi | Nội dung, tương tác, đáp án, xử lý và kết quả của item theo phạm vi đã chọn | Quyền sử dụng, thẩm định học thuật, phiên bản được phát hành |
| Chuyển đề | Cấu trúc đề và liên kết đến câu hỏi | Đề nào được duyệt cho học phần, lớp và đợt thi nào |
| Nhận kết quả | Dữ liệu kết quả đánh giá theo mô hình báo cáo đã thỏa thuận | Ánh xạ lần thi, trạng thái duyệt, tính điểm học phần |
| Học lại | Có thể nhận kết quả của một lần đánh giá mới | Có tạo lần đăng ký mới không, giữ hay bỏ điểm thành phần cũ |
| Phúc khảo | Có thể trao đổi lại kết quả được điều chỉnh | Thẩm quyền điều chỉnh, lý do, thời điểm có hiệu lực và lịch sử |
| Công nhận tín chỉ | Có thể cung cấp một phần minh chứng đánh giá | Tương đương học phần, chương trình áp dụng, quyết định công nhận |
| Tiên quyết và đăng ký lớp | Không dùng gói đề để quyết định quyền đăng ký | Chương trình của khóa, kết quả đã được công nhận, sức chứa và điều kiện đăng ký |
| Xét tốt nghiệp | Kết quả đánh giá là một đầu vào gián tiếp | Tổng tín chỉ, học phần bắt buộc và các điều kiện của chính sách áp dụng |

Ví dụ, một điểm thi cao không tự tạo quyết định công nhận tín chỉ. Một người có tài khoản trong hệ thống thi cũng không mặc nhiên có lần đăng ký học phần hợp lệ. Cần đặt cổng kiểm soát giữa kết quả đánh giá và hồ sơ đào tạo chính thức.

## 5. Mô hình liên kết tối thiểu trong hệ thống đào tạo

### 5.1. Không gộp các cấp định danh

| Khái niệm | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị trong chương trình, ví dụ DB201 | Dùng mã học phần làm định danh duy nhất của mọi kết quả |
| Lớp học phần | Một lần mở lớp để giảng dạy học phần | Cho rằng hai lớp cùng học phần có chung danh sách và lịch |
| Kỳ học | Bối cảnh thời gian tổ chức đào tạo | Chỉ lưu năm học, không phân biệt kỳ |
| Lần đăng ký | Việc một người học tham gia học phần qua một đăng ký cụ thể | Ghi đè lịch sử học lại vào đăng ký cũ |
| Lần thi | Một lần dự đánh giá được cơ sở đào tạo quản lý | Xem gửi lại báo cáo hoặc phúc khảo là thi thêm một lần |
| Phiên bản kết quả | Một trạng thái kết quả của cùng lần thi tại một thời điểm | Lấy bản đến sau cùng làm bản có hiệu lực mà không kiểm tra |

Định danh item, test hoặc session từ hệ thống đánh giá cần có ánh xạ sang các đối tượng nội bộ. Không mặc định một định danh trong gói QTI đồng nghĩa với khóa toàn cục cho toàn trường hoặc với một lần thi theo quy chế.

### 5.2. Chuỗi truy vết đề xuất

```text
Cơ sở đào tạo + khóa + chương trình áp dụng
        |
Kỳ học -> Lớp học phần -> Lần đăng ký của người học
                              |
                    Đợt thi -> Lần thi
                              |
                Nội dung thực giao + phiên bản chấm
                              |
                    Các phiên bản kết quả
                              |
              Phê duyệt -> Điểm học phần chính thức
```

Đây là sơ đồ khái niệm của bài học, không phải cấu trúc XML QTI. Trong thực tế, đợt thi có thể phục vụ nhiều lớp, và một lần đăng ký có thể có nhiều lần đánh giá thành phần.

Một hồ sơ ánh xạ nên đủ để trả lời:

- Cơ sở nào phát hành và cơ sở nào tiếp nhận?
- Người học được nhận diện bằng khóa nào trong từng hệ thống? Ai xử lý trường hợp không khớp?
- Kết quả thuộc lớp, kỳ, lần đăng ký và thành phần điểm nào?
- Lần thi có được phép và có nằm trong danh sách đủ điều kiện không?
- Đề, câu hỏi thực giao và quy tắc chấm nào đã được sử dụng?
- Kết quả đang chờ chấm, chờ duyệt, có hiệu lực, bị thay thế hay bị hủy?

Không đưa các mã nội bộ vào một ví dụ XML rồi gọi chúng là trường chuẩn QTI nếu chưa có ánh xạ kỹ thuật được xác nhận.

## 6. Sản phẩm mẫu: từ đề thi đến điểm học phần

### 6.1. Dữ kiện học tập

Toàn bộ tên cơ sở, mã và chính sách dưới đây là **giả định phục vụ bài học**, không phải quy chế áp dụng chung.

| Đối tượng | Dữ kiện |
|---|---|
| Cơ sở đào tạo | Đại học An Hòa, mã AH |
| Khóa và chương trình | K2025, chương trình CNTT-K25-v2 |
| Học phần | DB201, 3 tín chỉ; yêu cầu đã đạt DB101 theo chương trình trên |
| Kỳ và lớp hiện tại | HK2026-1, lớp DB201-A |
| Người học | SV017, đã đạt DB101 và có kết quả được công nhận trong chương trình áp dụng |
| Lịch sử | Đăng ký DG01 tại HK2025-2 có kết quả không đạt; DG02 là lần đăng ký học lại tại HK2026-1 |
| Trạng thái DG02 | Đã xác nhận vào DB201-A sau khi được cấp suất từ danh sách chờ; không còn chỉ ở trạng thái chờ |
| Chính sách đánh giá | AH-DG-2026.1 áp dụng cho DB201 và DG02 |
| Công thức giả định | Điểm học phần = 40% điểm quá trình + 60% điểm cuối kỳ; thang 10, làm tròn một chữ số thập phân ở kết quả cuối |
| Điều kiện đạt giả định | Điểm học phần từ 5,0 và điểm cuối kỳ từ 5,0; không dùng điểm thành phần của DG01 cho DG02 |
| Đề cuối kỳ | DB201-FINAL-E01, phiên bản nội dung 2; 6 câu trắc nghiệm, mỗi câu tối đa 1 điểm, và 1 câu tự luận tối đa 4 điểm |
| Lần thi | TH01 thuộc DG02; điểm quá trình của DG02 là 6,0 |

Trước khi cấp quyền thi, hệ thống đào tạo đã kiểm tra điều kiện theo CNTT-K25-v2, trạng thái đăng ký, trùng lịch và danh sách đủ điều kiện theo chính sách tổ chức thi của AH. QTI không thay thế các kiểm tra này.

Việc cấp suất cuối hoặc đưa người học từ danh sách chờ sang danh sách chính thức phải hoàn tất trong quy trình đăng ký. Không tạo đăng ký chính thức chỉ vì nhận được một bài thi hoặc kết quả của người đang chờ. Nếu hai người tranh suất cuối, kết quả xử lý đăng ký phải có thẩm quyền quyết định; hệ thống thi không tự chọn người trúng suất.

### 6.2. Chấm chưa đủ không được hiểu là điểm cuối cùng

SV017 trả lời đúng 4 trong 6 câu trắc nghiệm. Hệ thống đã ghi nhận 4 điểm ở phần này, nhưng câu tự luận chưa được chấm.

- Có thể ghi nhận kết quả từng phần và tình trạng còn chờ chấm theo hợp đồng trao đổi.
- Chưa được diễn giải tổng điểm cuối kỳ là 4,0/10 chỉ bằng cách coi phần tự luận thiếu điểm là 0.
- Cũng không được quy đổi 4/6 thành điểm cuối kỳ của toàn đề: phép chia này chỉ phản ánh phần trắc nghiệm đã chấm.

Khi tự luận được chấm 2,0/4, tổng cuối kỳ là:

```text
4,0 + 2,0 = 6,0/10
Điểm học phần DG02 = 0,4 × 6,0 + 0,6 × 6,0 = 6,0
```

Kết quả đạt cả hai điều kiện giả định, nhưng chỉ được đưa vào hồ sơ chính thức sau bước phê duyệt theo AH-DG-2026.1. Không sửa DG01 thành đạt vì người học đã đạt DG02.

### 6.3. Phúc khảo tạo phiên bản kết quả, không tạo lần thi

Sau phúc khảo, điểm tự luận được người có thẩm quyền duyệt thành 2,5/4:

```text
Điểm cuối kỳ mới = 4,0 + 2,5 = 6,5/10
Điểm học phần mới = 0,4 × 6,0 + 0,6 × 6,5 = 6,3
```

Cần lưu bản kết quả trước phúc khảo, bản sau phúc khảo, quyết định điều chỉnh và quan hệ thay thế. Cả hai bản vẫn thuộc **TH01 của DG02**. Gửi lại bản 6,5 do lỗi truyền không tạo TH02 và không tạo DG03.

Nếu AH cho phép thi lại trong cùng lần đăng ký, một TH02 chỉ được lập khi có căn cứ cho phép theo đúng phiên bản chính sách. Quy tắc lấy điểm TH01 hay TH02 phải được xác định riêng, không suy từ thứ tự nhận gói kết quả.

### 6.4. Công nhận tín chỉ là bước quyết định riêng

Nếu một cơ sở khác nhận kết quả của SV017, họ có thể dùng minh chứng đánh giá để xem xét. Tuy nhiên, họ phải đối chiếu học phần đích, số tín chỉ, chuẩn đầu ra, chương trình của khóa nhận và chính sách công nhận của chính cơ sở đó. Việc đọc được kết quả QTI không đồng nghĩa đã công nhận 3 tín chỉ DB201.

### 6.5. Phiếu đầu ra hoàn chỉnh từ tiếp nhận đến cập nhật

Phiếu kiểm soát **AH-QTI-017-01** dưới đây dùng đúng dữ kiện mục 6.1–6.4. Bổ sung giả định để kiểm chứng đầu-cuối: nguồn đánh giá đã được AH chấp thuận, gói đề đã qua nghiệm thu đủ nội dung, và từng lần cập nhật cuối cùng đều có phê duyệt của người được phân công theo AH-DG-2026.1. Mã P0, R1, R2 là nhãn hồ sơ của bài, **không phải tên biến hoặc mã trạng thái chuẩn QTI**.

| Thành phần hồ sơ | Đầu ra có thể kiểm chứng |
|---|---|
| Phạm vi cố định | AH; SV017; K2025; CNTT-K25-v2; DB201; HK2026-1; DB201-A; DG02; TH01 |
| Nội dung dùng để chấm | DB201-FINAL-E01 phiên bản 2, đúng 6 câu trắc nghiệm tối đa 6 điểm + 1 tự luận tối đa 4 điểm; giữ bản thực giao và tài nguyên |
| Quy tắc điểm | AH-DG-2026.1; quá trình DG02 = 6,0; 40% quá trình + 60% cuối kỳ, làm tròn cuối cùng 1 chữ số; cuối kỳ và học phần đều phải từ 5,0 |
| P0: nhận báo cáo chưa chấm đủ | Trắc nghiệm 4,0/6; tự luận chưa có điểm; ghi nhận phần đã có và mở việc chờ chấm, không công bố điểm cuối kỳ hoặc tính điểm học phần từ 4,0 |
| R1: nhận đủ và được duyệt | Tự luận 2,0/4; cuối kỳ 6,0/10; điểm học phần 6,0, đạt theo điều kiện giả định; lưu căn cứ duyệt và phiên bản nguồn |
| R2: điều chỉnh sau phúc khảo được duyệt | Tự luận 2,5/4; cuối kỳ 6,5/10; học phần 6,3; cùng TH01/DG02, R2 thay R1 trong phạm vi được duyệt |
| Bản hiện hành và lịch sử | Sau R2, bản hiện hành DG02 là 6,3; giữ P0, R1, căn cứ phúc khảo và quan hệ thay thế; DG01 vẫn không đạt |
| Kiểm soát nhận lặp | Nhận lại R2 không tạo thêm dòng điểm, lần thi hoặc lần đăng ký; nhận R1 muộn không hạ bản hiện hành về 6,0 |
| Bàn giao và quyền xem | Bộ phận đào tạo nhận kết quả cùng phạm vi, thang điểm, trạng thái hoàn tất và căn cứ; người học chỉ nhận phần được phép công bố của mình, không tải đáp án đang hạn chế |
| Điểm đóng đối soát | Số báo cáo tiếp nhận, chờ, từ chối và đã xử lý khớp sổ tiếp nhận; mỗi phần đang chờ có lý do và người xử lý, không xóa khỏi thống kê |

**Ba lựa chọn thiết kế và lý do:**

1. **Tách hoàn tất chấm khỏi tổng số đã có.** P0 có số 4,0 nhưng thiếu phần tự luận, nên chưa phải điểm 4,0/10. Lưu tình trạng từng phần bảo toàn ý nghĩa đánh giá và tránh biến thiếu dữ liệu thành không đạt.
2. **Gắn phiên bản với khóa hồ sơ đầy đủ.** DG01 và DG02 cùng DB201 nhưng khác lần đăng ký; R1 và R2 lại cùng TH01. Phân biệt hai quan hệ này mới xử lý được học lại mà không tạo lần thi giả khi phúc khảo.
3. **Tách tiếp nhận, phê duyệt và công bố.** Dữ liệu hợp lệ để tiếp nhận không tự có hiệu lực học vụ. Mỗi bước dùng căn cứ riêng; vì thế một lần truyền thành công không được bỏ qua người duyệt hoặc quyền xem đáp án.

**Nhánh ngoại lệ.** Nếu mất câu tự luận khi nhập, hồ sơ kiểm tra đề chưa đạt và không được dùng đề thiếu cho TH01; sửa lỗi tích hợp hoặc phê duyệt phương án giữ nguyên mục tiêu đánh giá trước khi tổ chức thi. Nếu nhận R2 cùng nhãn nguồn/phiên bản nhưng điểm khác 6,5, giữ bản đã duyệt làm hiện hành và mở hồ sơ xung đột, không chọn bản đến sau. Nếu không xác định được TH01 thuộc DG02, giữ chờ ánh xạ và yêu cầu người có trách nhiệm xác minh; không gắn vào DG01 hoặc tạo DG03 để làm sạch hàng chờ.

## 7. Hợp đồng trao đổi phải bảo toàn điều gì?

Các nhóm yêu cầu dưới đây là đề xuất cho dự án đào tạo, cần được chuyển thành hồ sơ tích hợp cụ thể. Không yêu cầu mọi dữ liệu quản trị phải nằm trong cùng một gói QTI; có thể cần bảng ánh xạ hoặc kênh trao đổi được kiểm soát riêng.

### 7.1. Khi chuyển câu hỏi và đề

| Nội dung kiểm soát | Câu hỏi nghiệm thu |
|---|---|
| Định danh và phiên bản | Có phân biệt sửa lỗi cùng bản nháp với phát hành phiên bản dùng cho kỳ thi mới không? |
| Cấu trúc đề | Đủ các phần và đúng quan hệ giữa phần với câu hỏi không? |
| Nội dung thực giao | Với đề chọn câu, có truy vết đúng tập câu và biến thể SV017 đã nhận không? |
| Ngữ nghĩa trả lời | Số lựa chọn, kiểu trả lời và quy tắc bỏ trống có bị đổi không? |
| Ngữ nghĩa chấm | Đáp án, điểm từng phần, điểm tối đa và cách tổng hợp có giữ nguyên không? |
| Tài nguyên | Hình, âm thanh, công thức và liên kết nội bộ có hoạt động trong môi trường đích không? |
| Khả năng tiếp cận | Nội dung thay thế và cách thao tác cần thiết có được kiểm chứng với nhóm sử dụng dự kiến không? |
| Phản hồi và đáp án | Người học có bị thấy đáp án hoặc lời giải trước thời điểm được phép không? |

Trong ví dụ, nếu hệ thống đích không hỗ trợ chấm tự luận, phương án có thể là tiếp nhận bài trả lời rồi chấm ở một quy trình đã duyệt. Không được âm thầm bỏ câu tự luận hoặc đổi đề từ thang 10 sang thang 6.

### 7.2. Khi nhận báo cáo kết quả

Tối thiểu phải thống nhất:

1. **Khóa đối chiếu:** nguồn phát hành, người học, lần thi, đề thực giao và quan hệ tới DG02.
2. **Ý nghĩa điểm:** điểm thô, điểm tối đa, điểm đã quy đổi hay điểm thành phần; chấm đủ hay chưa đủ.
3. **Phiên bản:** bản ghi mới, bản gửi lại hay bản thay thế sau điều chỉnh.
4. **Hiệu lực:** ai được xác nhận, điều chỉnh, hủy và công bố kết quả.
5. **Thứ tự xử lý:** bản cũ đến muộn không được làm mất bản đã được duyệt mới hơn.
6. **Đối soát:** tổng số báo cáo, số được nhận, số bị giữ và lý do chênh lệch.

Tên như `SCORE` không đủ để xác định điểm đó là điểm cuối kỳ chính thức trên thang 10. Quy tắc ánh xạ phải nói rõ ý nghĩa và miền giá trị, thay vì chỉ nối hai cột có tên gần giống nhau.

## 8. Luồng tiếp nhận và xử lý ngoại lệ

Một luồng nghiệp vụ đề xuất:

```mermaid
flowchart TD
    A["Nhận gói đề hoặc báo cáo kết quả"] --> B["Xác nhận nguồn, quyền và phạm vi trao đổi"]
    B --> C{"Cấu trúc và khả năng hỗ trợ đúng thỏa thuận?"}
    C -->|Chưa đúng| D["Giữ lỗi, khắc phục hoặc chọn phương án được duyệt"]
    D --> B
    C -->|Đúng| E{"Đây là nội dung đề hay báo cáo kết quả?"}
    E -->|Nội dung đề| F["Đối chiếu nội dung, cách chấm và tài nguyên"]
    F --> G["Duyệt đúng bản đề dùng cho đợt thi"]
    E -->|Kết quả| H["Ánh xạ người học, lần đăng ký và lần thi"]
    H --> I{"Đủ căn cứ, chấm hoàn tất và phiên bản không xung đột?"}
    I -->|Chưa đủ| J["Giữ chờ, giao chủ xử lý và lưu lý do"]
    J -->|Có bằng chứng bổ sung| H
    I -->|Đã đủ| K["Phân biệt bản mới, gửi lặp và bản thay thế"]
    K --> L["Phê duyệt và tính điểm theo chính sách của cơ sở"]
    L --> M["Cập nhật bản có hiệu lực, giữ lịch sử"]
    G --> N["Đối soát, phân quyền công bố và lưu vết"]
    M --> N
```

**Giữ chờ** khác với **từ chối** và khác với **đã nhập điểm chính thức**. Mỗi trạng thái phải có người chịu trách nhiệm và điều kiện xử lý tiếp.

| Ngoại lệ | Xử lý nghiệp vụ đề xuất |
|---|---|
| Không tìm thấy DG02 | Giữ chờ đối chiếu; không gắn đại vào đăng ký mới nhất của SV017 |
| Người học chỉ có trong danh sách chờ | Kiểm tra hồ sơ đủ điều kiện; không tự cấp suất hoặc hợp thức hóa đăng ký |
| Lớp hoặc kỳ không khớp | Chặn cập nhật chính thức, chuyển bộ phận đào tạo xác minh |
| Báo cáo thiếu phần tự luận | Ghi nhận chưa hoàn tất, không quy thiếu thành 0 |
| Cùng khóa nghiệp vụ và cùng phiên bản được gửi lại | Xử lý lặp an toàn, không tạo thêm lần thi hoặc cộng điểm hai lần |
| Cùng khóa và cùng phiên bản nhưng khác điểm | Giữ chờ xung đột; không tự chọn bản đến sau |
| Bản trước phúc khảo đến sau bản đã duyệt | Lưu dấu vết nhận, không hạ điểm có hiệu lực về bản cũ |
| Điểm vượt điểm tối đa đã thỏa thuận | Cách ly để kiểm tra thang điểm hoặc ánh xạ, không tự cắt về mức tối đa |
| Item đã sửa sau khi TH01 diễn ra | Giữ được bản thực giao và căn cứ chấm TH01; không hồi tố bằng nội dung mới nếu chưa có quyết định |

Các trạng thái và cách xử lý trong bảng là thiết kế nghiệp vụ gợi ý, không phải một bộ mã trạng thái chuẩn QTI.

## 9. Bảo mật đề và quyền truy cập kết quả

Đề, đáp án và kết quả có các nhu cầu truy cập khác nhau. Trong dự án, cần tách ít nhất:

- Người biên soạn nội dung và người duyệt phát hành đề.
- Người quản lý nhập/xuất và người có quyền sử dụng đề trong đợt thi.
- Người chấm, người duyệt điều chỉnh và người công bố kết quả.
- Người học được xem kết quả của mình với người được xem thống kê hoặc bài làm của nhiều người.

Không đưa gói có đáp án vào khu vực tài nguyên mà toàn bộ người học được tải. Không dùng dữ liệu thật của sinh viên trong bộ mẫu thử liên thông nếu không cần thiết; bộ mẫu nên dùng định danh giả và nội dung được phép chia sẻ.

Khả năng biểu diễn dữ liệu không tự quyết định thời hạn lưu, quyền chia sẻ, cách xác thực nguồn hay thời điểm mở đáp án. Những nội dung này phải được cơ sở đào tạo đưa vào quy trình vận hành và thỏa thuận trao đổi. Bài này không thay thế việc xác định các nghĩa vụ pháp lý áp dụng cho từng cơ sở.

## 10. Nghiệm thu: nhập thành công chưa đủ

1EdTech có tài liệu về conformance, certification và các mức/phạm vi khả năng của ứng dụng. Vì vậy, cần kiểm tra phạm vi được công bố của từng sản phẩm thay vì chỉ nhìn nhãn hỗ trợ QTI. [QTI 3 Conformance and Certification](https://www.imsglobal.org/spec/qti/v3p0/conf).

Từ góc độ nghiệp vụ, nên nghiệm thu theo ba tầng riêng:

| Tầng | Minh chứng cần có | Chưa chứng minh được điều gì? |
|---|---|---|
| Đúng cấu trúc | Tệp vượt các kiểm tra theo tài liệu, phiên bản đã chọn | Chưa chứng minh đề hiển thị và chấm đúng |
| Bảo toàn ý nghĩa đánh giá | Câu hỏi mẫu hiển thị, nhận đáp án và chấm ra kết quả mong đợi | Chưa chứng minh kết quả gắn đúng hồ sơ đào tạo |
| Đúng nghiệp vụ học vụ | Đối chiếu đúng DG02, TH01, chính sách và phê duyệt | Không thay thế việc đánh giá toàn bộ quy trình đào tạo khác |

Bộ tiêu chí cho tình huống An Hòa:

- Nhập đề có đủ 6 câu trắc nghiệm và 1 câu tự luận; tổng điểm tối đa là 10.
- Không tự chuyển câu chưa chấm thành câu 0 điểm đã chấm.
- Sau khi tự luận được chấm 2,0, tổng cuối kỳ là 6,0 và điểm học phần DG02 là 6,0 theo AH-DG-2026.1.
- Sau phúc khảo tự luận 2,5, tổng cuối kỳ là 6,5 và điểm học phần là 6,3; lịch sử trước điều chỉnh vẫn truy vết được.
- Gửi lặp báo cáo không tạo thêm TH02, DG03 hoặc một dòng điểm được tính hai lần.
- Bản kết quả cũ đến muộn không ghi đè bản sau phúc khảo đã được duyệt.
- DG01 giữ lịch sử không đạt; kết quả mới không bị gắn nhầm vào lần đăng ký đó.
- Người chỉ có trong danh sách chờ không được tự động coi là đã đăng ký hợp lệ.
- Không công nhận tín chỉ ở cơ sở khác chỉ vì nhận được báo cáo kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chấp nhận đề vì phần mềm báo nhập thành công | Đủ cấu trúc tệp nhưng mất câu tự luận, tài nguyên hoặc quy tắc cho điểm; đánh giá không còn cùng ý nghĩa | Đối chiếu ma trận câu, điểm tối đa, cách trả lời và kết quả chấm mẫu với đề nguồn; chặn phát hành phần chưa đạt |
| Tự gán 0 cho tự luận chưa chấm hoặc quy 4/6 thành điểm toàn đề | Thiếu dữ liệu bị biến thành kết quả chính thức hoặc đổi sai mẫu số | Lưu tình trạng chấm theo phần; chỉ tổng hợp thang 10 khi đủ căn cứ theo hợp đồng và có phê duyệt |
| Cập nhật bằng mã người học + mã học phần | DG01/DG02 hoặc hai lần thi bị trộn, điểm của lần học lại ghi vào đăng ký cũ | Ánh xạ thêm cơ sở, kỳ, lớp, lần đăng ký và lần thi; hồ sơ thiếu ánh xạ phải chờ xác minh |
| Coi phúc khảo hoặc gửi lặp là lần thi mới | Tạo lịch sử thi giả, cộng hai lần hoặc ghi đè sai bản đã duyệt | Giữ cùng khóa lần thi, phân biệt mã nhận với phiên bản kết quả và quan hệ thay thế; nhận lặp không sinh kết quả nghiệp vụ mới |
| Chọn kết quả đến sau cùng dù cùng phiên bản khác điểm | Không có căn cứ chọn nguồn đúng; thông báo lặp có thể hạ kết quả hiện hành | So khóa, phiên bản và nội dung; bản giống nhau xử lý lặp, bản xung đột giữ chờ người có thẩm quyền kết luận |
| Thấy tên SCORE thì mặc định là điểm học phần thang 10 | Điểm item, điểm thô hoặc điểm thành phần bị dùng sai ý nghĩa và thang đo | Hồ sơ ánh xạ ghi rõ cấp kết quả, trạng thái chấm, điểm tối đa và cách quy đổi; chạy ca có điểm từng phần và chưa chấm đủ |
| Cho người chờ suất dự thi hoặc tự công nhận tín chỉ khi nhận báo cáo | Khả năng vận chuyển dữ liệu bị nhầm với quyền học vụ; vượt quy trình đăng ký hoặc công nhận của cơ sở | Kiểm tra đăng ký, quyền thi và quyết định công nhận ở các cổng nghiệp vụ riêng; không tạo quyết định chỉ để tiếp nhận thành công |

## Bài thực hành

Mỗi bài là một hồ sơ hoặc bộ kiểm thử độc lập. Chỉ Bài 2 dùng tình huống An Hòa ở mục 6; không dùng chính sách hay số điểm của bài này cho bài khác.

### Bài 1. Tính điểm từ một báo cáo đã chấm hoàn tất

Ca độc lập tại An Bình: SV101 thuộc CT-CNTT-K26-v1, lớp NET101-A của HK2027-1, lần đăng ký DK101 và lần thi TH101 đã được xác minh đủ điều kiện. Chính sách AB-DG-v1 quy định 30% quá trình + 70% cuối kỳ; cuối kỳ từ 5,0 và học phần từ 5,0; làm tròn một chữ số thập phân ở cuối phép tính, đúng nửa đơn vị làm tròn lên. Điểm quá trình là 8,0. Đề NET-F1 có bốn câu trắc nghiệm mỗi câu tối đa 1,5 điểm và một tự luận tối đa 4 điểm. SV101 đúng hai câu trắc nghiệm, tự luận được duyệt 2,5; mọi phần đã chấm đủ. Báo cáo nguồn được xác minh và người có thẩm quyền đã duyệt dùng kết quả cho DK101.

Hãy lập đầu ra gồm tổng cuối kỳ, điểm học phần trước/sau làm tròn, kết quả hai điều kiện và khóa hồ sơ cần ghi. Nêu rõ vì sao tổng điểm trắc nghiệm không được coi là điểm cuối kỳ.

### Bài 2. Năm yêu cầu đối chiếu tại An Hòa

Dùng nguyên dữ kiện của An Hòa ở mục 6, không bổ sung một chính sách khác:

1. Hệ thống đích chỉ nhập được 6 câu trắc nghiệm và thông báo “nhập thành công”. Có thể duyệt đề này cho TH01 không? Cần kiểm tra sai khác nào?
2. Một báo cáo của SV017 có 4 điểm trắc nghiệm, chưa có điểm tự luận. Có được tính điểm học phần từ 4,0/10 không?
3. Sau khi bản phúc khảo có hiệu lực, hệ thống nhận lại bản kết quả trước phúc khảo. Điểm học phần có trở về 6,0 không?
4. Bộ phận tích hợp muốn dùng cặp “mã người học + mã học phần” làm khóa cập nhật. Dữ kiện nào trong tình huống cho thấy khóa đó chưa đủ?
5. Một cơ sở khác nhận được kết quả cuối kỳ 6,5/10. Họ còn thiếu căn cứ nào để công nhận 3 tín chỉ?

### Bài 3. Đến muộn, gửi lặp và xung đột là ba tình huống khác nhau

Ca độc lập tại An Bình: SV202, CT-CNTT-K26-v1, HK2027-1, lớp WEB201-B, đăng ký DK202 và lần thi TH202 đã có kết quả cuối kỳ **R2 = 7,0/10**, chấm hoàn tất và được duyệt thay R1 = 6,0/10. Hợp đồng AB-RR-v2 xác định khóa nguồn + người học + DK202 + TH202 + đề WEB-F2 phiên bản 1; phiên bản giống nhau phải có nội dung nghiệp vụ giống nhau. R2 là bản có hiệu lực; không có quyết định thay thế khác.

Bốn tin tiếp theo độc lập với nhau: (a) bản R2 giống hệt được gửi lại; (b) R1 đến muộn; (c) tin mang cùng R2 nhưng điểm 8,0; (d) một tin 7,0 không có ánh xạ TH202, chỉ biết SV202 và WEB201. Lập bảng cho từng tin: nhận diện, hành động cập nhật hay giữ chờ, bản hiện hành và dấu vết cần giữ. Không suy điểm quá trình hoặc điểm học phần vì đề không cung cấp chúng.

### Bài 4. Thiết kế bộ nghiệm thu chuyển đề và nhận kết quả

Ca độc lập tại trường Đông Hải: DH-AS-v1 quy định đề DB-F04 phiên bản 3 có sáu câu một lựa chọn, tổng tối đa 6 điểm, và một tự luận tối đa 4 điểm; giữ nguyên thang 10. Hệ thống đích chỉ chấm tự động trắc nghiệm nhưng cho nhập và hiển thị đủ tự luận; phương án chấm người đã được người có thẩm quyền chấp thuận. DG404/TH404 của SV404 đã có ánh xạ hợp lệ, không có điểm cuối kỳ trước lượt kiểm tra. Ba câu trắc nghiệm đúng cho 3,0 điểm; tự luận chưa chấm. Theo DH-AS-v1, chưa đủ thành phần thì không lập kết quả cuối kỳ hoàn tất. Người học chỉ được xem kết quả đã công bố, không được nhận đáp án hạn chế.

Yêu cầu: viết ít nhất bốn tiêu chí Given–When–Then, lần lượt phủ bảo toàn cấu trúc đề/điểm tối đa, trạng thái chờ tự luận, nhận đủ điểm tự luận 3,0 rồi phê duyệt, và gửi lại đúng báo cáo đã xử lý. Thêm một tiêu chí quyền truy cập; nêu hồ sơ đối soát tối thiểu để người nhận phân biệt dữ liệu QTI với quyết định học vụ. Không viết XML tự chế rồi gọi là gói chuẩn.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Trắc nghiệm = 2 × 1,5 = 3,0; cuối kỳ = 3,0 + 2,5 = **5,5/10**. Điểm học phần trước làm tròn = 0,3 × 8,0 + 0,7 × 5,5 = **6,25**, làm tròn theo AB-DG-v1 thành **6,3**. Cả cuối kỳ và học phần đều đạt ngưỡng 5,0. Ghi bản kết quả gắn An Bình/SV101/CT-CNTT-K26-v1/HK2027-1/NET101-A/DK101/TH101, NET-F1 và phiên bản chấm cùng căn cứ duyệt. Số 3,0 chỉ là phần trắc nghiệm tối đa 6 điểm, không bao gồm tự luận nên không thể dùng thay 5,5.

**Bài 2.** Đối chiếu năm yêu cầu của tình huống An Hòa:

1. Không duyệt chỉ dựa vào thông báo nhập thành công. Đề đã mất câu tự luận tối đa 4 điểm, nên thay đổi nội dung và thang điểm. Phải khắc phục hoặc có phương án được phê duyệt, không âm thầm dùng đề thiếu.
2. Không. Câu tự luận đang chờ chấm, không có căn cứ coi là 0; điểm cuối kỳ toàn đề chưa hoàn tất.
3. Không. Bản cũ được nhận lại là vấn đề thứ tự và phiên bản, không phải quyết định thay thế kết quả đang có hiệu lực. Điểm học phần vẫn là 6,3 theo bản đã duyệt.
4. SV017 có DG01 và DG02 cho cùng DB201; một đăng ký còn có thể có nhiều lần thi và nhiều phiên bản kết quả. Cần đối chiếu cơ sở, kỳ, lớp, lần đăng ký, lần thi và phiên bản theo mô hình đã thống nhất.
5. Cần chương trình áp dụng của người học tại cơ sở nhận, đối chiếu tương đương, chính sách công nhận và quyết định có thẩm quyền; báo cáo điểm không tự tạo quyết định này.

**Bài 3.**

| Tin | Nhận diện và xử lý | Kết quả hiện hành và dấu vết |
|---|---|---|
| (a) R2 giống hệt | Gửi lặp đúng khóa/phiên bản; đối soát lần nhận, không tạo kết quả mới | Giữ R2 = 7,0; lưu biên nhận xử lý lặp, không tạo TH203 |
| (b) R1 muộn | Bản lịch sử đã bị R2 thay theo quyết định đã có | Giữ R2 = 7,0; ghi nhận R1 đến muộn, không hạ xuống 6,0 |
| (c) R2 mang 8,0 | Cùng phiên bản nhưng khác nội dung; mở hồ sơ xung đột để xác minh nguồn và thẩm quyền | Giữ bản R2 = 7,0 đã duyệt trong khi giải quyết; lưu hai nội dung cùng lý do giữ, không tự dùng 8,0 |
| (d) Thiếu ánh xạ lần thi | Chưa đủ khóa nghiệp vụ để gắn báo cáo; chuyển chủ xử lý ánh xạ | Không ghi đè TH202 hoặc chọn đăng ký mới nhất; giữ R2 = 7,0 cùng dấu vết thiếu căn cứ |

Các trạng thái trên là hợp đồng giả định AB-RR-v2, không phải bộ mã bắt buộc của QTI. Không tính điểm học phần từ 7,0 khi chưa biết công thức và điểm thành phần.

**Bài 4.** Năm tiêu chí mẫu:

1. **Given** đề nguồn DB-F04 phiên bản 3 đã được duyệt, **When** nhập và kiểm tra đề đích, **Then** đủ sáu câu một lựa chọn và một tự luận, tổng tối đa 10, tài nguyên và cách trả lời giữ nguyên; thiếu tự luận phải chặn phát hành.
2. **Given** nhận đúng DG404/TH404 với trắc nghiệm 3,0 và tự luận chưa chấm, **When** tiếp nhận, **Then** lưu phần đã có và việc chờ chấm người; chưa có kết quả cuối kỳ hoàn tất, không gán tự luận 0.
3. **Given** tự luận được chấm 3,0 và nguồn đã đủ căn cứ, **When** người có thẩm quyền phê duyệt, **Then** kết quả cuối kỳ là **6,0/10**, đúng DG404/TH404; giữ bản trước còn chờ và căn cứ duyệt. Không tự tính điểm học phần vì DH-AS-v1 trong đề chưa cho công thức thành phần.
4. **Given** bản 6,0 đã được xử lý, **When** nhận lại đúng khóa/phiên bản/nội dung, **Then** vẫn một kết quả có hiệu lực, không thêm lần thi hay đăng ký; sổ nhận có dấu vết lần gửi lặp.
5. **Given** người học mở kết quả của mình, **When** hệ thống kiểm quyền công bố, **Then** chỉ thấy kết quả được phép, không tải đáp án hoặc kết quả của người khác.

Hồ sơ tối thiểu giữ nguồn/phiên bản tài liệu QTI đã thỏa thuận, bản đề thực giao, ánh xạ SV404–DG404–TH404, tình trạng từng phần, phiên bản kết quả, căn cứ phê duyệt/công bố và đối soát số báo cáo. Một số dữ kiện thuộc quy trình hoặc bảng ánh xạ riêng, không được gán nhãn trường QTI nếu chưa có thiết kế kỹ thuật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một sản phẩm nhập được câu hỏi QTI chưa chắc nhận được báo cáo kết quả cùng phạm vi?
2. Tại sao phải ghi riêng trạng thái phát hành của tài liệu Results Reporting đã chọn thay vì dùng một nhãn “QTI 3” chung?
3. Một số SCORE = 4,0 còn thiếu những ngữ nghĩa nào trước khi được dùng tính điểm học phần?
4. Vì sao phúc khảo và thi lại không thể được phân biệt chỉ bằng thứ tự tin đến?
5. QTI có thay cơ sở quyết định tiên quyết, tranh suất cuối hoặc công nhận tín chỉ không? Vì sao?
6. Khi đề nguồn đổi sau một kỳ thi, vì sao vẫn phải giữ bản nội dung thực giao cho lần thi cũ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nhập nội dung và nhận báo cáo kết quả là các khả năng trao đổi khác nhau, có tài liệu và phạm vi hỗ trợ riêng. Cần chốt vai trò, phiên bản, kiểu nội dung và phép kiểm cho cả hai chiều thay vì suy từ một thao tác thành công.
2. Các tài liệu trong họ chuẩn không nhất thiết cùng trạng thái hoặc mốc ban hành. Ghi riêng tài liệu đã chấp thuận giúp bên mua và bên triển khai biết chính xác cam kết đang được nghiệm thu; không tuyên bố một phần dự thảo là phần đã hoàn tất chung.
3. Cần biết đó là điểm item, phần hay toàn đề, thang tối đa, đã chấm đủ chưa, thuộc người/đăng ký/lần thi nào, phiên bản và căn cứ duyệt. Cùng số 4,0 có thể là điểm từng phần hoặc kết quả đầy đủ với ý nghĩa khác nhau.
4. Phúc khảo là điều chỉnh kết quả gắn với căn cứ của một lần thi; thi lại cần hồ sơ lần thi được cho phép riêng. Tin gửi lại hay đến muộn chỉ là hiện tượng truyền, không tạo thẩm quyền hoặc định danh nghiệp vụ mới.
5. Không. Chuẩn giúp biểu diễn và trao đổi bằng chứng đánh giá, còn điều kiện đăng ký, cấp suất và quyết định công nhận phụ thuộc chương trình của khóa, chính sách và thẩm quyền của cơ sở. Thiếu cổng kiểm soát này có thể làm người chỉ đang chờ thành người đăng ký giả.
6. Bản hiện tại của ngân hàng không mô tả chắc chắn nội dung đã dùng ở lần thi cũ. Giữ bản thực giao, cách chấm và lịch sử điều chỉnh mới tái dựng được kết quả và xử lý phản ánh mà không áp dụng nội dung mới ngược thời gian.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác định tài liệu QTI, phiên bản, trạng thái phát hành và vai trò xuất/nhập của từng bên.
- [ ] Phạm vi hỗ trợ câu hỏi, đề và báo cáo kết quả được kiểm riêng, có phương án được duyệt cho phần chưa hỗ trợ.
- [ ] Đề sau nhập giữ đủ câu, tài nguyên, ngữ nghĩa trả lời, chấm điểm và điểm tối đa; lỗi không bị che bằng nhãn nhập thành công.
- [ ] Mỗi lần thi truy về đúng nội dung thực giao và phiên bản chấm, không tự dùng bản ngân hàng mới nhất.
- [ ] Ánh xạ nguồn, người học, chương trình, kỳ, lớp, lần đăng ký và lần thi đã đủ căn cứ trước cập nhật.
- [ ] Chưa chấm đủ được giữ đúng trạng thái và chủ xử lý; không gán 0 hoặc đổi mẫu số để tạo điểm cuối cùng.
- [ ] Điểm thô, điểm tối đa, điểm thành phần và điểm học phần có ngữ nghĩa cùng quy tắc quy đổi rõ ràng.
- [ ] Gửi lặp, bản cũ đến muộn và cùng phiên bản khác nội dung có ba cách xử lý được kiểm chứng.
- [ ] Bản sau phúc khảo có căn cứ, quan hệ thay thế và lịch sử; không tạo lần thi hoặc lần đăng ký giả.
- [ ] Đăng ký, quyền thi và công nhận tín chỉ có cổng kiểm soát riêng; đọc được báo cáo không tự tạo quyết định.
- [ ] Quyền dùng đề, xem đáp án và công bố kết quả đúng phạm vi, không đưa minh chứng nhạy cảm vào bộ mẫu chung.
- [ ] Sổ tiếp nhận đối soát đủ báo cáo đã xử lý, đang chờ và từ chối; mọi phần còn mở có lý do và người phụ trách.

## 12. Kết luận

QTI là điểm tham chiếu hữu ích để trao đổi câu hỏi, cấu trúc đề và kết quả đánh giá. Giá trị của liên thông nằm ở việc giữ đúng ý nghĩa nội dung và kết quả, không chỉ ở khả năng mở tệp.

Trong hệ thống đào tạo, luôn đặt kết quả vào đúng chuỗi **chương trình của khóa → kỳ học → lớp học phần → lần đăng ký → lần thi → phiên bản kết quả → quyết định học vụ**. Chuẩn trao đổi giúp vận chuyển và diễn giải dữ liệu; cơ sở đào tạo cùng phiên bản chính sách cụ thể mới quyết định dữ liệu đó có hiệu lực như thế nào.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để chốt phạm vi và thiết kế phép đối chiếu, không biến hồ sơ AH-QTI-017-01 hoặc chính sách giả định thành trường chuẩn. Khi triển khai, phải đối chiếu tài liệu, phạm vi hỗ trợ và trạng thái phát hành mà hai bên thực sự chấp thuận; bài không khẳng định đường dẫn đang dẫn tới bản mới nhất của toàn bộ họ QTI.

1. **1EdTech, Question & Test Interoperability 3.0 Overview.** Tra phạm vi trao đổi item, test và dữ liệu kết quả để phân biệt liên thông đánh giá với quản lý đăng ký, điểm học phần và quyết định học vụ của cơ sở. [Tổng quan chính thức QTI 3.0](https://www.imsglobal.org/spec/qti/v3p0/oview/).
2. **1EdTech, QTI v3 Best Practices and Implementation Guide, Spec Version 3.0.1, Document Version 2.0.** Tra cấu trúc nội dung, xử lý đáp án, điểm từng phần và khả năng tiếp cận để lập bộ đề mẫu và tiêu chí bảo toàn ý nghĩa sau nhập; không chỉ kiểm tra tệp mở được. [Hướng dẫn triển khai chính thức](https://www.imsglobal.org/spec/qti/v3p0/impl/).
3. **1EdTech, QTI Results Reporting Information Model and XSD Binding v3.0, Version 1.0, Candidate Final Public ngày 01/11/2022.** Tra phạm vi test result/item result, ngữ nghĩa dữ liệu kết quả và biểu diễn trao đổi; chốt riêng việc chấp nhận tài liệu này cùng ánh xạ và thẩm quyền của cơ sở trước nghiệm thu. [Tài liệu báo cáo kết quả chính thức](https://www.imsglobal.org/sites/default/files/spec/qti/v3/rr-bind/index.html).
