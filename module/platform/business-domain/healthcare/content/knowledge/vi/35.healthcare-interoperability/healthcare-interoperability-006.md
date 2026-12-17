# Chủ sở hữu dữ liệu và nơi được phép sửa từng loại thông tin

> **Trọng tâm bài học:** Xác định đúng vai trò chịu trách nhiệm và miền được phát hành thay đổi cho từng đối tượng, nhóm thông tin và trạng thái trong liên thông y tế. **Nguyên tắc cốt lõi:** Quyền xem hoặc giữ bản sao không tạo quyền sửa nguồn; mỗi thay đổi phải có căn cứ thẩm quyền, quan hệ phiên bản và tiêu chí xác nhận ảnh hưởng riêng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt vai trò chịu trách nhiệm, người quản lý chất lượng dữ liệu, người được sửa và bên chỉ sử dụng thông tin.
- Lập ma trận thẩm quyền cho hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và bản ghi trách nhiệm chi phí.
- Xác định nguồn có thẩm quyền ở mức đối tượng, nhóm trường và trạng thái, thay vì gán quyền sửa toàn bộ hồ sơ cho một bộ phận.
- Mô tả luồng đề nghị, xét duyệt, phát hành phiên bản và tiếp nhận thay đổi mà không làm mất lịch sử.
- Kiểm chứng những nhánh đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã ghi nhận thu và điều chỉnh phiên bản kết quả bằng các mã tham chiếu giả lập.

## 1. Vì sao liên thông phải làm rõ quyền sửa

Khi cơ sở y tế có nhiều bộ phận cùng sử dụng một thông tin, bản sao có thể xuất hiện ở nơi đặt lịch, tiếp nhận, quản lý lượt khám, thực hiện dịch vụ, trả kết quả và quản lý viện phí. Thấy được một giá trị không đồng nghĩa với được sửa giá trị đó. Một màn hình hiển thị mới hơn cũng chưa đủ chứng minh đó là nguồn có thẩm quyền.

Bài học này tập trung vào câu hỏi nghiệp vụ: **ai chịu trách nhiệm về từng loại thông tin, miền nghiệp vụ nào được phát hành thay đổi có hiệu lực, ai được đề nghị hoặc phê duyệt, và các bên sử dụng bản sao phải làm gì khi phát hiện sai lệch?**

> Trong bài, “chủ sở hữu dữ liệu” là vai trò chịu trách nhiệm nghiệp vụ trong mô hình vận hành giả lập. Thuật ngữ này không khẳng định quyền sở hữu pháp lý đối với thông tin người bệnh và không thay thế việc xác định quyền của các bên theo quy định áp dụng. “Nơi được phép sửa” là miền nghiệp vụ có thẩm quyền, không phải địa chỉ truy cập hay hướng dẫn thao tác hệ thống.

Mọi đối tượng, vai trò và mã tham chiếu dưới đây đều giả lập. Bài không sử dụng thông tin định danh thật, nội dung kết quả chuyên môn hoặc hướng dẫn chẩn đoán, điều trị. Các trạng thái chi phí chỉ phục vụ phân tích trách nhiệm ghi nhận, không hướng dẫn thực hiện giao dịch tiền.

## 2. Tách đúng các đối tượng trước khi giao trách nhiệm

Một nhầm lẫn thường gặp là coi mọi dữ liệu gắn với người bệnh đều thuộc một “hồ sơ tổng”. Cách nhìn này khiến quyền sửa lan từ thông tin hành chính sang lịch sử dịch vụ, kết quả và chi phí.

| Đối tượng nghiệp vụ | Câu hỏi mà đối tượng trả lời | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh | Những bản ghi nào đang cùng tham chiếu một hồ sơ định danh nghiệp vụ? | Mọi lịch hẹn đã trở thành lượt khám |
| Lịch hẹn | Một nhu cầu sử dụng khung tiếp nhận đã được ghi nhận với trạng thái nào? | Một dịch vụ đã được thực hiện |
| Lượt khám | Một lần tiếp nhận thực tế đang được quản lý trong vòng đời nào? | Toàn bộ lịch sử của người bệnh |
| Chỉ định dịch vụ | Yêu cầu dịch vụ nào đang được quản lý và thuộc lượt nào? | Kết quả đã được phát hành |
| Kết quả | Bản kết quả nào được phát hành, thay thế hoặc rút lại theo thẩm quyền? | Bản sao ở mọi nơi đều đã cập nhật |
| Bản ghi trách nhiệm chi phí | Phần nghĩa vụ ghi nhận của từng bên đang gắn với dịch vụ và phiên bản nào? | Quyền tự sửa trạng thái dịch vụ hoặc kết quả |

Các đối tượng có liên hệ nhưng không thay thế nhau. Sửa tham chiếu hồ sơ của một lượt không tự tạo quyền sửa kết quả thuộc lượt đó. Hủy lịch hẹn không tự hủy chỉ định của một lượt đã phát sinh. Điều chỉnh trạng thái dịch vụ không tự xác nhận rằng mọi bản ghi trách nhiệm chi phí đã được đối soát.

### Đơn vị cấp quyền nên nhỏ đến đâu?

Quy tắc “bộ phận A quản lý hồ sơ” còn quá rộng. Một mô tả kiểm chứng được cần có ít nhất:

**Loại đối tượng + nhóm thông tin + hành động + trạng thái cho phép + vai trò quyết định + điều kiện hiệu lực.**

Ví dụ: “Vai trò quản trị danh tính nghiệp vụ được phát hành thay đổi liên kết giữa hai mã hồ sơ sau khi có quyết định gộp được phê duyệt; không được sửa nội dung hoặc phiên bản của kết quả liên quan.”

Đây là quy tắc trách nhiệm, không phải mô tả cách truy cập dữ liệu.

## 3. Bốn vai trò dễ bị gọi chung là chủ sở hữu

| Vai trò | Trách nhiệm chính | Giới hạn cần ghi rõ |
|---|---|---|
| Chủ sở hữu nghiệp vụ | Quyết định ý nghĩa, tiêu chí chất lượng, điều kiện thay đổi và cơ chế giải quyết tranh chấp trong phạm vi được giao | Không mặc nhiên là người trực tiếp nhập hoặc sửa mọi bản ghi |
| Người quản lý chất lượng dữ liệu | Tiếp nhận phản ánh, kiểm tra tính nhất quán nghiệp vụ, chuẩn bị hồ sơ đề nghị và theo dõi xử lý | Không tự phê duyệt thay đổi vượt quyền |
| Người được ủy quyền cập nhật | Thực hiện thay đổi đã đủ điều kiện tại miền có thẩm quyền | Chỉ sửa nhóm thông tin, trạng thái và phạm vi được giao |
| Bên tiêu thụ hoặc lưu bản sao | Dùng thông tin đúng mục đích, theo dõi phiên bản và chuyển phản ánh sai lệch về đúng nơi | Không biến sửa cục bộ thành sự thật chung |

