# Phạm vi lãnh thổ, cơ sở điều trị và mạng lưới cung cấp dịch vụ

> Một bệnh viện có tên trong danh sách bảo lãnh không làm mọi lần điều trị tại đó trở thành quyền lợi được bảo hiểm. Khi phân tích nghiệp vụ, phải kiểm tra riêng phạm vi lãnh thổ của quyền lợi, tư cách của cơ sở và dịch vụ đã cung cấp, quan hệ mạng lưới tại thời điểm liên quan, cùng điều kiện thanh toán trực tiếp; sau đó mới tính số tiền và xác định người nhận.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách lãnh thổ bảo hiểm, nơi xảy ra sự kiện, nơi cung cấp dịch vụ và địa chỉ cư trú thành các dữ kiện khác nhau.
- Phân biệt cơ sở đáp ứng định nghĩa hợp đồng với cơ sở thuộc mạng lưới và cơ sở đang hỗ trợ bảo lãnh viện phí.
- Mô hình hóa phạm vi mạng lưới theo sản phẩm, địa điểm, loại dịch vụ và thời gian, thay vì một cờ “trong hệ thống”.
- Chọn đúng phiên bản hợp đồng tại ngày sự kiện và đúng lịch sử cơ sở tại ngày cung cấp dịch vụ, không lấy ngày nộp hồ sơ thay thế.
- Đặc tả hồ sơ bổ sung, yêu cầu trùng, thay đổi mạng lưới và nhiều hồ sơ cùng sử dụng một hạn mức mà không trả trùng hoặc trừ lặp.
- Giải thích được sự khác nhau giữa quyền lợi được duyệt, phần được bảo lãnh, khoản đã trả và phần khách hàng còn phải thanh toán.

Bài tập trung vào phân tích nghiệp vụ bảo hiểm, không hướng dẫn lựa chọn phương pháp điều trị. Tên người, cơ sở, mã hợp đồng, mốc thời gian, quy tắc và số tiền trong các ca dưới đây đều là **giả định học tập**, không phải điều khoản của doanh nghiệp được dẫn nguồn.

## 1. Bốn câu hỏi độc lập trước khi tính quyền lợi

Một hồ sơ điều trị thường chứa câu hỏi “bệnh viện này có được bảo hiểm không?”. Câu hỏi quá ngắn đó có thể đang gộp ít nhất bốn quyết định:

| Quyết định | Câu hỏi cần trả lời | Không thể kết luận chỉ từ |
|---|---|---|
| Phạm vi quyền lợi | Sự kiện và dịch vụ này thuộc vùng địa lý, quyền lợi và ngoại lệ nào? | Địa chỉ bệnh viện hoặc thẻ bảo hiểm còn hạn |
| Tư cách cơ sở | Cơ sở và người thực hiện có đáp ứng định nghĩa, giấy phép và điều kiện của hợp đồng cho dịch vụ này không? | Thương hiệu bệnh viện hoặc giấy đăng ký doanh nghiệp |
| Quan hệ mạng lưới | Đúng chi nhánh, đơn vị cung cấp và loại dịch vụ có trong mạng của sản phẩm tại thời điểm cần xét không? | Tên tập đoàn xuất hiện trên website |
| Cách giải quyết tiền | Có thanh toán trực tiếp được không, cho phần nào, với người nhận nào và căn cứ nào? | Có bàn tiếp nhận bảo lãnh hoặc đã cấp số yêu cầu |

Có thể đủ điều kiện quyền lợi nhưng chưa đủ thông tin để bảo lãnh ngay. Cũng có thể bệnh viện là đối tác mạng lưới nhưng một dịch vụ cụ thể không thuộc quyền lợi đã tham gia. Hai trường hợp cần thông báo và hướng xử lý khác nhau.