Ngoài bốn vai trò trên, một miền có thể có người phê duyệt độc lập và đơn vị lưu giữ về mặt kỹ thuật. Đơn vị giữ dữ liệu không vì vậy mà có quyền quyết định ý nghĩa nghiệp vụ. Người phê duyệt không mặc nhiên được xem mọi nội dung; họ chỉ được nhận thông tin tối thiểu phục vụ quyết định trong phạm vi được phép.

Nếu cùng một người kiêm nhiều vai trò, tài liệu vẫn cần tách **vai trò đề nghị**, **vai trò chấp thuận** và **vai trò phát hành**. Với thay đổi có hệ quả lớn như gộp hồ sơ hoặc thay thế bản kết quả đã phát hành, mô hình giả lập trong bài yêu cầu có bước phê duyệt độc lập theo quy chế nội bộ giả định.

NIST nhấn mạnh việc làm rõ trách nhiệm giữa các bộ phận và xem xét xung đột lợi ích khi một người kiêm nhiều vai trò. Ma trận trong bài là cách vận dụng vào tình huống giả lập, không phải quy trình tổ chức do NIST ấn định cho cơ sở y tế. [NIST Privacy Framework, mục Risk management role assignments](https://www.nist.gov/privacy-framework/privacy-framework/appendix-d).

## 4. Nguồn có thẩm quyền không đồng nghĩa với bản đang hiển thị

Trong bài, **nguồn có thẩm quyền** là miền nghiệp vụ được giao phát hành phiên bản có hiệu lực cho một loại đối tượng hoặc một nhóm thông tin. Một miền khác có thể lưu bản sao để phục vụ công việc nhưng không được tự công bố bản sao đó thay thế nguồn.

Cần phân biệt ba câu hỏi:

1. **Ai quyết định?** Vai trò chịu trách nhiệm nghiệp vụ và người có thẩm quyền phê duyệt.
2. **Miền nào phát hành?** Nơi ghi nhận quyết định thành phiên bản nghiệp vụ có hiệu lực.
3. **Ai đã tiếp nhận?** Những bên tiêu thụ nào đã xác nhận sử dụng hoặc đánh dấu bản cũ không còn hiện hành.

Một thay đổi chỉ mới có câu trả lời cho câu hỏi thứ hai chưa có nghĩa mọi bên liên quan đã cập nhật. Ngược lại, nhiều bản sao cùng hiển thị một giá trị cũng không biến giá trị ấy thành hợp lệ nếu nguồn có thẩm quyền chưa phát hành.

### Thẩm quyền có thể thay đổi theo vòng đời

Trong mô hình giả lập:

- Lịch hẹn ở trạng thái đề nghị có thể được bộ phận đặt lịch điều chỉnh trong phạm vi được giao.
- Khi lịch hẹn đã gắn với lượt tiếp nhận, việc đổi liên kết phải qua trách nhiệm của miền quản lý lượt, không còn là sửa lịch đơn thuần.
- Bản kết quả đang chuẩn bị và bản đã phát hành chịu các điều kiện thay đổi khác nhau. Bản đã phát hành cần một phiên bản điều chỉnh có quan hệ với bản trước, không sửa âm thầm.
- Khi quyền quản trị một phạm vi chuyển sang bộ phận khác, phải xác định mốc hiệu lực, phạm vi chuyển và các yêu cầu đang chờ. Không để hai bên đồng thời tự coi mình là nơi phát hành cuối cùng.

Chuyển chủ sở hữu nghiệp vụ không phải là xóa lịch sử người đã chịu trách nhiệm. Những quyết định cũ vẫn cần quy về vai trò và thẩm quyền có hiệu lực tại thời điểm quyết định.

## 5. Ma trận thẩm quyền mẫu cho liên thông dữ liệu

Đây là phương án thiết kế giả lập để thảo luận, không phải một cấu trúc tổ chức bắt buộc cho mọi cơ sở y tế.

| Nhóm thông tin | Chủ sở hữu nghiệp vụ giả lập | Miền được phát hành thay đổi | Bên có thể đề nghị | Ranh giới không được vượt |
|---|---|---|---|---|
| Tham chiếu định danh và liên kết hồ sơ | Vai trò quản trị danh tính nghiệp vụ | Miền quản trị hồ sơ người bệnh | Tiếp nhận, bộ phận phát hiện trùng | Không tự sửa lịch sử chỉ định, kết quả hay chi phí khi gộp |
| Trạng thái và liên kết của lịch hẹn | Vai trò điều phối tiếp nhận | Miền đặt lịch | Người phụ trách lịch, tiếp nhận | Không tạo một lượt thực tế chỉ vì lịch đã xác nhận |
| Trạng thái và liên kết của lượt khám | Vai trò quản lý tiếp nhận | Miền quản lý lượt | Điều phối, đơn vị liên quan trong lượt | Không dùng thay đổi lượt để xóa trách nhiệm của đối tượng con |
| Trạng thái nghiệp vụ của chỉ định dịch vụ | Vai trò quản lý yêu cầu dịch vụ | Miền quản lý chỉ định | Bộ phận được giao theo dõi yêu cầu | Không sửa bản kết quả đã phát hành hoặc bản ghi chi phí độc lập |
| Trạng thái phát hành, mã phiên bản và quan hệ thay thế của kết quả | Vai trò quản lý phát hành kết quả được phân công | Miền phát hành kết quả | Bên phát hiện sai lệch, bộ phận phụ trách phát hành | Nơi hiển thị bản sao không tự sửa nguồn; không diễn giải nội dung chuyên môn |
| Phân bổ trách nhiệm chi phí cho từng bên | Vai trò quản trị trách nhiệm viện phí | Miền ghi nhận trách nhiệm chi phí | Bộ phận xác minh phạm vi nghĩa vụ | Không tự xác nhận việc thực hiện, hủy hay thay thế kết quả |
| Căn cứ và trạng thái xác minh quyền lợi của bên liên quan | Vai trò quản trị quyền lợi được giao | Miền quản lý quyền lợi | Bộ phận đối soát quyền lợi | Không tự thay kết luận của bên có thẩm quyền xác nhận quyền lợi |
| Phạm vi xem, đề nghị và cập nhật | Vai trò quản trị quyền truy cập theo nghiệp vụ | Miền quản trị quyền | Chủ sở hữu nghiệp vụ đề xuất theo phạm vi | Sở hữu nghiệp vụ không có nghĩa tự mở thêm quyền cho bản thân |

Ma trận phải được cụ thể hóa bằng các trường nghiệp vụ thực sự cần quản lý. Không nên gom “mọi thông tin của đối tượng” vào một dòng nếu các nhóm thông tin có chủ thể chịu trách nhiệm khác nhau.

### Những câu hỏi cần chốt cho mỗi dòng

- Người dùng đang **xem**, **gửi đề nghị**, **phê duyệt**, **phát hành** hay **đánh dấu bản sao đã cập nhật**?
- Thay đổi có hiệu lực khi nào, đối với đối tượng và phiên bản nào?
- Điều kiện nào yêu cầu xác nhận độc lập?
- Những đối tượng nào chỉ cần được thông báo, những đối tượng nào phải chờ đối soát?
- Khi không xác định được chủ thể có thẩm quyền, công việc được giữ ở trạng thái chờ nào và vai trò nào chịu trách nhiệm xử lý?

## 6. Luồng thay đổi xuyên miền mà không sửa chéo

```mermaid
flowchart TD
    A[Phát hiện sai lệch tại bên sử dụng] --> B[Ghi nhận đề nghị bằng tham chiếu tối thiểu]
    B --> C[Xác định loại đối tượng và miền có thẩm quyền]
    C --> D{Đủ phạm vi và căn cứ nghiệp vụ?}
    D -- Chưa đủ --> E[Giữ chờ và giao vai trò bổ sung]
    D -- Đủ --> F[Xem xét và phê duyệt theo mức ảnh hưởng]
    F --> G{Được chấp thuận?}
    G -- Không --> H[Đóng đề nghị với lý do có lưu vết]
    G -- Có --> I[Miền có thẩm quyền phát hành phiên bản mới]
    I --> J[Các bên liên quan tiếp nhận theo quyền]
    J --> K[Đối soát phiên bản và phạm vi ảnh hưởng]
    K --> L{Đủ xác nhận cần thiết?}
    L -- Chưa --> M[Theo dõi điểm chưa đồng bộ]
    L -- Đủ --> N[Đóng thay đổi về mặt vận hành]
```

### 6.1. Tiếp nhận đề nghị

Một đề nghị không cần sao chép toàn bộ hồ sơ. Thông tin nghiệp vụ tối thiểu gồm mã đề nghị, mã đối tượng, phiên bản đang được viện dẫn, loại sai lệch, lý do nghiệp vụ và vai trò chịu trách nhiệm xem xét. Chỉ các vai trò được phép mới được tiếp cận căn cứ bổ sung cần thiết.

Không chuyển bản kết quả hoặc hồ sơ người bệnh nguyên vẹn sang một nhóm rộng chỉ để chứng minh “có lỗi”. Bên tiếp nhận đề nghị cũng không được mở rộng quyền xem của mình chỉ vì đã nhận mã tham chiếu.

### 6.2. Kiểm tra thẩm quyền và trạng thái

Người xét duyệt cần biết đề nghị tác động vào nhóm thông tin nào, nguồn phát hành hiện tại là ai và đối tượng có đang ở trạng thái cho phép thay đổi hay không. Nếu đề nghị gộp nhiều mục thuộc nhiều chủ sở hữu, tách trách nhiệm quyết định cho từng mục nhưng giữ cùng quan hệ vụ việc để theo dõi.

Một phê duyệt gộp hồ sơ không thay thế phê duyệt điều chỉnh kết quả. Một phê duyệt hủy dịch vụ không thay thế xác nhận phân bổ lại trách nhiệm chi phí.

### 6.3. Phát hành và truyền đạt thay đổi

Miền có thẩm quyền phát hành phiên bản mới, chỉ rõ phiên bản trước được thay thế hay vẫn còn giá trị lịch sử. Bên tiêu thụ nhận thông tin theo quyền của mình: một đơn vị chỉ cần biết bản cũ hết hiệu lực không nhất thiết được xem toàn bộ nội dung bản mới.

Các bên liên quan phải phân biệt:

- **Đã phát hành tại nguồn:** quyết định nghiệp vụ đã được ghi nhận ở miền có thẩm quyền.
- **Đã tiếp nhận tại nơi dùng:** nơi sử dụng đã ghi nhận thông tin phiên bản mới.
- **Đã hoàn tất ảnh hưởng:** những công việc phụ thuộc đã được rà soát và xác nhận theo phạm vi.

Ba trạng thái này không nên gộp thành một dấu “đã đồng bộ”.

### 6.4. Đóng thay đổi

Đóng đề nghị sau khi có bằng chứng cho tiêu chí hoàn tất đã định trước. Nếu một bên chưa tiếp nhận, ghi rõ phạm vi chưa cập nhật và vai trò theo dõi. Không báo hoàn tất toàn bộ chỉ vì nơi phát hành đã xong phần việc của mình.

## 7. Phiên bản, nguồn gốc và quyền sửa lịch sử

Một thay đổi cần trả lời được “đã thay cái gì, do ai có thẩm quyền quyết định, thay cho phiên bản nào và các bên đang dùng phiên bản nào”. Không cần đưa nội dung nhạy cảm vào bản ghi theo dõi để trả lời những câu hỏi đó.

| Thành phần dấu vết nghiệp vụ | Ý nghĩa |
|---|---|
| Mã đối tượng bất biến | Giữ khả năng nhận diện đối tượng qua nhiều thay đổi |
| Mã phiên bản | Phân biệt các trạng thái đã được phát hành |
| Quan hệ với phiên bản trước | Thể hiện thay thế, điều chỉnh hoặc rút lại theo quy tắc đã định |
| Tham chiếu quyết định | Chỉ đến quyết định có thẩm quyền, không chứa nội dung nhạy cảm trong mã |
| Vai trò đề nghị và phê duyệt | Làm rõ trách nhiệm, không gán mọi hành động cho “hệ thống” |
| Miền phát hành | Xác định nguồn được phép công bố thay đổi |
| Trạng thái tiếp nhận của các bên | Nhận diện nơi còn sử dụng phiên bản trước |

### Bốn nguyên tắc thiết kế

1. **Bản cũ không biến mất khỏi dấu vết được phép lưu.** Bản mới thay đổi trạng thái hiện hành nhưng vẫn giữ quan hệ với bản trước theo quy chế lưu giữ áp dụng.
2. **Tham chiếu cũ vẫn giải thích được.** Nếu hai hồ sơ được gộp, mã trước gộp cần còn khả năng truy vết theo quyền; không để chỉ định hoặc kết quả trở thành đối tượng không rõ nguồn gốc.
3. **Không sửa đối tượng con bằng một quyết định dành cho đối tượng cha.** Thay đổi liên kết hồ sơ cần được tách khỏi thay đổi nội dung hoặc trạng thái các đối tượng liên quan.
4. **Quyền xem lịch sử được kiểm soát riêng.** Lưu lịch sử không có nghĩa tất cả người sử dụng được xem mọi phiên bản.

Một bên tiêu thụ đang giữ bản cũ không được tự đặt mã phiên bản mới để trông như đã cập nhật. Khi chưa xác minh được tính hiện hành, bên đó phải biểu thị trạng thái cần kiểm tra theo quy trình nghiệp vụ, thay vì khẳng định thông tin đang là bản có hiệu lực.

Để đối chiếu khái niệm nguồn gốc, HL7 mô tả việc theo dõi hoạt động tạo hoặc sửa một phiên bản cùng các chủ thể liên quan; W3C phân biệt thực thể, hoạt động và chủ thể chịu trách nhiệm. Bài chỉ vận dụng lớp khái niệm này để kiểm chứng dấu vết nghiệp vụ, không trình bày cách tích hợp kỹ thuật. [HL7 FHIR R4 Provenance, Scope and Usage](https://hl7.org/fhir/R4/provenance.html), [W3C PROV-DM, Core Structures](https://www.w3.org/TR/prov-dm/).

## 8. Sản phẩm mẫu: một vụ việc, nhiều chủ thể chịu trách nhiệm

### 8.1. Dữ kiện giả lập

Cơ sở giả lập **Đơn vị M** dùng các miền trách nhiệm ở mục 5. Chỉ dùng mã tham chiếu mờ, không có tên, số liên hệ, định danh thật hoặc nội dung chuyên môn.

| Tham chiếu | Dữ kiện ban đầu |
|---|---|
| HS-A, HS-B | Hai hồ sơ bị nghi trùng; chưa có quyết định xác nhận cùng một hồ sơ nghiệp vụ |
| LH-A, LH-B | Hai lịch hẹn có dấu hiệu trùng nhu cầu; LH-A đã liên kết với LK-A |
| LK-A | Một lượt tiếp nhận đã được ghi nhận; không được tạo thêm chỉ vì có LH-B |
| CD-A | Một chỉ định dịch vụ gắn với LK-A, đang có đề nghị hủy nghiệp vụ |
| CP-A | Bản ghi trách nhiệm chi phí liên quan CD-A; có tham chiếu ghi nhận thu trước đó, không đưa chi tiết giao dịch vào bài |
| KQ-A | Một kết quả thuộc chỉ định độc lập CD-B của LK-A; phiên bản KQ-A.1 đã phát hành |
| YC-A | Vụ việc tập hợp các đề nghị xử lý liên quan, không phải giấy phép sửa mọi đối tượng |

KQ-A không thuộc CD-A. Phân biệt này tránh suy diễn rằng hủy một dịch vụ đồng nghĩa rút lại mọi kết quả của lượt.

Đối với CP-A, trách nhiệm ban đầu được ghi nhận cho **Bên A** và **Bên B**. Đề nghị hủy CD-A làm phát sinh nhu cầu xác minh lại phần trách nhiệm của hai bên. Bài không giả định bên nào đương nhiên được miễn hoặc phải nhận thêm nghĩa vụ. Chủ sở hữu trách nhiệm viện phí phải ghi rõ kết luận cho từng bên và phiên bản căn cứ trước khi đóng phần việc đó.

### 8.2. Phân rã vụ việc theo thẩm quyền

| Nhánh | Bên được quyết định trong mô hình giả lập | Kết quả cần có | Việc không được làm thay |
|---|---|---|---|
| Nghi trùng HS-A và HS-B | Vai trò quản trị danh tính nghiệp vụ, có phê duyệt độc lập | Quyết định chấp thuận hoặc bác gộp và quan hệ tham chiếu rõ ràng | Không cho bộ phận phát hiện trùng tự xóa HS-B |
| Nghi trùng LH-A và LH-B | Vai trò điều phối tiếp nhận | Quyết định lịch nào được giữ, lịch nào được đóng theo lý do, bảo toàn liên kết LK-A | Không tự tạo LK-B để hợp thức hóa lịch trùng |
| Đề nghị hủy CD-A | Vai trò quản lý yêu cầu dịch vụ | Trạng thái hủy được quyết định theo vòng đời và căn cứ nghiệp vụ | Không tự sửa CP-A hoặc KQ-A |
| Xem lại trách nhiệm CP-A | Vai trò quản trị trách nhiệm viện phí | Kết luận phiên bản mới về phần trách nhiệm của Bên A, Bên B hoặc trạng thái còn chờ xác minh | Không coi hủy CD-A là bằng chứng mọi nghĩa vụ đã kết thúc |
| Điều chỉnh KQ-A.1 | Vai trò quản lý phát hành kết quả được phân công | Quyết định có thẩm quyền và quan hệ giữa KQ-A.1 với KQ-A.2 nếu được chấp thuận | Không cho nơi hiển thị bản sao tự sửa kết quả |

### 8.3. Diễn biến xử lý được chấp thuận

Giả sử các đề nghị được xem xét và chấp thuận trong đúng phạm vi:

1. YC-A được tách thành các nhánh trách nhiệm. Các bên chỉ nhận tham chiếu cần thiết cho nhánh của mình.
2. Quyết định gộp hồ sơ xác nhận HS-A là tham chiếu hiện hành; HS-B giữ quan hệ lịch sử với HS-A theo quyền được phép xem. LK-A và các đối tượng liên quan còn truy được nguồn trước gộp.
3. Miền đặt lịch đóng LH-B theo lý do trùng đã được xác nhận. LH-A vẫn liên kết LK-A. Không phát sinh lượt mới.
4. Miền quản lý chỉ định phát hành trạng thái mới của CD-A sau khi điều kiện hủy đã được xác nhận. Việc này chỉ giải quyết vòng đời dịch vụ của CD-A.
5. Miền trách nhiệm chi phí xét riêng CP-A. Phiên bản CP-A.2 chỉ được coi là hoàn tất khi phần trách nhiệm của từng bên và căn cứ liên quan đã rõ. Nếu chưa rõ, giữ trạng thái chờ xác minh thay vì tự gán nghĩa vụ về một bên. Không có giao dịch tiền nào được thực hiện trong tình huống học tập.
6. Với CD-B, miền phát hành kết quả ghi nhận KQ-A.2 thay thế KQ-A.1 sau phê duyệt hợp lệ. Bài chỉ theo dõi trạng thái và quan hệ phiên bản, không đề cập nội dung kết quả.
7. Mỗi bên tiêu thụ xác nhận phạm vi đã tiếp nhận. YC-A chỉ đóng toàn bộ khi các nhánh bắt buộc đáp ứng tiêu chí hoàn tất; nếu chưa, từng nhánh có trạng thái riêng.

### 8.4. Tiêu chí chấp nhận của tình huống

- Quyết định gộp có người phê duyệt đúng thẩm quyền; các tham chiếu trước gộp còn giải thích được theo phạm vi truy cập được phép.
- LH-B được giải quyết mà không làm phát sinh thêm lượt tiếp nhận cho cùng nhu cầu giả lập.
- Trạng thái CD-A không bị dùng để tự sửa KQ-A, vì KQ-A thuộc CD-B.
- Trạng thái trách nhiệm chi phí của Bên A và Bên B được ghi nhận riêng; không suy ra kết luận từ thao tác của miền khác.
- KQ-A.1 không bị sửa âm thầm; nếu có KQ-A.2, quan hệ thay thế và quyết định liên quan đều rõ.
- Một bên có quyền xem lịch hẹn không vì YC-A mà được xem hoặc điều chỉnh kết quả.
- Báo cáo tiến độ phân biệt được nguồn đã phát hành, nơi dùng đã tiếp nhận và ảnh hưởng đã hoàn tất.

### 8.5. Các nhánh không được chấp thuận ngay

**Chưa đủ căn cứ gộp hồ sơ:** giữ HS-A và HS-B độc lập ở trạng thái chờ xác minh. Không tự chuyển toàn bộ đối tượng con sang một hồ sơ chỉ để giảm số bản ghi nghi trùng.

**KQ-A đã có phiên bản khác ngoài bản được viện dẫn:** phải xem xét lại đề nghị theo phiên bản hiện hành và quan hệ lịch sử. Không coi phê duyệt nhắm vào KQ-A.1 là giấy phép ghi đè một phiên bản được phát hành sau đó.

**Bên tiêu thụ chưa cập nhật:** ghi nhận nơi đó đang chờ tiếp nhận phiên bản. Không cấp thêm quyền truy cập hoặc sửa dữ liệu cục bộ để che trạng thái chậm cập nhật.

**CP-A còn tranh chấp trách nhiệm:** có thể ghi nhận nhánh hủy dịch vụ đã xong nhưng nhánh trách nhiệm chi phí chưa xong. Người điều phối chịu trách nhiệm theo dõi, không tự quyết thay chủ sở hữu từng miền.

### 8.6. Sản phẩm bàn giao hoàn chỉnh tại một mốc kiểm tra

Chọn mốc kiểm tra sau diễn biến mục 8.3 với hai điều kiện được nêu rõ: **CP-A chưa có kết luận trách nhiệm sau hủy**, và **bên tiêu thụ S còn viện dẫn KQ-A.1**. Các bên cần xác nhận ở nhánh hồ sơ, lịch và chỉ định đã hoàn thành phần tiếp nhận của mình. S chỉ được biết mã và trạng thái phiên bản cần thiết cho nhiệm vụ; không giả định S được xem nội dung kết quả. Đây là bản chốt trạng thái nghiệp vụ, không phải biểu mẫu chứa hồ sơ thật.

| Nhánh của YC-A | Quyết định và đầu ra tại mốc kiểm tra | Chủ thể chịu trách nhiệm phần còn lại | Kết luận nghiệm thu nhánh |
|---|---|---|---|
| HS-A, HS-B | Quyết định gộp được phê duyệt độc lập; HS-A là tham chiếu hiện hành, HS-B giữ quan hệ lịch sử; liên kết LK-A còn giải thích được | Vai trò quản trị danh tính tiếp tục chịu trách nhiệm giải thích quyết định đã phát hành | Hoàn tất trong phạm vi gộp và tiếp nhận liên kết |
| LH-A, LH-B, LK-A | LH-A giữ liên kết LK-A; LH-B đóng với lý do trùng được xác nhận; chỉ có LK-A cho nhu cầu này | Vai trò điều phối tiếp nhận | Hoàn tất, không phát sinh lượt mới |
| CD-A | Trạng thái hủy đã được miền chỉ định phát hành đúng thẩm quyền; không tác động vào CD-B | Vai trò quản lý yêu cầu dịch vụ | Hoàn tất riêng nhánh vòng đời CD-A |
| CP-A | Trạng thái chờ xác minh; phần trách nhiệm sau hủy của Bên A: chưa chốt; của Bên B: chưa chốt; CP-A.2 chưa đủ điều kiện phát hành | Vai trò quản trị trách nhiệm viện phí làm rõ kết luận và căn cứ cho từng bên | Chưa hoàn tất; không suy ra miễn nghĩa vụ hoặc hoàn tất hoàn trả |
| KQ-A thuộc CD-B | KQ-A.2 đã phát hành có phê duyệt, thay thế KQ-A.1; S vẫn đang chờ tiếp nhận quan hệ phiên bản mới | Miền phát hành chịu trách nhiệm quyết định; S chịu trách nhiệm xác nhận tiếp nhận theo quyền | Nguồn đã xong, nhánh ảnh hưởng chưa hoàn tất |
| Tổng YC-A | Giữ trạng thái đang xử lý; chỉ rõ hai điểm chờ là CP-A và xác nhận của S | Người điều phối theo dõi, không quyết định thay hai miền | Không được đóng toàn vụ việc |

**Bốn điểm phân tích thiết kế:**

1. **Đơn vị nghiệm thu là nhánh trách nhiệm, không phải một nút “xong”.** Cách này giữ được kết quả hủy CD-A đã hợp lệ mà vẫn thể hiện việc CP-A chưa có kết luận; không buộc sửa lại nhánh đúng để phản ánh nhánh chậm.
2. **Tách quyết định khỏi tiếp nhận.** KQ-A.2 có hiệu lực tại nguồn không phải bằng chứng S đã cập nhật; vì vậy trạng thái nguồn và trạng thái ảnh hưởng được ghi riêng.
3. **Không suy diễn quyền theo quan hệ cha–con.** HS-A là tham chiếu hiện hành không cho phép chủ sở hữu hồ sơ sửa KQ-A; CD-A hủy không làm mất KQ-A thuộc CD-B.
4. **Căn cứ cho từng bên phải đầy đủ trước khi kết luận CP-A.** Ghi rõ hai phần chưa chốt thay vì tự chuyển nghĩa vụ sang Bên A hoặc Bên B. Mã vụ việc chung chỉ liên kết công việc, không mở rộng quyền xem hoặc quyền phát hành.

**Bộ tiêu chí Given–When–Then để bàn giao cho kiểm thử nghiệp vụ:**

| Mã | Cho trước | Khi | Thì phải quan sát được |
|---|---|---|---|
| NT-1 | Quyết định gộp hợp lệ cho HS-A và HS-B đã được phát hành | Rà soát liên kết của LK-A theo quyền | HS-A hiện hành và quan hệ trước gộp còn giải thích được; không xuất hiện quyền sửa kết quả từ quyết định gộp |
| NT-2 | LH-A đã liên kết LK-A và LH-B được xác nhận trùng | Nghiệm thu nhánh lịch | LH-B đóng đúng lý do, LH-A vẫn gắn LK-A, không có lượt bổ sung cho cùng nhu cầu |
| NT-3 | CD-A đã hủy nhưng trách nhiệm CP-A của hai bên chưa chốt | Đề nghị đóng YC-A | Chỉ nhánh CD-A được coi hoàn tất; CP-A và YC-A còn mở, không phát sinh kết luận nghĩa vụ hay giao dịch tiền |
| NT-4 | KQ-A.2 hợp lệ đã thay KQ-A.1, S chưa xác nhận tiếp nhận | Tổng hợp tiến độ | Nguồn được ghi đã phát hành; S được ghi chờ tiếp nhận; không báo đồng bộ toàn bộ và không cấp thêm quyền cho S |
| NT-5 | Đề nghị điều chỉnh viện dẫn KQ-A.1 nhưng nguồn đã có phiên bản hiện hành khác | Xét điều kiện phát hành tiếp | Đề nghị quay lại rà soát căn cứ và phiên bản; không dùng phê duyệt cũ để ghi đè phiên bản khác |

Đầu-cuối của ca được khép lại ở **quyết định bàn giao có điều kiện**: những nhánh đã đủ bằng chứng được nghiệm thu riêng, hai điểm chờ có chủ thể theo dõi và điều kiện đóng rõ ràng. Muốn đóng YC-A cần kết luận hợp lệ cho từng bên của CP-A, các xác nhận tiếp nhận bắt buộc và kiểm chứng không còn ảnh hưởng chưa hoàn tất; bài không tự tạo những bằng chứng còn thiếu.

## 9. Xử lý tranh chấp nguồn và thay đổi chủ thể chịu trách nhiệm

### Hai miền cùng cho rằng mình được sửa

Đừng chọn miền được cập nhật gần nhất hoặc được nhiều người dùng hơn. Cần đối chiếu danh mục thẩm quyền đã được thống nhất cho loại đối tượng, nhóm thông tin và trạng thái đó. Nếu danh mục chưa rõ, giữ đề nghị ở trạng thái chờ quyết định của vai trò điều phối quản trị đã được chỉ định.

Quyết định giải quyết tranh chấp cần nêu rõ phạm vi, mốc hiệu lực và cách xử lý các đề nghị đang mở. Không dùng một quyết định cho nhóm thông tin này để mở rộng sang nhóm khác.

### Miền nguồn tạm thời chưa xử lý được

Bên tiêu thụ không tự biến thành nguồn thay thế. Có thể tiếp nhận phản ánh và chỉ rõ phần đang chờ xử lý theo quy trình đã phê duyệt. Bài không mặc định tồn tại quyền sửa ngoại lệ. Nếu cơ sở xây dựng cơ chế ủy quyền tạm thời, cơ chế đó phải định rõ phạm vi, thời hạn, người chấp thuận và cách đối soát khi kết thúc.

### Chuyển giao trách nhiệm lâu dài

Một bàn giao nghiệp vụ cần nêu:

- Loại đối tượng và nhóm thông tin được chuyển, cùng những phần không chuyển.
- Ai xử lý đề nghị đang mở, ai chịu trách nhiệm giải thích lịch sử trước bàn giao.
- Mốc hiệu lực của bên tiếp nhận và thời điểm bên cũ ngừng phát hành thay đổi trong phạm vi chuyển giao.
- Cách xác nhận các bên tiêu thụ đã biết nguồn có thẩm quyền mới.
- Quyền truy cập nào phải rà soát lại, không mặc định sao chép toàn bộ quyền cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| “Bộ phận nào thấy sai thì sửa” | Nhiều bản cùng tự nhận đúng, không rõ ai chịu trách nhiệm | Cho phép gửi đề nghị; chỉ miền có thẩm quyền phát hành |
| Đồng nhất quyền xem với quyền cập nhật | Người dùng sửa vượt mục đích công việc | Tách quyền xem, đề nghị, phê duyệt và phát hành |
| Gán một chủ sở hữu cho toàn bộ hồ sơ tổng | Quyền sửa lan sang kết quả và trách nhiệm chi phí | Tách loại đối tượng và nhóm thông tin |
| Coi bản mới nhất ở bất kỳ nơi nào là bản chuẩn | Bản sao tự đặt phiên bản có thể được dùng như nguồn | Xác định miền phát hành và quan hệ phiên bản có hiệu lực |
| Gộp hồ sơ bằng cách xóa mã cũ | Mất giải thích cho các liên kết lịch sử | Giữ quan hệ tham chiếu và quyết định gộp theo quyền |
| Hủy dịch vụ rồi coi mọi nhánh đã xong | Bỏ sót việc xác minh trách nhiệm từng bên | Theo dõi riêng vòng đời dịch vụ và trách nhiệm chi phí |
| Chỉ lưu “hệ thống đã sửa” | Không rõ trách nhiệm quyết định | Ghi nhận vai trò, quyết định, phạm vi và phiên bản |
| Cho mọi bên xem lịch sử vì cần kiểm tra | Phạm vi truy cập bị mở rộng không cần thiết | Chỉ cung cấp tham chiếu hoặc phần thông tin cần thiết theo quyền |
| Đánh dấu đồng bộ ngay sau phát hành | Không nhận diện bản cũ còn đang được dùng | Tách xác nhận nguồn, tiếp nhận và hoàn tất ảnh hưởng |

## Bài thực hành

### Bài 1: xác định đúng nơi sửa

Một nơi hiển thị đang có KQ-Z.1. Miền phát hành kết quả đã có KQ-Z.2 được phê duyệt thay thế. Nhân viên tại nơi hiển thị chỉ có vai trò tiêu thụ và thấy thông tin phiên bản chưa cập nhật.

Hãy xác định: ai được phát hành thay đổi, nơi hiển thị được làm gì, điều gì còn thiếu để báo hoàn tất và thông tin tối thiểu nào cần có trong phản ánh? Không đề xuất đường dẫn truy cập hoặc thao tác kỹ thuật.

### Bài 2: tách trách nhiệm của hai đối tượng

CD-Z đã có quyết định hủy hợp lệ. CP-Z còn chờ xác minh phần trách nhiệm của Bên C và Bên D. Người điều phối muốn đánh dấu vụ việc “xong” để không còn mục chờ.

Hãy chỉ ra trạng thái riêng của từng nhánh, vai trò phải quyết định bước còn lại và một tiêu chí để đóng toàn bộ vụ việc. Không giả định nghĩa vụ của bên nào tự hết khi dịch vụ bị hủy.

### Bài 3: thẩm quyền theo nhóm thông tin

Một bộ phận được giao quản lý lịch hẹn nhưng đề nghị được sửa cả liên kết hồ sơ của lượt đã tiếp nhận và trạng thái phát hành kết quả để “đồng bộ nhanh”.

Lập ba dòng ma trận thẩm quyền cho ba nhóm thông tin liên quan. Với mỗi dòng, ghi bên được đề nghị, miền được phát hành, điều kiện cần và ranh giới quyền.

### Bài 4: thiết kế bàn giao và xử lý đề nghị đang mở

Trong ca độc lập này, miền M đang chịu trách nhiệm phát hành trạng thái liên kết lượt. Quyết định bàn giao hợp lệ chỉ chuyển **nhóm thông tin liên kết lượt** sang miền N tại mốc hiệu lực E; không chuyển quyền phát hành kết quả. Đề nghị YC-T viện dẫn phiên bản LK-T.1 vẫn chờ phê duyệt, trong khi phiên bản hiện hành ở nguồn là LK-T.2. Bên tiêu thụ P chưa biết quyết định bàn giao. M và N đều muốn nhận quyền phát hành cho YC-T.

Hãy lập bảng quyết định gồm ít nhất năm dòng: nguồn có thẩm quyền trước E, nguồn có thẩm quyền từ E, cách xử lý YC-T đang mở, xác nhận cần có từ P và phạm vi tuyệt đối không được chuyển. Viết thêm hai tiêu chí Given–When–Then để bác bỏ việc hai miền cùng phát hành sau E và việc dùng căn cứ LK-T.1 chưa được rà soát để thay phiên bản hiện hành. Không giả định một phê duyệt cũ vẫn đủ hiệu lực cho phiên bản khác.

## Câu hỏi tự kiểm tra

1. Chủ sở hữu nghiệp vụ khác đơn vị lưu giữ dữ liệu ở điểm nào khi quyết định ý nghĩa của một thay đổi?
2. Vì sao quyền gửi đề nghị không đủ để phát hành phiên bản có hiệu lực?
3. Nhiều bản sao cùng hiển thị một giá trị có chứng minh giá trị đó được nguồn có thẩm quyền chấp thuận không? Vì sao?
4. Ghi nhận nguồn gốc phiên bản có tự chứng minh người phát hành đã đúng thẩm quyền không?
5. Điều gì sai nếu chỉ dùng một cờ “đã đồng bộ” cho cả phát hành tại nguồn, tiếp nhận và hoàn tất ảnh hưởng?
6. Khi người phê duyệt được xem căn cứ của một nhánh, họ có đương nhiên được xem toàn bộ lịch sử kết quả của lượt không? Giải thích theo phạm vi công việc.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

**Bài 1.** Quyền phát hành vẫn ở miền kết quả. Nơi hiển thị ghi nhận chênh lệch, tiếp nhận trạng thái phiên bản theo quyền và xác nhận lại; không sửa nguồn hoặc tự tạo phiên bản thay thế. Phản ánh cần mã KQ-Z, bản đang dùng KQ-Z.1, bản nguồn được viện dẫn KQ-Z.2, lý do chênh lệch phiên bản và vai trò xem xét; không cần nội dung kết quả. Chưa được báo hoàn tất khi thiếu xác nhận tiếp nhận và rà soát ảnh hưởng bắt buộc, vì phát hành ở nguồn không chứng minh nơi dùng đã cập nhật.

**Bài 2.** Nhánh vòng đời CD-Z có thể hoàn tất, nhánh CP-Z vẫn chờ. Vai trò quản trị trách nhiệm viện phí phải làm rõ phần trách nhiệm của Bên C và Bên D theo căn cứ hợp lệ. Người điều phối theo dõi điểm chờ, không tự quyết thay. Chỉ đóng toàn bộ khi tiêu chí của cả hai nhánh đều đạt, phần trách nhiệm từng bên đã rõ và các bên cần thiết đã tiếp nhận. Lý do là quyết định hủy không đồng thời quyết định trách nhiệm chi phí.

**Bài 3.** Ba dòng ma trận gợi ý:

| Nhóm thông tin | Bên được đề nghị | Miền được phát hành | Điều kiện cần | Ranh giới |
|---|---|---|---|---|
| Trạng thái hoặc liên kết lịch hẹn | Bộ phận lịch được giao hoặc tiếp nhận theo phạm vi | Miền đặt lịch | Kiểm tra trạng thái lịch và liên kết lượt đang có; phần tác động sang lượt cần quyết định đúng miền | Không tạo lượt mới hoặc sửa kết quả để khớp lịch |
| Liên kết hồ sơ của lượt đã tiếp nhận | Bộ phận lịch phản ánh sai lệch; vai trò quản lý lượt xem xét | Miền quản lý lượt | Căn cứ liên kết hợp lệ và phê duyệt theo mức ảnh hưởng; nếu liên quan gộp hồ sơ phải có quyết định gộp riêng | Không coi quyền quản lý lịch là quyền sửa liên kết lượt; không tự xóa nguồn gốc trước gộp |
| Trạng thái phát hành kết quả | Bộ phận phát hiện sai lệch gửi đề nghị theo quyền | Miền phát hành kết quả | Xác định phiên bản được viện dẫn, phiên bản hiện hành và quyết định phê duyệt phù hợp | Không sửa bản đã phát hành âm thầm hoặc cấp quyền phát hành cho nơi hiển thị |

Ba miền phải tách biệt vì mỗi dòng thay đổi một đối tượng hoặc nhóm thông tin khác nhau; “đồng bộ nhanh” không tạo ra thẩm quyền mới.

**Bài 4.** Bảng bàn giao phải giữ một nguồn có thẩm quyền trong mỗi phạm vi hiệu lực:

| Phạm vi quyết định | Kết luận gợi ý | Vì sao |
|---|---|---|
| Trước E | M chịu trách nhiệm phát hành nhóm liên kết lượt | Quyết định chuyển giao chưa có hiệu lực |
| Từ E | N chịu trách nhiệm phát hành nhóm liên kết lượt, M ngừng phát hành nhóm này | Tránh hai nguồn đồng thời; lịch sử của M vẫn được quy trách nhiệm đúng mốc |
| YC-T đang mở | Giao N tiếp nhận từ E, giữ tham chiếu lịch sử của M; rà soát lại căn cứ LK-T.1 so với LK-T.2 trước khi quyết định | Bàn giao không làm phê duyệt cho bản cũ tự mở rộng sang bản hiện hành |
| Xác nhận từ P | P xác nhận đã biết N là nguồn từ E và biết trạng thái YC-T theo phạm vi được phép; nếu chưa xác nhận thì theo dõi điểm chờ | Biết nguồn mới và hoàn tất ảnh hưởng khác với việc quyết định bàn giao đã ban hành |
| Phạm vi không chuyển | Quyền phát hành kết quả và quyền xem ngoài nhiệm vụ không thuộc quyết định này | Chuyển một nhóm thông tin không chuyển mọi quyền của lượt |

- **Tiêu chí 1:** Cho trước mốc E đã có hiệu lực; khi M và N cùng đề nghị phát hành thay đổi nhóm liên kết lượt; thì chỉ N được xem xét phát hành đúng phạm vi, đề nghị của M không được coi là quyết định nguồn, và tranh chấp còn được lưu vết. Điều này kiểm chứng ranh giới bàn giao thay vì chọn bên gửi trước.
- **Tiêu chí 2:** Cho trước YC-T còn viện dẫn LK-T.1 nhưng nguồn hiện hành là LK-T.2; khi N tiếp nhận YC-T; thì phải rà soát lại căn cứ, phạm vi và điều kiện phê duyệt trước khi phát hành thay đổi tiếp. Không lấy việc được bàn giao làm bằng chứng đủ căn cứ sửa phiên bản mới.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Chủ sở hữu nghiệp vụ quyết định ý nghĩa, chất lượng và điều kiện thay đổi trong phạm vi được giao; đơn vị lưu giữ chịu trách nhiệm lưu giữ theo phân công. Việc giữ dữ liệu không tự tạo quyền quyết định nghiệp vụ.
2. Đề nghị chỉ đưa sai lệch vào xem xét. Phát hành cần đúng nhóm thông tin, trạng thái, miền và căn cứ quyết định; tách hai vai trò ngăn người phát hiện lỗi tự hợp thức hóa thay đổi vượt quyền.
3. Không. Các bản sao có thể cùng sao chép một giá trị chưa được chấp thuận; phải đối chiếu nguồn được giao thẩm quyền và quan hệ phiên bản có hiệu lực, không biểu quyết bằng số bản sao.
4. Không. Dấu vết có thể cho biết ai tham gia tạo hoặc sửa phiên bản nhưng còn phải đối chiếu thẩm quyền, phạm vi và quyết định hợp lệ. Có lịch sử không đồng nghĩa thay đổi đã được phép.
5. Một cờ che mất chỗ đang chờ: nguồn có thể đã phát hành nhưng nơi dùng còn bản cũ hoặc công việc phụ thuộc chưa được rà soát. Ba trạng thái phải tách để người điều phối không đóng vụ việc sớm.
6. Không. Quyền phê duyệt một nhánh chỉ cho tiếp cận căn cứ tối thiểu đã được cho phép của nhánh đó; lịch sử kết quả có phạm vi riêng. Việc cùng thuộc một lượt hoặc một vụ việc không mở rộng quyền xem.

</details>

## Checklist nghiệm thu

- [ ] Đã phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- [ ] Mỗi nhóm thông tin có một miền phát hành có thẩm quyền tại một thời điểm và phạm vi xác định.
- [ ] Chủ sở hữu nghiệp vụ không bị đồng nhất với đơn vị lưu trữ hoặc mọi người có quyền xem.
- [ ] Vai trò đề nghị, phê duyệt, cập nhật và tiếp nhận được mô tả riêng.
- [ ] Quy tắc thay đổi xét cả loại đối tượng, nhóm thông tin và trạng thái vòng đời.
- [ ] Gộp hồ sơ không xóa dấu vết và không tự sửa đối tượng thuộc miền khác.
- [ ] Điều chỉnh kết quả có quan hệ phiên bản rõ, không đưa nội dung chuyên môn vào bài phân tích.
- [ ] Hủy dịch vụ và xác minh trách nhiệm chi phí của từng bên có tiêu chí hoàn tất riêng.
- [ ] Thông báo thay đổi chỉ chia sẻ thông tin tối thiểu theo quyền.
- [ ] Có cách theo dõi bản cũ còn được dùng và các nhánh chưa hoàn tất.
- [ ] Bàn giao trách nhiệm chỉ rõ mốc hiệu lực, nhóm thông tin chuyển giao và bên xử lý đề nghị đang mở; không có hai nguồn cùng phát hành trong một phạm vi.
- [ ] Đề nghị viện dẫn bản cũ được rà soát lại với phiên bản hiện hành; dấu vết nguồn gốc không được dùng thay bằng chứng thẩm quyền.

## Kết luận

Liên thông dữ liệu không chỉ đưa thông tin từ nơi này sang nơi khác. Mô hình vận hành phải giữ được thẩm quyền: ai quyết định, miền nào phát hành, phiên bản nào có hiệu lực và bên nào đã tiếp nhận. Khi quyền sửa được phân theo đối tượng, nhóm thông tin và trạng thái, cơ sở giả lập có thể xử lý sai lệch mà không sửa chéo, mất nguồn gốc hoặc mở rộng quyền truy cập ngoài phạm vi công việc.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ tra cứu khái niệm trách nhiệm và nguồn gốc dữ liệu. Ma trận thẩm quyền, quy tắc phê duyệt độc lập và các quyết định trong ca là thiết kế giả lập của bài, không phải kết luận pháp lý hay cấu hình triển khai bắt buộc.

1. [HL7 FHIR R4 v4.0.1 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html). Tra cứu việc ghi nhận hoạt động tạo hoặc sửa phiên bản, chủ thể tham gia và nguồn gốc gắn với phiên bản; dùng đối chiếu mục 7 và nhánh điều chỉnh kết quả mà không đọc nội dung chuyên môn.
2. [W3C Recommendation — PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/). Tra cứu mục 2.1 về thực thể, hoạt động, chủ thể chịu trách nhiệm và mục 5.2 về quan hệ dẫn xuất, sửa đổi; giúp phân biệt lịch sử phiên bản với thẩm quyền chấp thuận thay đổi.
3. [NIST Privacy Framework 1.1 — Privacy Risk Management Practices, Risk management role assignments](https://www.nist.gov/privacy-framework/privacy-framework/appendix-d). Tra cứu cách làm rõ trách nhiệm giữa các bộ phận và lưu ý xung đột lợi ích khi kiêm nhiệm; dùng rà soát vai trò, phạm vi và bàn giao trách nhiệm của mô hình nghiệp vụ.