Ví dụ thực tế về việc tách hai quyết định: hướng dẫn của AIA Việt Nam nêu rằng một số yêu cầu bảo lãnh có thể chưa được chấp thuận vì thiếu thông tin hoặc cần xác minh; điều đó không tự có nghĩa quyền lợi bảo hiểm bị từ chối. Khách hàng có thể nộp hồ sơ yêu cầu giải quyết sau theo hướng dẫn tương ứng. Đây là thông tin về quy trình của AIA, không phải quy tắc chung cho mọi hợp đồng. [Nguồn: Bảo lãnh viện phí AIA](https://www.aia.com.vn/vi/dich-vu/dich-vu-bao-hiem-suc-khoe-aia/bao-lanh-vien-phi.html).

Đầu ra phân tích nên ghi bốn kết luận riêng, chẳng hạn:

```text
Phạm vi quyền lợi: cần xác minh phiên bản cho sự kiện E01
Cơ sở: đã xác minh mã chi nhánh và loại hình dịch vụ
Mạng lưới: có quan hệ nội trú tại ngày cung cấp dịch vụ
Thanh toán trực tiếp: chưa quyết định, đang chờ hồ sơ bổ sung
```

Không chuyển cả bốn thành một trạng thái duy nhất “bệnh viện hợp lệ”.

## 2. Phạm vi lãnh thổ không phải một địa chỉ duy nhất

### 2.1. Đặt đúng tên cho từng loại địa điểm

| Dữ kiện | Ý nghĩa nghiệp vụ | Ví dụ câu hỏi cần làm rõ |
|---|---|---|
| Nơi cư trú | Dữ liệu về nơi người tham gia sinh sống, có thể ảnh hưởng điều kiện tham gia hoặc duy trì | Đổi nơi cư trú có cần thông báo hay đánh giá lại không? |
| Nơi xảy ra sự kiện | Địa điểm gắn với tai nạn, khởi phát hoặc sự kiện được định nghĩa trong quyền lợi | Hợp đồng giới hạn sự kiện xảy ra ở đâu, hay chỉ giới hạn điều trị? |
| Nơi điều trị | Địa điểm dịch vụ thực sự được cung cấp | Dịch vụ thực hiện tại Việt Nam hay nước ngoài? |
| Địa điểm cấp hóa đơn | Nơi đăng ký hoặc xuất chứng từ của đơn vị thu tiền | Có khác cơ sở thực hiện dịch vụ không? |
| Nơi tiếp nhận yêu cầu | Kênh, văn phòng hoặc bộ phận đang xử lý hồ sơ | Có phải dữ kiện quyết định lãnh thổ bảo hiểm không? |
| Nơi nhận thanh toán | Tài khoản, ngân hàng hoặc đơn vị nhận khoản được duyệt | Có căn cứ để trả cho đơn vị này, không chỉ đúng quốc gia không? |

Một người cư trú tại Việt Nam có thể gặp sự kiện tại Thái Lan, được chuyển điều trị sang Singapore và nộp hồ sơ từ Việt Nam. Không được dùng một trường `country` cho cả chuỗi đó.

Danh sách lãnh thổ cần đi cùng **đối tượng mà nó giới hạn**. Phát biểu “bảo hiểm tại Việt Nam” còn thiếu nếu chưa rõ đó là:

- Nơi sự kiện được bảo vệ có thể xảy ra.
- Nơi chi phí điều trị được chấp nhận.
- Nơi cư trú bắt buộc của người tham gia.
- Nơi có dịch vụ bảo lãnh hoặc hỗ trợ.
- Nơi có thể cung cấp một quyền lợi đặc biệt như vận chuyển y tế.

Không tự suy rằng nơi thanh toán hóa đơn quyết định nơi điều trị hoặc rằng đổi quốc gia nhận hồ sơ làm thay đổi lãnh thổ của quyền lợi.

### 2.2. Vùng địa lý là tập điều kiện có phiên bản

Tên “châu Á”, “toàn cầu” hoặc “ngoài Hoa Kỳ” cần được giải nghĩa từ tài liệu đúng phiên bản. Một nhãn tiếp thị có thể chưa thể hiện các vùng loại trừ, mức chi riêng, giới hạn thời gian hoặc điều kiện của từng quyền lợi.

Một bản ghi phạm vi có thể gồm:

| Thành phần | Nội dung cần chốt |
|---|---|
| Quyền lợi và kế hoạch | Phạm vi áp dụng cho quyền lợi nào, gói nào, người nào? |
| Địa điểm được kiểm tra | Nơi sự kiện, nơi điều trị hay một điều kiện kết hợp? |
| Danh sách vùng | Mã quốc gia/vùng và quy tắc bao gồm, loại trừ đã xác nhận |
| Thời gian | Phiên bản, ngày hiệu lực, điều kiện chuyển tiếp hoặc hồi tố |
| Mục đích điều trị | Có phân biệt điều trị dự kiến với tình huống cấp cứu hay không? |
| Ngoại lệ | Loại dịch vụ, thời gian chuyến đi, khoản tiền hoặc điều kiện riêng nếu hợp đồng quy định |
| Nguồn | Điều khoản, phụ lục, bảng quyền lợi và người xác nhận cách hiểu |

Allianz Care định nghĩa vùng bảo hiểm theo địa lý và trình bày riêng trường hợp cấp cứu khi ở ngoài vùng được chọn. Tài liệu đó minh họa rằng ngoại lệ có điều kiện và không tự mở rộng sang mọi điều trị tiếp theo. Khi phân tích một sản phẩm khác, phải đọc ngoại lệ của chính sản phẩm đó, không sao chép thời hạn hoặc mức chi của Allianz. [Nguồn: Business Frequently Asked Questions](https://www.allianzcare.com/en/business/emergencies-and-pre-authorization-process.html).

### 2.3. Tách ngoại lệ cấp cứu khỏi luồng điều trị theo kế hoạch

Phân tích cần xác định dữ kiện và thẩm quyền chuyên môn dùng để kết luận một trường hợp có thuộc ngoại lệ hợp đồng hay không. Việc khách hàng đánh dấu “khẩn cấp” trên biểu mẫu chưa đủ để tự cấp quyền lợi; thiếu chứng cứ cũng không phải bằng chứng rằng sự kiện không có tính cấp cứu.

Luồng nghiệp vụ phải có nhánh tiếp nhận, hỗ trợ và bổ sung thông tin phù hợp, không thiết kế một điều kiện chờ xác nhận bảo hiểm làm trì hoãn cấp cứu. Việc xét trách nhiệm, chi phí và thông báo cần theo điều khoản và quy định áp dụng; bài học không đặt ra một thời hạn hay một định nghĩa cấp cứu phổ quát.

Đặc biệt phải phân biệt:

1. Chăm sóc xử lý tình huống cấp cứu ban đầu.
2. Điều trị tiếp diễn khi tình trạng đã thay đổi.
3. Tái khám sau đó ở cùng nước hoặc nước khác.
4. Vận chuyển, chuyển viện và hồi hương nếu có quyền lợi riêng.

Không lấy kết luận của bước 1 làm quyền phê duyệt vô điều kiện cho bước 2–4. Mỗi đoạn dịch vụ cần được gắn với căn cứ áp dụng và dữ kiện riêng.

## 3. Cơ sở điều trị và mạng lưới là hai lớp dữ liệu khác nhau

### 3.1. Đủ tư cách cung cấp dịch vụ chưa đồng nghĩa trong mạng lưới

Cần đọc định nghĩa của hợp đồng về bệnh viện, phòng khám, cơ sở điều trị, người hành nghề và từng loại dịch vụ. Nếu một điều kiện về giấy phép, chức năng hoặc chuyên môn được yêu cầu, việc kiểm tra cần đúng loại cơ sở và dịch vụ, không chỉ đúng tên đơn vị.

Trong phân tích, nên tách:

- **Định danh pháp lý:** đơn vị cung cấp hoặc lập chứng từ.
- **Địa điểm:** chi nhánh hoặc nơi điều trị thực tế.
- **Dịch vụ:** nội trú, ngoại trú, nha khoa, xét nghiệm hoặc dịch vụ khác đang xét.
- **Người thực hiện:** khi quyền lợi đòi hỏi tư cách chuyên môn cụ thể.
- **Dữ liệu xác minh:** giấy tờ, nguồn tra cứu, khoảng thời gian và người kiểm tra.

Một nhóm bệnh viện có hai cơ sở không có nghĩa hai cơ sở cùng thuộc một thỏa thuận. Một chi nhánh có hợp đồng bảo lãnh nội trú không đồng nghĩa ngoại trú và nha khoa tại đó đều có cùng chế độ.

### 3.2. Mạng lưới phải gắn với kế hoạch và dịch vụ

Bảng thuật ngữ của HealthCare.gov mô tả mạng lưới qua quan hệ hợp đồng với bên cung cấp dịch vụ; đồng thời nhắc rằng định nghĩa trong hợp đồng cụ thể mới là căn cứ áp dụng. Đây là thuật ngữ trong bối cảnh Hoa Kỳ, không phải cơ chế bắt buộc của thị trường Việt Nam. [Nguồn: Glossary of Health Coverage and Medical Terms](https://www.healthcare.gov/sbc-glossary/).

Một dòng dữ liệu mạng lưới phục vụ phân tích nên trả lời được:

```text
Mạng: N-HEALTH
Kế hoạch: PLAN-A
Đơn vị: PROVIDER-21
Chi nhánh: BRANCH-03
Địa điểm: quốc gia/vùng + địa chỉ đã xác minh
Dịch vụ: nội trú
Hiệu lực quan hệ: thời điểm bắt đầu và kết thúc đã được xác minh
Chế độ giá/quyền lợi: tham chiếu quy tắc của PLAN-A
Dịch vụ thanh toán trực tiếp: có/không/cần xác minh riêng
Nguồn xác nhận: thỏa thuận hoặc danh mục có phiên bản
```

Đây là cấu trúc minh họa do bài học đề xuất, không phải biểu mẫu chính thức của nguồn tham khảo.

Một cờ `in_network = true` thiếu kế hoạch, chi nhánh, dịch vụ và thời gian có thể cho kết quả đúng khi tra cứu hôm nay nhưng sai khi giải quyết hóa đơn của tháng trước.

### 3.3. Ngoài mạng không mặc nhiên là ngoài phạm vi bảo hiểm

Tác động của việc ngoài mạng phải được xác nhận từ hợp đồng. Các khả năng **cần kiểm tra**, không phải mặc định, gồm:

- Dịch vụ vẫn có thể được xét hoàn trả theo cùng quy tắc.
- Tỷ lệ, cơ sở chi phí hoặc giới hạn có khác biệt.
- Thanh toán trực tiếp không sẵn có nhưng được nộp hồ sơ sau.
- Một số quyền lợi chỉ áp dụng trong mạng, với ngoại lệ được quy định riêng.
- Cần đánh giá một nhánh chuyên môn, chẳng hạn cấp cứu hoặc không có cơ sở phù hợp trong vùng.

Không tự thêm tỷ lệ phạt vì ngoài mạng; cũng không tự khẳng định khách hàng sẽ được trả lại đầy đủ.

Mỗi lần đổi mạng hoặc dừng một thỏa thuận phải xác định tác động tới ít nhất ba nhóm:

1. Lần điều trị mới chưa phát sinh.
2. Điều trị đã thực hiện nhưng chưa nộp hoặc chưa duyệt hồ sơ.
3. Một bảo lãnh đã phát hành, đợt điều trị đang diễn ra hoặc hóa đơn đang đối soát.

Nhóm thứ ba đòi hỏi đọc điều kiện chuyển tiếp và nội dung cam kết đã phát hành, không tự kết luận bằng việc cơ sở biến mất khỏi danh sách hiện tại.

## 4. Các dòng thời gian và quyết định tiền

### 4.1. Chọn phiên bản hợp đồng và lịch sử dịch vụ đúng cách

Trong phạm vi bài học, **dùng phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện** để xác định phạm vi, khấu trừ, giới hạn và cơ sở quyền lợi. Nếu hợp đồng còn quy định điều kiện riêng theo ngày điều trị, ngày chi phí phát sinh hoặc thời điểm khác, phải lưu và kiểm tra thêm điều kiện đó, không loại bỏ nó.

Sau khi chọn đúng phiên bản quyền lợi, tra tư cách cơ sở và mạng lưới theo mốc mà điều khoản hoặc thỏa thuận đã chốt yêu cầu. Trong ca giả định ở mục 6, chế độ mạng lưới được xác định **theo ngày cung cấp từng dịch vụ**. Đây là giả định của ca, không phải quy tắc cho mọi sản phẩm.

| Mốc | Điều cần đánh giá |
|---|---|
| Ngày sự kiện | Quyền lợi và phiên bản cam kết gắn với sự kiện |
| Ngày cung cấp dịch vụ | Địa điểm, dịch vụ, tư cách cơ sở và chế độ mạng theo quy tắc đã chốt |
| Ngày hiệu lực đổi mạng | Ranh giới và các ngoại lệ chuyển tiếp |
| Ngày xác nhận bảo lãnh | Nội dung, phạm vi, điều kiện và giới hạn của xác nhận |
| Ngày nộp/bổ sung hồ sơ | Tiếp nhận chứng cứ, không tự viết lại lịch sử sự kiện/dịch vụ |
| Ngày thanh toán | Người nhận hợp lệ, số còn phải trả và trạng thái giao dịch |

Một lần nhập viện đi qua ngày thay đổi mạng cần xác định quy tắc áp dụng cho cả đợt hay từng dịch vụ. Không tự cắt đợt theo lịch hoặc tự giữ mã mạng cũ nếu tài liệu chưa cho phép. Khi chưa rõ, ghi vấn đề để xác nhận, không âm thầm chọn cách cho số tiền thuận tiện.

### 4.2. Phê duyệt trước, bảo lãnh và quyết toán không thay thế nhau

Các thuật ngữ có thể được từng doanh nghiệp sử dụng khác nhau. Khi đặc tả phải xác định hiệu lực của từng thông báo, không suy từ tên gọi:

| Đối tượng | Nội dung cần thể hiện | Điểm phải tránh |
|---|---|---|
| Yêu cầu xác nhận trước | Dịch vụ dự kiến, cơ sở, hồ sơ y tế, số dự toán và quyền lợi cần xét | Coi tiếp nhận yêu cầu là đã bảo đảm thanh toán |
| Kết quả xác nhận/bảo lãnh | Phần được xác nhận, điều kiện, thời gian, cơ sở và giá trị cụ thể | Mở rộng sang mọi dịch vụ phát sinh thêm |
| Quyết định quyền lợi | Căn cứ và số tiền sau đánh giá hồ sơ | Đồng nhất số được duyệt với số đã chuyển |
| Đối soát cuối | Dịch vụ thực tế, hóa đơn, các khoản đã trả và chênh lệch | Trả lại toàn bộ chỉ vì hóa đơn được gửi bằng một kênh mới |

Khi lập bảng chi phí, nên tách phần chưa được xác nhận với phần đã có kết luận về khấu trừ, đồng chi trả, vượt giới hạn hoặc ngoài phạm vi. Không dùng một nhãn “không bảo lãnh” để thay thế toàn bộ các lý do này.

### 4.3. Người nhận tiền có thể là người hoặc cơ sở, nhưng cần căn cứ

Bên mua, người được bảo hiểm và người thụ hưởng không phải các nhãn thay thế nhau:

- **Bên mua** giao kết và thực hiện các quyền, nghĩa vụ liên quan theo hợp đồng.
- **Người được bảo hiểm** là người gắn với quyền lợi sức khỏe đang xét.
- **Người thụ hưởng** cần được xác định theo đúng quyền lợi và chỉ định liên quan.
- **Cơ sở điều trị** có thể nhận thanh toán trực tiếp cho khoản đã xác nhận theo thỏa thuận và hồ sơ hợp lệ.
- **Người đã tạm ứng/thanh toán** chưa chắc là người có quyền nhận mọi khoản hoàn trả; phải kiểm tra cơ chế và chứng cứ được yêu cầu.

Không trả cho một cơ sở chỉ vì nó nằm trong mạng; không trả lại cho người được bảo hiểm phần đã thanh toán trực tiếp cho chính hóa đơn đó. Bản ghi quyền lợi cần liên kết nghĩa vụ trả tiền, người nhận và các giao dịch đã thực hiện.

## 5. Luồng quyết định và dữ liệu cần bàn giao

```mermaid
flowchart TD
    A["Tiếp nhận hồ sơ và nhận diện sự kiện"] --> B["Chọn hợp đồng và phiên bản áp dụng"]
    B --> C["Kiểm tra địa điểm theo phạm vi quyền lợi"]
    C --> D{"Có căn cứ xét tiếp hoặc ngoại lệ?"}
    D -->|"Chưa rõ"| E["Xác minh dữ kiện và thẩm quyền"]
    E --> C
    D -->|"Có"| F["Xác minh cơ sở và dịch vụ thực tế"]
    F --> G["Tra lịch sử mạng lưới đúng phạm vi"]
    G --> H["Tách xét quyền lợi với cách thanh toán"]
    H --> I["Kiểm chứng hóa đơn bổ sung hoặc trùng"]
    I --> J["Tính lũy kế và kiểm tra hạn mức chung"]
    J --> K["Phê duyệt khoản còn phải trả và người nhận"]
    K --> L["Thanh toán đối soát và lưu căn cứ"]
```

Sơ đồ chỉ mô tả trình tự phân tích, không là lý do tạm dừng cấp cứu để đợi kiểm tra hành chính. Kết quả ngoài phạm vi cũng phải có căn cứ và nhánh thông báo phù hợp; ô D không được coi “chưa rõ” là “không được bảo hiểm”.

Bộ dữ liệu bàn giao tối thiểu gồm:

| Nhóm | Dữ liệu và bằng chứng cần truy nguyên |
|---|---|
| Hợp đồng | Mã, người, quyền lợi, kế hoạch, kỳ, phiên bản ngày sự kiện |
| Sự kiện | Mã liên kết, ngày, nơi, điều kiện được xác minh |
| Dịch vụ | Ngày thực hiện, quốc gia/vùng, đơn vị/chi nhánh, loại dịch vụ, hóa đơn |
| Cơ sở | Tư cách, chức năng, nguồn xác minh và phạm vi phù hợp |
| Mạng | Mã mạng, kế hoạch, chi nhánh, loại dịch vụ, khoảng hiệu lực và nguồn |
| Quyền lợi | Chi phí được xét, khoản không được xét và lý do, tỷ lệ, khấu trừ, giới hạn |
| Sổ sử dụng | Khóa hạn mức dùng chung, khoản đã chi, khoản đang phân bổ, phiên bản số dư |
| Cách trả | Tự trả rồi yêu cầu hoàn trả hoặc thanh toán trực tiếp; căn cứ từng khoản |
| Giao dịch | Quyết định, người nhận, lần trả, lần thử lại và trạng thái đối soát |

Thông tin sức khỏe và chứng từ cần được xử lý đúng phạm vi truy cập của tổ chức. Không đưa toàn bộ bệnh án vào các trường ghi chú chỉ để tiện tra cứu khi bản ghi chỉ cần mã và liên kết tới chứng cứ được phép xem.

## 6. Ví dụ hoàn chỉnh: cơ sở rời mạng không làm mới hồ sơ sự kiện cũ

### 6.1. Bộ giả định và quy tắc nguồn

Toàn bộ số tiền dưới đây tính bằng **triệu đồng**. Đây là sản phẩm giả định `SK-REG`, không mô tả sản phẩm trong các tài liệu tham khảo.

| Mã | Quy tắc hoặc dữ kiện đã chốt trong ca |
|---|---|
| R1 | Hợp đồng `HD-R01`, bên mua Minh, người được bảo hiểm Lan, kỳ 01/01–31/12/2027 |
| R2 | Quyền lợi `MED` hoàn trả chi phí điều trị đủ điều kiện; người nhận hoàn trả là Lan theo hồ sơ hợp lệ; Thu chỉ được chỉ định cho quyền lợi tử vong khác |
| R3 | V1 áp dụng cho sự kiện trước 01/06/2027: chi phí điều trị tại Việt Nam hoặc Thái Lan; V2 thêm Singapore cho sự kiện từ 01/06; không hồi tố |
| R4 | Tư cách cơ sở phải phù hợp với dịch vụ; ca đã xác minh điều kiện này cho các cơ sở được dùng trong phép tính chính |
| R5 | Trong phép tính chính, mọi dịch vụ của sự kiện được thực hiện khi cơ sở thuộc mạng: khấu trừ 1/sự kiện, sau đó bảo hiểm trả 80% chi phí còn lại; trần 25/sự kiện |
| R6 | Chế độ mạng căn cứ ngày cung cấp dịch vụ. Chi nhánh `TH-01` tại Thái Lan ở mạng nội trú đến hết 14/06/2027, dừng từ 15/06; danh sách không quy định hồi tố |
| R7 | `MED` cùng quyền lợi điều trị liên quan của Lan dùng một hạn mức 60/kỳ; khoản đã phân bổ cho hồ sơ khác phải được tính vào phần chưa thể cấp thêm |
| R8 | Bổ sung cùng sự kiện: kiểm tra chứng từ rồi tính tổng quyền lợi, trừ số đã chi cho chính hồ sơ, không áp khấu trừ thêm |
| R9 | Trong ca này, sau khi thiếu chứng cứ để bảo lãnh, Lan đã tự thanh toán đầy đủ cho cơ sở. Không có khoản trả trực tiếp nào, nên không có hóa đơn đã được bệnh viện nhận tiền từ bên bảo hiểm |
| R10 | Giải phóng khoản phân bổ chỉ được ghi sau quyết định và bằng chứng hợp lệ; sau đó mới xét cấp thêm cho hồ sơ khác một cách nhất quán |

Đối với phép tính chính không có khoản loại trừ, không có trần chi phí hợp lý bổ sung, không có quyền lợi vận chuyển và không có ngoại lệ cấp cứu ngoài lãnh thổ. Điều kiện cần thiết đã được đề bài xác minh; không dùng ví dụ để tự thêm các quy tắc này vào hợp đồng thật.

### 6.2. Hồ sơ và hai lần nhận chứng từ

- Sự kiện `E01` của Lan xảy ra ngày **18/05/2027** tại Thái Lan.
- Chi phí điều trị nội trú ngày **10/06/2027** tại đúng chi nhánh `TH-01`: **24**.
- Hồ sơ `HS-A` được nộp ngày **25/06/2027**, khi TH-01 đã rời mạng.
- Lúc xét lần đầu, các hồ sơ khác cùng khóa hạn mức của Lan đã chi **38**, đang được phân bổ thêm **4**, chưa thanh toán.
- Ngày **10/07/2027**, Lan nộp chứng từ mới hợp lệ cho dịch vụ **12/06/2027** tại TH-01, cùng sự kiện E01, tăng chi phí thêm **6**.
- Sau quyết định lần đầu của HS-A, khoản **18** đã được trả cho Lan. Đề bài không có khoản hoàn trả, đảo giao dịch hoặc thay đổi nghĩa vụ khác.

Nhận diện: Minh là bên mua, Lan là người được bảo hiểm và người nhận khoản hoàn trả trong ca; Thu không nhận khoản MED chỉ vì có chỉ định ở quyền lợi tử vong. TH-01 là cơ sở cung cấp dịch vụ, không phải người nhận thanh toán trong nhánh tự trả của R9.

### 6.3. Chọn phạm vi và chế độ mạng

**Phiên bản quyền lợi:** E01 xảy ra 18/05 nên dùng V1. Thái Lan có trong phạm vi V1. Không dùng V2 chỉ vì ngày điều trị hoặc ngày nộp đã qua 01/06.

**Mạng lưới:** hai ngày dịch vụ là 10/06 và 12/06, đều trước thời điểm dừng mạng từ 15/06. Theo R6, dùng chế độ trong mạng cho hai dòng chi phí. Ngày nhận hóa đơn 25/06 hoặc 10/07 không đổi lịch sử đó.

**Thanh toán:** hồ sơ hoàn trả của Lan vẫn phải được xét theo chứng từ và quy tắc. Việc TH-01 không còn tên trên danh sách hiện tại không tự làm hóa đơn cũ thành ngoài mạng, cũng không tạo quyền thanh toán trực tiếp mới cho TH-01.

Bản ghi phân tích cần giữ V1 cùng căn cứ lịch sử R6. Nếu chỉ lưu ảnh chụp danh sách mạng tại tháng 7, người kiểm tra sau không thể dựng lại kết luận.

### 6.4. Tính lần đầu với khoản đang phân bổ của hồ sơ khác

```text
Chi phí đủ điều kiện lần đầu                    = 24
Sau khấu trừ một lần cho sự kiện               = 24 - 1 = 23
Phần bảo hiểm theo tỷ lệ                       = 23 × 80% = 18,4
Sau trần sự kiện                              = min(18,4; 25) = 18,4
Hạn mức còn khả dụng                           = 60 - 38 - 4 = 18
Số duyệt và trả lần đầu cho HS-A               = min(18,4; 18) = 18
```

Tại thời điểm đã trả 18:

| Khoản mục | Số tiền |
|---|---:|
| Đã chi các hồ sơ khác | 38 |
| Đã chi HS-A | 18 |
| Đang phân bổ hồ sơ khác | 4 |
| Còn khả dụng để phân bổ thêm | 0 |
| Tổng nghĩa vụ đã chi và đang phân bổ | 60 |

Trong tổng chi phí 24 mà Lan đã trả, bảo hiểm hoàn trả 18. Phần 6 còn lại không thể gọi toàn bộ là “đồng chi trả 20%”: nó gồm 1 khấu trừ, 4,6 phần theo tỷ lệ khách hàng chịu và 0,4 chưa cấp thêm do hạn mức đang được sử dụng/phân bổ. Cách giải thích phải đúng căn cứ từng phần.

Khoản 4 đang phân bổ không phải khoản đã trả, nhưng không được bỏ qua khi kiểm tra khả năng cấp thêm theo giả định R7. Nếu nó chuyển sang đã chi, phải chuyển trạng thái, không cộng thêm 4 vào tổng lần nữa.

### 6.5. Tính bổ sung theo hai nhánh độc lập

Chứng từ ngày 10/07 làm tổng chi phí hợp lệ của E01 tăng từ 24 lên **30**. Đó là dịch vụ ngày 12/06, không phải một sự kiện mới và không phải điều trị sau khi TH-01 rời mạng.

Trước khi giới hạn năm:

```text
Tổng chi phí sự kiện             = 24 + 6 = 30
Sau khấu trừ một lần             = 30 - 1 = 29
Phần bảo hiểm theo tỷ lệ         = 29 × 80% = 23,2
Sau trần sự kiện                 = min(23,2; 25) = 23,2
```

**Nhánh A: khoản phân bổ 4 của hồ sơ khác vẫn còn hiệu lực.** Các hồ sơ khác dùng 38 đã chi + 4 đang phân bổ = 42. Phần dành được cho **tổng HS-A** là 60 − 42 = 18. Tổng HS-A chỉ được cấp 18 tại lần xét này; đã trả 18 nên không phát sinh chi bổ sung.

**Nhánh B: khoản phân bổ 4 được giải phóng hợp lệ trước khi xét bổ sung, không có hồ sơ nào khác sử dụng nó.** Đây là nhánh thay thế A, không thực hiện sau A rồi coi như có thêm một quỹ thứ hai.

```text
Các hồ sơ khác còn sử dụng             = 38
Phần dành được cho toàn bộ HS-A        = 60 - 38 = 22
Tổng HS-A sau bổ sung được cấp         = min(23,2; 25; 22) = 22
Đã trả cho chính HS-A                  = 18
Khoản bổ sung còn được trả             = 22 - 18 = 4
Tổng đã chi sau khi trả bổ sung        = 38 + 18 + 4 = 60
```

Không tính “6 bổ sung trừ thêm 1 rồi nhân 80%” vì R8 yêu cầu tính lũy kế theo cùng sự kiện. Không lấy số còn khả dụng 4 làm trần tổng HS-A rồi trừ thêm 18: như vậy đã tính khoản của chính HS-A hai lần.

Nhánh B cho tổng quyền lợi được cấp 22, không phải 23,2; phần chênh 1,2 vẫn bị giới hạn kỳ. Không chuyển nó sang một quyền lợi khác chỉ để tìm hạn mức nếu điều khoản không cho phép.

### 6.6. Chứng từ trùng, hai kênh và người nhận

Nếu tập tin ngày 10/07 chỉ là ảnh mới của hóa đơn 24 đã dùng lần đầu, chi phí không tăng lên 48. Cần đối chiếu người, cơ sở, ngày dịch vụ, số hóa đơn, nội dung và lịch sử đã sử dụng, không chỉ tên hoặc mã băm tập tin.

Nếu bệnh viện đồng thời gửi chính hóa đơn 24 để yêu cầu trả trực tiếp, hồ sơ phải liên kết với HS-A. Không phát lệnh mới chỉ vì người gửi khác Lan. Theo R9, bệnh viện đã nhận thanh toán của Lan, nên phải kiểm tra và xử lý quan hệ thanh toán thực tế; không biến một hóa đơn thành hai nghĩa vụ trả bảo hiểm.

Nếu lệnh bổ sung 4 bị lỗi kỹ thuật và được thử lại, số quyết định và khóa giao dịch phải cho biết đây là cùng khoản còn phải trả. Kết quả đúng là tổng bổ sung 4, không phải 8 do có hai lần gửi lệnh. Khi không rõ trạng thái ngân hàng, phải đối soát trước khi tạo nghĩa vụ thanh toán khác.

### 6.7. Các trường hợp biên phải giữ tách biệt

| Nhánh độc lập | Cách phân tích |
|---|---|
| E01 vẫn ngày 18/05 nhưng điều trị thường lệ tại Singapore | V1 không bao gồm Singapore theo R3; V2 không hồi tố. Cần kết luận theo căn cứ V1, không theo việc cơ sở có trong mạng toàn cầu |
| Một sự kiện mới ngày 20/06, điều trị ở Singapore | Xét V2 cho sự kiện mới và kiểm tra cơ sở/mạng/quyền lợi riêng. Không dùng kết quả đó để viết lại E01 |
| Dịch vụ mới tại TH-01 ngày 20/06 cho E01 | Dùng V1 cho quyền lợi sự kiện, nhưng phải xét chế độ ngoài mạng cho dịch vụ ngày 20/06 theo R6 và điều khoản liên quan; chưa đủ dữ kiện để tự tính tỷ lệ khác |
| Hồ sơ bổ sung có dịch vụ trải từ 12/06 đến 20/06 | Tách dòng dịch vụ và xác nhận quy tắc cho đợt đi qua thời điểm đổi mạng; không gán tất cả một trạng thái chỉ từ ngày hóa đơn |
| Không có bản lịch sử mạng nhưng khách hàng có ảnh danh sách cũ | Tiếp nhận làm chứng cứ cần kiểm tra; không tự coi “không thấy trong danh sách mới” là căn cứ bác lịch sử |
| Khoản 4 đã giải phóng nhưng một hồ sơ khác nhận phân bổ trước | HS-A không tự giữ quyền với 4 đó. Phải dùng số dư mới và thứ tự phân bổ đã chốt, không dùng kết quả nhánh B nếu giả định không còn đúng |

### 6.8. Sản phẩm bàn giao của người phân tích

Một bảng quyết định cho HS-A phải cho người khác dựng lại được ít nhất những kết luận sau:

| Nội dung | Kết quả trong phép tính chính | Căn cứ/dữ kiện |
|---|---|---|
| Ai được bảo vệ | Lan, quyền lợi MED | R1–R2 và hồ sơ định danh |
| Phiên bản | V1 | E01 ngày 18/05, R3 không hồi tố |
| Lãnh thổ | Thái Lan thuộc phạm vi | Nơi điều trị hai dịch vụ, R3 |
| Cơ sở và dịch vụ | Đã xác minh tư cách cho nội trú | R4, mã chi nhánh TH-01 |
| Mạng | Trong mạng cho 10/06 và 12/06 | R6 và lịch sử quan hệ, không dùng ngày nộp |
| Cách trả | Hoàn trả Lan, không trả trùng bệnh viện | R2, R9, chứng cứ Lan đã thanh toán |
| Lần đầu | 18 | Công thức và số dư 38 đã chi + 4 phân bổ |
| Bổ sung nhánh A/B | Thêm 0 / thêm 4 | Chứng từ hợp lệ; trạng thái khoản 4 và không có sử dụng mới |
| Kiểm soát | Một sự kiện, một khấu trừ; cùng hạn mức 60 | R7–R10 và lịch sử chi/phân bổ |

Ba điểm thiết kế quan trọng là **tách các mốc thời gian**, **tách quyết định quyền lợi khỏi dịch vụ thanh toán**, và **tách sổ nghĩa vụ bảo hiểm khỏi số lần nộp chứng từ**. Mỗi phần thiếu có thể gây lỗi dù phép nhân tỷ lệ hoàn toàn đúng.

### 6.9. Bộ tiêu chí nghiệm thu đầu-cuối

Đây là đầu ra kiểm thử cho đúng ca SK-REG. Mỗi dòng giữ nguyên dữ kiện R1–R10; các nhánh A, B và dịch vụ mới là những lần kiểm thử độc lập, không nối kết quả của chúng để cộng thêm tiền. Đơn vị tiền vẫn là triệu đồng.

| Mã | Cho trước — Given | Khi — When | Thì — Then: kết quả và dấu vết phải có |
|---|---|---|---|
| NT01 | E01 ngày 18/05, V2 chỉ mở Singapore cho sự kiện từ 01/06 và không hồi tố | Nhận hồ sơ ngày 25/06 | Chọn V1, ghi căn cứ R3 và chấp nhận Thái Lan trong phạm vi giả định; không chọn V2 từ ngày nhận |
| NT02 | TH-01 ở mạng nội trú đến hết 14/06, hai dịch vụ thực hiện 10/06 và 12/06 | Nhận hóa đơn sau ngày dừng mạng 15/06 | Hai dòng vẫn được tra chế độ trong mạng theo R6; lưu đúng chi nhánh, dịch vụ và lịch sử, không dùng ảnh danh sách hiện tại thay thế |
| NT03 | Chưa đủ chứng cứ bảo lãnh, sau đó đã xác minh Lan tự trả đầy đủ và không có trả trực tiếp | Xét yêu cầu hoàn trả MED | Tiếp tục xét quyền lợi theo hồ sơ; người nhận trong ca là Lan, không tự chuyển cho Minh, Thu hoặc TH-01 chỉ từ vai trò hay tên trong mạng |
| NT04 | Chi phí đầu 24, khấu trừ 1, bảo hiểm trả 80%, trần sự kiện 25; hồ sơ khác đã chi 38 và phân bổ 4 | Phê duyệt lần đầu | Tính trước hạn mức là 18,4, phần còn cấp được là 18; duyệt 18 và khi đã trả ghi sổ 38 + 18 + 4 = 60, không biến 4 phân bổ thành khoản đã chi |
| NT05 | Đã trả HS-A 18; chứng từ mới hợp lệ nâng tổng chi phí lên 30, phân bổ 4 của hồ sơ khác vẫn còn | Xét bổ sung theo nhánh A | Tính lại trước giới hạn kỳ là 23,2 nhưng tổng HS-A chỉ được cấp 18; trả thêm 0, lưu lý do hạn mức, không trừ khấu trừ lần hai |
| NT06 | Nhánh B độc lập: khoản phân bổ 4 đã giải phóng hợp lệ, không có sử dụng mới; HS-A đã trả 18 | Cấp thêm cho HS-A | Tổng được cấp là 22, trả thêm 4; sau trả tổng đã chi là 60 và không còn khả dụng. Không trả 5,2 hoặc tạo quỹ mới do giải phóng |
| NT07 | Hóa đơn 24 đã được dùng trong HS-A và Lan đã trả TH-01 | Nhận ảnh khác của hóa đơn hoặc yêu cầu trả trực tiếp từ TH-01 cho cùng khoản | Liên kết hồ sơ gốc, xác minh cùng chứng từ và lịch sử thanh toán; không cộng thêm 24 chi phí hay phát sinh nghĩa vụ trả bảo hiểm thứ hai |
| NT08 | Một chứng từ chứa dịch vụ trước và sau 15/06, chưa chốt quy tắc đợt điều trị đi qua ngày đổi mạng | Chọn chế độ và tính khoản mới | Tách dòng theo ngày/dịch vụ, ghi vấn đề cần xác nhận; không áp trong mạng cho toàn bộ hoặc tự đặt tỷ lệ ngoài mạng từ ngày hóa đơn |
| NT09 | Nhánh B có một quyết định bổ sung 4 và lệnh chuyển bị lỗi hoặc chưa rõ trạng thái | Thử lại yêu cầu thanh toán | Đối soát bằng cùng quyết định và định danh nghĩa vụ; nếu đã trả thì không trả lại, nếu chưa rõ thì không tạo khoản mới. Khi hoàn tất thành công, tổng bổ sung chỉ là 4 |

Bộ kiểm thử cần kiểm cả kết quả tiền lẫn căn cứ chọn lịch sử. Một hệ thống trả đúng 18 bằng cách bỏ qua tỷ lệ rồi lấy thẳng số dư vẫn chưa đạt NT04: khi dữ kiện thay đổi, nó không thể giải thích hoặc tính lại đúng. Tương tự, lưu trạng thái “trong mạng” mà không giữ mã chi nhánh, loại dịch vụ và mốc áp dụng chưa đủ bằng chứng cho NT02.

## 7. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng địa chỉ cư trú thay nơi điều trị | Phân loại sai lãnh thổ chi phí | Lưu từng loại địa điểm và điều khoản kiểm tra nó |
| Coi có cơ sở trong mạng là có quyền lợi | Bỏ qua phiên bản, phạm vi hoặc dịch vụ không tham gia | Xét riêng quyền lợi, tư cách, mạng và cách trả |
| Dùng tên tập đoàn bệnh viện thay mã chi nhánh | Áp thỏa thuận của một địa điểm cho địa điểm khác | Nhận diện đơn vị/chi nhánh và dịch vụ cụ thể |
| Một cờ mạng dùng cho mọi kế hoạch và dịch vụ | Nội trú có bảo lãnh bị suy sang nha khoa/ngoại trú | Gắn quan hệ với kế hoạch, loại dịch vụ và thời gian |
| Chọn danh sách hiện tại cho hóa đơn cũ | Thay đổi kết quả không đúng lịch sử | Lưu phiên bản danh mục và mốc áp dụng đã chốt |
| Dùng ngày bổ sung làm ngày dịch vụ | Làm hóa đơn trước đổi mạng thành ngoài mạng | Giữ ngày thực hiện từng dòng, kiểm chứng chứng từ |
| Xem thiếu dữ liệu bảo lãnh là từ chối quyền lợi | Khóa mất luồng hoàn trả hoặc giải thích sai | Tách kết quả và lý do; tiếp tục xác minh theo quy trình |
| Coi xác nhận trước là chấp thuận mọi chi phí | Trả cả khoản ngoài phạm vi xác nhận | Lưu phạm vi, điều kiện, dự toán và quyết toán thực tế |
| Mỗi lần gửi lại chứng từ tạo số tiền mới | Trả trùng cùng hóa đơn hoặc sự kiện | Liên kết hồ sơ gốc, lịch sử chi phí và nghĩa vụ trả |
| Bỏ khoản đã phân bổ của hồ sơ khác | Tổng phê duyệt vượt hạn mức chung | Đối chiếu đã chi/phân bổ và cấp thêm nhất quán |
| Dùng số dư sau chi làm trần tổng rồi trừ chính khoản đã chi lần nữa | Tính thiếu khoản bổ sung | Tính tổng dành được cho hồ sơ rồi trừ số đã trả của chính hồ sơ |
| Đồng nhất người thụ hưởng với mọi người nhận tiền | Thanh toán sai người hoặc trả hai lần | Kiểm tra quyền lợi, chỉ định, cơ chế trả và chứng từ người nhận |

## 8. Bài thực hành

Các bài là ca độc lập. Không cộng số tiền hoặc trạng thái phân bổ của bài này vào bài khác.

### Bài 1: Lập bảng bốn quyết định

Một quyền lợi cho phép điều trị tại Việt Nam; mọi điều kiện sự kiện khác đã được xác minh. Chi nhánh P có đủ tư cách cung cấp dịch vụ ngoại trú theo hợp đồng. P chỉ tham gia mạng bảo lãnh **nội trú** của kế hoạch A. Lan thuộc kế hoạch A và vừa khám **ngoại trú** tại P; hợp đồng vẫn cho phép xét hoàn trả chi phí ngoại trú ngoài mạng sau kiểm tra chứng từ. Chưa có chứng cứ Lan hoặc bảo hiểm đã thanh toán hóa đơn.

Lập bảng kết luận về: phạm vi lãnh thổ, tư cách cơ sở/dịch vụ, mạng theo dịch vụ, và cách giải quyết thanh toán. Ghi điều gì chưa được kết luận, không tính tiền vì đề chưa cung cấp công thức.

### Bài 2: Chọn hai lịch sử thay vì một ngày nhận

Sự kiện ngày 08/03/2027 thuộc V1. V1 cho điều trị tại Việt Nam; V2 từ 01/04 thêm Thái Lan **cho sự kiện từ ngày đó**, không hồi tố. Cơ sở Q tại Việt Nam thuộc mạng ngoại trú đến hết 31/03. Dịch vụ ngoại trú thực hiện ngày 20/03, hồ sơ nộp 15/04. Quy tắc mạng áp theo ngày dịch vụ; tư cách cơ sở và quyền lợi đã xác minh, không có thay đổi chuyển tiếp khác.

1. Chọn phiên bản và chế độ mạng cho dịch vụ ở Q.
2. Nếu cùng sự kiện nhưng dịch vụ thường lệ ngày 20/03 ở Thái Lan, việc nộp hồ sơ 15/04 có làm dịch vụ thuộc vùng mới không?
3. Nêu hai loại bằng chứng lịch sử cần lưu.

### Bài 3: Tính lần đầu và bổ sung độc lập

Đơn vị triệu đồng. Một sự kiện của Lan đã được xác minh thuộc phạm vi, đúng cơ sở và toàn bộ dịch vụ được áp chế độ trong mạng. Quy tắc giả định: khấu trừ **2/sự kiện**, bảo hiểm trả **75%** phần chi phí còn lại, trần **30/sự kiện**, hạn mức chung **50/kỳ**.

Các hồ sơ khác đã chi 20 và đang phân bổ 5. Chi phí hợp lệ ban đầu 30; khoản quyết định lần đầu đã trả đúng. Bổ sung hợp lệ cùng sự kiện làm tổng chi phí tăng lên 40. Trước khi xét bổ sung, khoản phân bổ 5 của hồ sơ khác được giải phóng hợp lệ; không có sử dụng hoặc phân bổ mới.

Tính: số duyệt lần đầu, tổng quyền lợi HS-A sau bổ sung, khoản được trả thêm và số còn khả dụng của hạn mức kỳ. Giải thích vì sao không trừ khấu trừ lần nữa và không coi 40 là toàn bộ chi phí mới.

### Bài 4: Thiết kế nhánh không đủ chứng cứ

Một ảnh chụp ứng dụng hiển thị bệnh viện R trong mạng. Hóa đơn chỉ ghi tên thương hiệu, không có mã chi nhánh; trong đợt điều trị có cả nội trú và nha khoa. Chưa biết ảnh chụp dùng cho kế hoạch nào hoặc thời điểm nào. Người nộp nói “đã bảo lãnh rồi”, nhưng hồ sơ không có nội dung xác nhận và chưa biết bệnh viện đã được bảo hiểm trả khoản nào.

Soạn bản ghi ngắn gồm: dữ kiện đã biết, điều cần xác minh, các quyết định chưa được tự động hóa, cách tách từng loại dịch vụ và kiểm soát trả trùng. Không tự quyết định tất cả chi phí được trả hoặc bị từ chối.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Lãnh thổ Việt Nam phù hợp; tư cách P cho ngoại trú đã xác minh. Nhưng quan hệ mạng được cung cấp chỉ cho nội trú, không đủ để kết luận ngoại trú trong mạng. Theo đề, ngoại trú ngoài mạng vẫn có luồng hoàn trả; phải lấy chứng từ, xác minh nghĩa vụ và người nhận, không tự nói có bảo lãnh ngoại trú. Chưa biết công thức, chi phí được xét hoặc ai đã trả nên chưa kết luận số tiền và người được thanh toán ở lần giải quyết này.

**Bài 2.** Dùng V1 theo sự kiện 08/03. Dịch vụ Q ngày 20/03 ở Việt Nam nằm trong phạm vi V1 và Q còn ở mạng ngoại trú tại ngày đó. Danh sách sau 01/04 hoặc ngày nộp 15/04 không đổi hai kết luận. Nếu dịch vụ 20/03 ở Thái Lan thì V2 không hồi tố; việc nộp sau không tự đưa nó vào lãnh thổ V1. Cần lưu V1/phụ lục chuyển V2 với hiệu lực và điều kiện sự kiện, cùng lịch sử mạng của Q đúng kế hoạch/dịch vụ/chi nhánh tại 20/03; lưu chứng từ xác nhận thời điểm và nơi dịch vụ thực tế.

**Bài 3.**

```text
Lần đầu:
  Sau khấu trừ                      = 30 - 2 = 28
  Theo tỷ lệ bảo hiểm                = 28 × 75% = 21
  Hạn mức còn khả dụng               = 50 - 20 - 5 = 25
  Số duyệt và đã trả                 = min(21; 30; 25) = 21

Sau bổ sung, khoản phân bổ 5 đã giải phóng:
  Chi phí cộng dồn của sự kiện        = 40
  Sau khấu trừ một lần               = 40 - 2 = 38
  Theo tỷ lệ                         = 38 × 75% = 28,5
  Phần dành được cho tổng HS-A        = 50 - 20 = 30
  Tổng HS-A được cấp                 = min(28,5; 30; 30) = 28,5
  Khoản được trả thêm                = 28,5 - 21 = 7,5
  Còn khả dụng sau trả bổ sung        = 50 - 20 - 21 - 7,5 = 1,5
```

Cùng sự kiện nên chỉ trừ 2 một lần theo giả định. Tổng 40 đã bao gồm 30 ban đầu; chỉ có thêm 10 chi phí hợp lệ. Sau lần trả đầu và giải phóng khoản 5, số còn khả dụng là 9; không được lấy 9 làm trần tổng HS-A rồi trừ tiếp 21 đã trả cho chính hồ sơ. Khi giải phóng khoản 5, ghi rõ thay đổi sổ và xác nhận không có hồ sơ khác dùng trước.

**Bài 4.** Đã biết có ảnh hiển thị tên R và hóa đơn hai loại dịch vụ; chưa biết mạng áp cho đúng chi nhánh, kế hoạch, dịch vụ, ngày điều trị hay không. Cần xác minh nơi và ngày từng dịch vụ, tư cách cơ sở/người thực hiện khi có yêu cầu, phiên bản quyền lợi và lịch sử mạng. Lấy nội dung xác nhận bảo lãnh, phần được xác nhận, người nhận, số tiền và giao dịch đối soát; không chỉ lấy lời mô tả. Tách nội trú/nha khoa thành các dòng xét quyền lợi, chưa tự áp mạng của dòng này cho dòng kia. Tạm dừng tự động chọn chế độ và trả tiền dựa trên dữ kiện thiếu, nhưng duy trì tiếp nhận và xác minh. Liên kết yêu cầu của cơ sở và người nộp với hóa đơn, hồ sơ gốc, quyết định và các khoản đã chi để ngăn trả trùng. Thiếu căn cứ hiện tại không tự chứng minh không có quyền lợi.

</details>

## 9. Câu hỏi tự kiểm tra

1. Vì sao nơi cư trú, nơi xảy ra sự kiện và nơi điều trị cần là các dữ kiện riêng?
2. Một bệnh viện có trong danh sách mạng lưới có bảo đảm mọi dịch vụ ở mọi chi nhánh đều được bảo lãnh không?
3. Phải chọn mốc thời gian nào cho hợp đồng, mạng và thanh toán? Có thể dùng một ngày duy nhất cho cả ba không?
4. Tại sao từ chối hoặc chưa chấp thuận bảo lãnh không tự đồng nghĩa với từ chối toàn bộ quyền lợi?
5. Chứng từ bổ sung cho dịch vụ cũ khác một dịch vụ mới sau khi cơ sở rời mạng ở điểm nào?
6. Trong ca HS-A, tại sao nhánh giải phóng 4 chỉ cho trả thêm 4 chứ không trả đủ 5,2 chênh lệch trước giới hạn kỳ?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Mỗi dữ kiện có thể tham gia điều kiện khác nhau: tham gia/duy trì, sự kiện hoặc chi phí. Dùng một địa chỉ có thể làm điều trị ở nước ngoài bị xét theo nơi cư trú hoặc theo nơi nộp hồ sơ. Phải gắn điều khoản với đúng dữ kiện mà nó giới hạn.
2. Không. Quan hệ có thể giới hạn theo kế hoạch, chi nhánh, dịch vụ và thời gian; quyền lợi còn phụ thuộc hợp đồng và dữ kiện riêng. Danh sách mạng cũng không tự chứng minh cơ sở được nhận tiền cho hóa đơn đã được khách hàng thanh toán.
3. Chọn phiên bản quyền lợi tại ngày sự kiện, đồng thời kiểm tra các điều kiện theo ngày dịch vụ nếu hợp đồng quy định. Tra mạng theo mốc được điều khoản/thỏa thuận xác nhận; ca bài học dùng ngày dịch vụ. Thanh toán cần căn cứ người nhận, quyết định, số còn phải trả và trạng thái hiện tại. Không dùng ngày nộp hồ sơ để thay thế tất cả.
4. Bảo lãnh là một cách giải quyết tiền với điều kiện và dữ liệu riêng. Có thể chưa đủ chứng cứ tại chỗ hoặc không có dịch vụ trả trực tiếp, nhưng hồ sơ quyền lợi vẫn cần được xét theo hợp đồng. Ngược lại, đã có xác nhận hạn chế không làm mọi khoản phát sinh thêm đương nhiên được trả.
5. Bổ sung có thể chỉ đưa thêm chứng cứ về dịch vụ đã xảy ra trước ngày đổi mạng; phải kiểm tra tính liên quan và đã sử dụng hay chưa. Dịch vụ mới có ngày thực hiện khác và có thể chịu chế độ mạng khác. Ngày nhận chứng từ không biến loại thứ nhất thành loại thứ hai.
6. Trước giới hạn kỳ, tổng quyền lợi là 23,2 và đã trả 18, chênh 5,2. Nhưng các hồ sơ khác đã chi 38, nên hạn mức 60 chỉ dành được tổng 22 cho HS-A. Khoản trả thêm bằng 22 − 18 = 4; 1,2 còn bị giới hạn. Không có quỹ mới do giải phóng giữ chỗ hay do đổi mạng.

</details>

## 10. Checklist rà soát đặc tả

- [ ] Đã tách nơi cư trú, nơi sự kiện, nơi điều trị, nơi xuất hóa đơn và nơi nhận tiền.
- [ ] Phạm vi lãnh thổ gắn với đúng quyền lợi, kế hoạch, đối tượng và loại địa điểm.
- [ ] Phiên bản hợp đồng tại ngày sự kiện và các điều kiện chuyển tiếp đã rõ.
- [ ] Mỗi dòng dịch vụ có ngày thực hiện và địa điểm có thể kiểm chứng.
- [ ] Tư cách cơ sở và chức năng phù hợp dịch vụ được xét riêng với quan hệ mạng.
- [ ] Mạng được nhận diện theo đúng kế hoạch, đơn vị, chi nhánh, loại dịch vụ và thời gian.
- [ ] Có căn cứ cho cách xử lý đợt điều trị đi qua ngày thay đổi mạng.
- [ ] Ngoại lệ cấp cứu, điều trị tiếp diễn và vận chuyển được xét theo điều khoản riêng khi liên quan.
- [ ] Đã tách quyền lợi được xét, xác nhận trước, bảo lãnh và quyết toán.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng và người nhận tiền không bị đồng nhất.
- [ ] Hồ sơ bổ sung và yêu cầu trùng liên kết tới cùng sự kiện/hóa đơn khi thích hợp.
- [ ] Công thức chỉ áp khấu trừ theo đúng đơn vị và không trừ lặp khoản đã chi.
- [ ] Sổ dùng chung phân biệt đã chi, đang phân bổ, giải phóng và còn khả dụng.
- [ ] Yêu cầu bệnh viện và khách hàng cho cùng chi phí không tạo hai nghĩa vụ trả.
- [ ] Thanh toán thử lại có đối soát trạng thái, không tạo khoản hưởng mới.
- [ ] Mỗi kết luận có thể truy nguyên tới điều khoản, lịch sử danh mục và chứng cứ.

## 11. Ghi nhớ

Phạm vi lãnh thổ trả lời nơi nào và điều kiện nào được xét theo quyền lợi; tư cách cơ sở trả lời ai đủ điều kiện cung cấp dịch vụ; mạng lưới trả lời một quan hệ cụ thể; bảo lãnh và thanh toán trả lời cách thực hiện nghĩa vụ. Các lớp này liên quan nhưng không thay thế nhau.

Một hồ sơ nộp muộn hoặc có cơ sở vừa rời mạng cần nhiều lịch sử hơn, không cần một quy tắc đơn giản “dùng danh sách mới nhất”. Bảo toàn phiên bản, ngày dịch vụ, chứng cứ bổ sung và sổ sử dụng chung giúp cả quyết định tiền lẫn lời giải thích cho khách hàng có thể kiểm tra được.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu ngày 17/12/2026. Tình huống SK-REG và mọi công thức, mã, số tiền của bài là giả định độc lập, không trích thành điều khoản từ các nguồn này.

1. [AIA Việt Nam — Bảo lãnh viện phí](https://www.aia.com.vn/vi/dich-vu/dich-vu-bao-hiem-suc-khoe-aia/bao-lanh-vien-phi.html): minh họa quy trình bảo lãnh, phần thanh toán riêng và sự khác nhau giữa kết quả bảo lãnh với giải quyết quyền lợi. Chỉ áp dụng nội dung quy trình cho phạm vi mà AIA công bố.
2. [Allianz Care — Business Frequently Asked Questions](https://www.allianzcare.com/en/business/emergencies-and-pre-authorization-process.html): minh họa khái niệm vùng địa lý và ngoại lệ điều trị ngoài vùng có điều kiện. Không chuyển các điều kiện của nguồn sang sản phẩm khác.
3. [HealthCare.gov — Glossary of Health Coverage and Medical Terms](https://www.healthcare.gov/sbc-glossary/): tham khảo ý nghĩa mạng lưới và quan hệ với bên cung cấp dịch vụ. Bối cảnh Hoa Kỳ; không dùng làm quy định pháp lý hoặc chế độ quyền lợi chung cho Việt Nam.
