# Ma trận sản phẩm và nghiệp vụ phục vụ để xác định phạm vi hệ thống

> Một sản phẩm đã có trong danh mục không có nghĩa mọi nghiệp vụ của nó đều nằm trong phạm vi hệ thống mới. Muốn chốt phạm vi đúng, phải nối từng sản phẩm và phiên bản với hành động nghiệp vụ, kết quả cần tạo, người có thẩm quyền, dữ liệu lịch sử và hệ thống chịu trách nhiệm; đặc biệt không bỏ quên hợp đồng cũ và yêu cầu quyền lợi đến sau khi ngừng bán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập ma trận sản phẩm × nghiệp vụ với các trạng thái hỗ trợ có nghĩa rõ ràng, thay vì chỉ đánh dấu có hoặc không.
- Tách phạm vi kinh doanh, phạm vi tự động hóa và phạm vi của một đợt triển khai để không coi nghiệp vụ ngoài hệ thống là không tồn tại.
- Xác định các phụ thuộc bắt buộc của phục vụ hợp đồng và giải quyết quyền lợi: phiên bản, chủ thể, chứng từ, hạn mức và thanh toán.
- Chỉ ra dữ liệu hoặc trách nhiệm vẫn phải kết nối dù một công đoạn được xử lý ở hệ thống khác hoặc bằng quy trình thủ công.
- Dùng tình huống hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ dùng một hạn mức để kiểm tra phạm vi có đủ đi đến kết quả cuối cùng không.
- Chuyển các ô đã chốt thành danh sách kết quả bàn giao và tiêu chí nghiệm thu kiểm chứng được.

Bài học tập trung vào phân tích nghiệp vụ bảo hiểm, không nhắc lại phương pháp BA cơ bản. Các mã sản phẩm, nhân vật, ngày tháng, công thức và số tiền trong ví dụ đều là giả định học tập. Chúng không mô tả một sản phẩm đang bán, không xác lập quyền lợi cho hợp đồng thật và không thay cho việc xác minh điều khoản áp dụng.

## 1. Một ô của ma trận phải trả lời được câu hỏi nghiệp vụ

### 1.1. Hai trục chính và các chiều không được bỏ mất

Trục hàng thường bắt đầu bằng sản phẩm, trục cột bằng nghiệp vụ phục vụ. Nhưng một hàng mang tên “sức khỏe” quá rộng nếu các phiên bản và chương trình khác nhau có quy tắc khác nhau. Một cột mang tên “bồi thường” cũng quá rộng nếu chưa biết hệ thống chỉ nhận hồ sơ hay còn xác định trách nhiệm, tính tiền, phê duyệt và thanh toán.

| Thành phần | Câu hỏi phải trả lời | Ví dụ dữ liệu phân biệt |
|---|---|---|
| Sản phẩm hoặc nhóm quyền lợi | Đang nói về cam kết nào? | `SK-CN`, `SK-NHOM`, `XE-TS` |
| Phiên bản và cấu hình đã tham gia | Quy tắc nào gắn với hợp đồng cụ thể? | V1, V2, kế hoạch, sản phẩm bổ sung |
| Nghiệp vụ | Hành động nào làm thay đổi trạng thái hoặc tạo quyết định? | Phát hành, thay đổi, bổ sung hồ sơ, giải quyết quyền lợi |
| Chủ thể và đối tượng | Ai yêu cầu, ai được bảo hiểm, ai được nhận? | Bên mua, thành viên, người thụ hưởng, tài sản |
| Thời điểm | Quy tắc và tư cách nào có hiệu lực khi nào? | Ngày sự kiện, ngày thay đổi, ngày thanh toán |
| Kênh và đơn vị xử lý | Nhận ở đâu, chuyển cho ai? | Cổng khách hàng, quầy, đối tác, nhóm chuyên trách |
| Mức hỗ trợ | Hệ thống thực hiện đến đâu? | Tự xử lý, kết nối, điều phối thủ công |
| Đợt triển khai | Khi nào kết quả này được đưa vào sử dụng? | Đợt 1, đợt 2, chưa chốt |

Không nhất thiết trải tất cả chiều thành một bảng khổng lồ. Có thể giữ bảng tổng quan và mở chi tiết theo mã ô. Điều quan trọng là mỗi kết luận về phạm vi phải truy được những chiều đã làm nó thay đổi.

### 1.2. “Hỗ trợ quyền lợi” không phải một kết quả duy nhất

Với yêu cầu quyền lợi, tối thiểu cần phân biệt các kết quả:

1. Đã tiếp nhận và cấp mã theo dõi.
2. Đã xác định đúng hợp đồng, người hoặc đối tượng và sự kiện.
3. Đã kiểm tra chứng từ, nhận diện phần thiếu hoặc trùng.
4. Đã chọn bộ điều khoản và phiên bản áp dụng.
5. Đã có kết quả đánh giá trách nhiệm và số tiền đề xuất.
6. Đã phê duyệt hoặc thông báo kết quả theo thẩm quyền.
7. Đã ghi nhận sử dụng hoặc giữ chỗ hạn mức theo quy tắc sản phẩm.
8. Đã thực hiện và đối soát thanh toán nếu có khoản phải trả.
9. Đã xử lý bổ sung, điều chỉnh, tra soát hoặc khiếu nại có liên kết lịch sử.

Hệ thống có thể chỉ làm một phần. Khi đó cần mô tả rõ điểm bàn giao và cách nhận kết quả trở lại. Không thể dùng một dấu “có” để ngầm gộp cả chín kết quả, cũng không thể dùng dấu “không” để phủ nhận nghĩa vụ phục vụ vẫn tồn tại.

Khung ICP của IAIS là tài liệu giám sát, không phải danh sách chức năng phần mềm. ICP 19 là một nguồn đối chiếu khi xem xét việc phục vụ và xử lý quyền lợi, nhưng phạm vi triển khai của dự án vẫn phải được xác nhận theo sản phẩm, hợp đồng và bối cảnh tổ chức. [Nguồn: IAIS — ICP and ComFrame Online Tool](https://www.iais.org/icp-online-tool/).

### 1.3. Ba phạm vi cần được ghi riêng

| Loại phạm vi | Ý nghĩa | Kết luận sai dễ xảy ra |
|---|---|---|
| Phạm vi nghiệp vụ của doanh nghiệp | Công việc và trách nhiệm thực tế cần thực hiện | “Không xây màn hình thì không cần xử lý” |
| Phạm vi hệ thống đang xét | Những kết quả hệ thống này tự tạo, điều phối hoặc nhận từ nơi khác | “Có kết nối tức là sở hữu mọi quy tắc bên ngoài” |
| Phạm vi của đợt phát hành | Phần được đưa vào hoạt động ở mốc triển khai cụ thể | “Chưa ở đợt 1 tức là không bao giờ làm” |

Một nghiệp vụ có thể thuộc hoạt động của doanh nghiệp, ngoài tự động hóa của hệ thống mới và được hỗ trợ qua một điểm bàn giao ngay trong đợt 1. Viết đủ ba lớp sẽ làm rõ điều đó mà không cần tranh luận bằng từ “in-scope” chung chung.

## 2. Thiết kế hàng, cột và ký hiệu có ý nghĩa

### 2.1. Xác định mức chi tiết của hàng

Có thể dùng các tầng sau để tránh nhầm một nhãn thương mại với một đơn vị xử lý:

```text
Nhóm sản phẩm
  → Sản phẩm
    → Phiên bản quy tắc
      → Chương trình hoặc kế hoạch
        → Quyền lợi chính, bổ sung và nhóm hạn mức
          → Cấu hình đã được phát hành cho hợp đồng hoặc thành viên
```

Không phải mọi sản phẩm đều có đủ các tầng này. Chỉ dùng những lớp tồn tại trong bộ tài liệu đã xác minh, không tự tạo cấp “gói” hay “rider” vì mẫu bảng có sẵn.

Một dấu hiệu cần tách hàng: hai cấu hình cùng tên nhưng khác cách định danh người tham gia, khác đơn vị khấu trừ, khác nguồn lịch sử hoặc khác hệ thống ra quyết định. Nếu chỉ khác câu chữ hiển thị, có thể chưa cần tách hàng; ghi thuộc tính và xác nhận phạm vi thay đổi thay vì nhân đôi mọi nghiệp vụ.

### 2.2. Cột theo kết quả, không theo tên phòng ban

Bảng sau là một danh sách khởi đầu cho việc khảo sát, không phải bộ quy trình bắt buộc cho mọi sản phẩm:

| Nhóm nghiệp vụ | Các cột có thể tách | Đầu ra bảo hiểm cần nhận diện |
|---|---|---|
| Tư vấn và kinh doanh mới | Minh họa, báo giá, đề nghị, thẩm định | Phương án, dữ kiện đề nghị, quyết định nhận bảo hiểm |
| Xác lập hợp đồng | Phát hành, xác nhận điều kiện hiệu lực | Cam kết đã phát hành và mốc áp dụng |
| Phí | Lập kỳ phí, thu, đối soát, xử lý sai lệch | Nghĩa vụ phí và giao dịch đã đối chiếu |
| Phục vụ hợp đồng | Đổi thông tin, đổi người, đổi quyền lợi, điều chỉnh | Yêu cầu, chấp thuận, phiên bản và lịch sử |
| Quyền lợi | Tiếp nhận, kiểm chứng, đánh giá, phê duyệt | Hồ sơ gốc, kết quả có căn cứ, số phải trả |
| Thanh toán | Xác minh người nhận, phát lệnh, đối soát, tra soát | Khoản phải trả và kết quả thực hiện |
| Tiếp tục hoặc kết thúc | Tái tục, hết hạn, chấm dứt, nghĩa vụ còn lại | Kỳ tiếp theo hoặc trạng thái ngừng bảo vệ với lịch sử còn dùng |
| Giải quyết vấn đề | Bổ sung, điều chỉnh, khiếu nại, mở lại | Quan hệ với quyết định trước và phần thay đổi được chấp thuận |

Tên phòng ban có thể ghi ở cột trách nhiệm phụ. Không dùng “phòng chăm sóc khách hàng” thay cho kết quả nghiệp vụ, vì một đơn vị có thể tiếp nhận nhiều loại yêu cầu nhưng không có thẩm quyền quyết định tất cả.

### 2.3. Bộ ký hiệu đề xuất

Một bộ ký hiệu tối giản cho bài toán này:

| Mã | Ý nghĩa | Thông tin phải kèm |
|---|---|---|
| `XL` | Hệ thống này xử lý và lưu kết quả nghiệp vụ đã chỉ rõ | Quy tắc, thẩm quyền, dữ liệu và tiêu chí nghiệm thu |
| `KN` | Kết nối hệ thống khác là nơi chịu trách nhiệm kết quả | Đích, dữ liệu gửi/nhận, trạng thái và cách xử lý lỗi |
| `TC` | Điều phối xử lý thủ công có kiểm soát | Người nhận việc, dữ liệu bàn giao, hạn theo dõi đã chốt, kết quả nhập lại |
| `KAD` | Không áp dụng cho đúng sản phẩm/ngữ cảnh đã chứng minh | Căn cứ, người xác nhận và phạm vi của kết luận |
| `HL` | Hoãn khỏi đợt đang xét, vẫn là nhu cầu còn tồn tại | Đợt dự kiến hoặc điều kiện xem xét lại, cách phục vụ tạm thời |
| `CXN` | Chưa xác nhận, chưa được phép coi là đã chốt | Câu hỏi, nguồn còn thiếu, người giải đáp và ảnh hưởng |

`XL` không tự có nghĩa là không có con người phê duyệt. `TC` không có nghĩa là cho phép ghi sổ hạn mức trong tệp riêng không kiểm soát. `KAD` không phải cách viết lịch sự của “để sau”. Những ý nghĩa này phải được thống nhất trước khi đếm số ô hỗ trợ.

Nếu một ô chứa `XL+KN`, hãy tách điểm cuối: hệ thống mới tiếp nhận và tính số đề xuất, hệ thống ngoài phát lệnh thanh toán. Nếu ô chứa `XL+TC`, xác định bước nào thủ công và ai có thể hoàn tất nó. Tránh dùng chuỗi ký hiệu dài để che một luồng chưa được mô tả.

## 3. Mở từng ô thành bản ghi phạm vi có thể bàn giao

### 3.1. Mẫu chi tiết một ô

| Trường | Nội dung cần có |
|---|---|
| Mã ô | Mã duy nhất, ví dụ `SK-V1-CLAIM-SUPP` |
| Ngữ cảnh | Sản phẩm, phiên bản, hợp đồng, quyền lợi, loại sự kiện hoặc giao dịch |
| Tác nhân | Người yêu cầu, người xử lý, người phê duyệt; không gộp với người nhận tiền |
| Điểm bắt đầu | Sự kiện kích hoạt hoặc đầu vào đã đủ để chuyển sang bước này |
| Kết quả kết thúc | Quyết định, phiên bản, khoản phải trả hoặc bàn giao nào đã được ghi nhận |
| Mức hỗ trợ | `XL`, `KN`, `TC`, `KAD`, `HL`, `CXN` với lý do |
| Nguồn quy tắc | Bộ điều khoản, phiên bản, quyết định sản phẩm, quy trình đã xác nhận |
| Dữ liệu bắt buộc | Khóa người/hợp đồng/sự kiện, lịch sử hiệu lực, chứng từ, khoản đã chi |
| Quyền sở hữu dữ liệu | Hệ thống nào giữ bản chuẩn và nơi nào chỉ có bản sao |
| Ngoại lệ | Thiếu tài liệu, xung đột phiên bản, yêu cầu trùng, nguồn ngoài chưa trả kết quả |
| Phụ thuộc | Năng lực phải sẵn sàng để hoàn thành ô, dù nằm ngoài hệ thống mới |
| Đợt triển khai | Mốc thực hiện và phương án phục vụ trong thời gian chuyển tiếp |
| Bằng chứng nghiệm thu | Dữ liệu đầu vào, kết quả kỳ vọng và dấu vết kiểm chứng |

Ở đây “bản chuẩn” là bản được thống nhất làm căn cứ cho loại dữ liệu đó; không có nghĩa một hệ thống phải giữ bản chuẩn của mọi thứ. Hệ thống hợp đồng có thể giữ lịch sử phát hành, hệ thống quyền lợi giữ quyết định, còn hệ thống thanh toán giữ trạng thái giao dịch. Phạm vi phải nối được ba nguồn thay vì sao chép rồi cho phép cả ba tự sửa cùng một sự thật.

### 3.2. Dữ liệu lịch sử là một phần của phạm vi

Một dự án có thể không nhận chức năng phát hành hợp đồng cũ, nhưng vẫn cần đọc hợp đồng đã phát hành để phục vụ chúng. Cần ghi rõ:

- Những hợp đồng và kỳ bảo hiểm nào được hỗ trợ khi chuyển đổi.
- Bản điều khoản và xác nhận sửa đổi nào cần tra lại.
- Lịch sử thành viên hoặc đối tượng tham gia theo khoảng hiệu lực.
- Danh sách chỉ định người thụ hưởng theo quyền lợi và thời gian.
- Chứng từ, quyết định, khoản đã chi và giữ chỗ nào còn ảnh hưởng đến số dư.
- Cách truy nguồn và xử lý khi lịch sử thiếu, không tự gán “0 đã sử dụng”.

NAIC giải thích endorsement/rider là sửa đổi đối với hợp đồng hiện có. Ý nghĩa hữu ích cho việc xác định phạm vi dữ liệu là phải đọc phần sửa đổi cùng bộ hồ sơ gốc, thay vì chỉ lưu một cấu hình hiện tại. Nguồn thuộc bối cảnh Hoa Kỳ, không được dùng để tự áp đặt thứ tự văn bản cho hợp đồng tại Việt Nam. [Nguồn: NAIC — What is an Insurance Endorsement or Rider?](https://content.naic.org/article/consumer-insight-what-insurance-endorsement-or-rider).

### 3.3. Hệ thống không làm thay phải có hợp đồng bàn giao

Với ô `KN` hoặc `TC`, tối thiểu xác định:

1. Một yêu cầu được coi là đã bàn giao khi nào.
2. Mã tương quan nào nối yêu cầu với kết quả bên nhận.
3. Bên nhận phải phản hồi những trạng thái nào và ý nghĩa của chúng.
4. Bên nào quyết định rằng dữ liệu đã đủ để đánh giá quyền lợi.
5. Ai theo dõi khi quá thời hạn xử lý đã thống nhất.
6. Ai sửa sai dữ liệu và cách thông báo thay đổi trở lại.
7. Khi nào hệ thống mới được phép đóng việc, hủy giữ chỗ hoặc phát lệnh tiếp theo.
8. Cách tiếp nhận kết quả đến muộn, gửi lại hoặc mâu thuẫn với kết quả đã có.

Không đặt một thời hạn xử lý tự nghĩ ra thành nghĩa vụ pháp lý. Các mốc trong bản ghi phạm vi phải đến từ quy định áp dụng, cam kết sản phẩm hoặc thỏa thuận vận hành được xác nhận.

## 4. Kiểm tra phụ thuộc và những khoảng trống giữa các ô

### 4.1. Đi từ kết quả cuối ngược về đầu vào

Nếu phạm vi có “tính số còn phải chi”, cần có hoặc kết nối được ít nhất các nguồn sau:

```mermaid
flowchart TD
    A["Danh mục sản phẩm và cấu hình tham gia"] --> B["Chọn đúng hợp đồng và quyền lợi"]
    C["Lịch sử hiệu lực và sửa đổi"] --> B
    D["Người hoặc đối tượng và ngày sự kiện"] --> B
    B --> E["Kiểm chứng chứng từ và quan hệ hồ sơ"]
    E --> F["Đánh giá trách nhiệm theo quy tắc áp dụng"]
    F --> G["Tính tiền và kiểm tra hạn mức dùng chung"]
    H["Sổ đã chi và khoản đang giữ chỗ"] --> G
    G --> I["Phê duyệt và xác lập khoản phải trả"]
    I --> J["Xác minh người nhận rồi thanh toán"]
    J --> K["Đối soát và trả kết quả phục vụ"]
    K --> H
```

Sơ đồ không quy định số hệ thống phải xây. Nó chỉ cho thấy một ô tính tiền không thể được nghiệm thu độc lập với lịch sử và sổ hạn mức mà nó sử dụng. Một thành phần nằm ngoài phạm vi xây mới vẫn có thể là phụ thuộc bắt buộc của ngày vận hành.

### 4.2. Bốn loại khoảng trống nên tìm

| Khoảng trống | Ví dụ | Câu hỏi để xử lý |
|---|---|---|
| Đầu vào không có chủ | Có tính quyền lợi nhưng không ai xác minh thành viên tại ngày sự kiện | Ai cung cấp và chịu trách nhiệm xác nhận lịch sử? |
| Kết quả không có nơi nhận | Có quyết định phê duyệt nhưng không ai tạo khoản phải trả | Bước tiếp theo và hệ thống nhận nào được chốt? |
| Trạng thái dùng sai nghĩa | Gửi thành công sang đối tác được coi là đã thanh toán | Trạng thái nào là tiếp nhận, chấp nhận, thực hiện và đối soát? |
| Ngoại lệ bị đẩy ra ngoài | Nhánh thường chạy được, nhưng bổ sung và yêu cầu trùng phải sửa cơ sở dữ liệu | Ngoại lệ được xử lý tại đâu và vẫn giữ dấu vết thế nào? |

Một ô `CXN` ảnh hưởng đến kết quả tiền hoặc quyền của các bên phải được làm rõ trước khi gọi luồng đó là sẵn sàng. Không nhất thiết dừng toàn bộ dự án; có thể chốt phần độc lập và khoanh phạm vi chưa sẵn sàng, với cách phục vụ thay thế đã được chấp thuận.

### 4.3. Không cắt đợt triển khai ngang một bất biến

Một số điều kiện phải luôn được bảo toàn trong ví dụ bài học:

- Không áp dụng bản danh mục mới lên mọi sự kiện cũ chỉ vì nó là bản đang hiển thị.
- Không trả lại cùng khoản phải trả hai lần khi nhận kết quả chậm hoặc thử lại.
- Không cho các hồ sơ cùng tiêu số dư vượt một hạn mức thực sự dùng chung.
- Không coi một bộ giấy tờ bổ sung là hợp đồng hoặc sự kiện mới.
- Không biến bên mua hoặc người nộp hồ sơ thành người nhận tiền mặc định.
- Không xóa đường dẫn tới căn cứ quyết định khi hợp đồng hết hạn hoặc ngừng bán.

Có thể để tự động hóa đánh giá quyền lợi sang đợt sau, nhưng vẫn phải có người có thẩm quyền quyết định và một sổ kiểm soát chung đủ dùng ở đợt đầu. “Chưa tự động” không phải lý do chấp nhận trả trùng hoặc mất lịch sử.

Về mặt kỹ thuật, AWS Builders’ Library minh họa việc nhận diện yêu cầu thử lại bằng mã ý định của bên gọi để tránh phát sinh tác động bổ sung. Trong bài toán bảo hiểm, việc áp dụng còn cần phân biệt lần gửi lại với chứng từ hoặc quyết định thực sự mới; một mã kỹ thuật không tự xác định quan hệ nghiệp vụ. [Nguồn: Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

## 5. Ví dụ hoàn chỉnh: chốt phạm vi phục vụ mà không bỏ hợp đồng cũ

### 5.1. Đề bài và danh mục giả định

Doanh nghiệp giả định triển khai một cổng phục vụ thống nhất. **Đợt 1 không thay thế toàn bộ hệ thống lõi**, chỉ tự xử lý quyền lợi của một nhóm hợp đồng sức khỏe cá nhân. Tất cả các số tiền dưới đây là **triệu đồng**.

| Hàng danh mục | Tình trạng kinh doanh tại ngày triển khai 01/07/2027 | Cách phục vụ được chấp thuận trong bài toán |
|---|---|---|
| `SK-CN-V1` | Ngừng nhận đề nghị mua mới, các hợp đồng năm 2027 đã phát hành vẫn còn được phục vụ | Cổng mới xử lý hồ sơ quyền lợi, đọc lịch sử từ hệ thống hợp đồng |
| `SK-CN-V2` | Bắt đầu nhận đề nghị mới từ 01/07/2027; chỉ áp dụng cho hợp đồng được phát hành theo V2 | Kinh doanh mới ở hệ thống lõi; hồ sơ quyền lợi thuộc V2 chưa đưa vào tự xử lý ở đợt 1 |
| `SK-NHOM-G1` | Đang phục vụ hợp đồng nhóm | Cổng nhận và chuyển hồ sơ, hệ thống nhóm quyết định và quản lý hạn mức |
| `XE-TS-X1` | Đang phục vụ bảo hiểm tài sản xe | Cổng nhận và chuyển nhóm chuyên trách; quyết định và thanh toán ở hệ thống xe |

Đây là lựa chọn phạm vi giả định, không phải đặc tính chung của các loại hình bảo hiểm. Doanh nghiệp đã chấp thuận có điểm tiếp nhận và bàn giao cho tất cả bốn hàng, nhưng chỉ `SK-CN-V1` có luồng tự xử lý như mô tả sau.

### 5.2. Ma trận tổng quan đã chốt

Trong bảng, `KN` luôn phải có điểm nhận kết quả, còn `TC` là công việc chuyên viên được theo dõi trong cổng.

| Sản phẩm/phiên bản | Báo giá, đề nghị mới | Phát hành, lịch sử | Thu và đối soát phí | Thay đổi hợp đồng | Nhận hồ sơ quyền lợi | Đánh giá và phê duyệt | Thanh toán, đối soát | Tái tục hoặc hết hạn |
|---|---|---|---|---|---|---|---|---|
| SK-CN-V1 | KAD: đã ngừng bán mới | KN: hệ thống hợp đồng cũ | KN: hệ thống phí | KN: chỉ yêu cầu được phép theo hợp đồng | XL | XL + TC: chuyên viên duyệt | KN: hệ thống chi tiền | KN: kết quả từ hệ thống hợp đồng |
| SK-CN-V2 | KN: hệ thống lõi | KN | KN | KN | XL: tiếp nhận và bàn giao | KN: hệ thống lõi, chưa tự xử lý đợt 1 | KN: nhận trạng thái bên chịu trách nhiệm | KN |
| SK-NHOM-G1 | KN: đầu mối hợp đồng nhóm | KN: lịch sử thành viên từ hệ thống nhóm | KN | KN: có xác minh tư cách tổ chức | XL: tiếp nhận và bàn giao | KN: hệ thống nhóm | KN: nhận trạng thái từ hệ thống nhóm | KN |
| XE-TS-X1 | KN: hệ thống xe | KN | KN | KN | XL: tiếp nhận và bàn giao | KN: hệ thống xe | KN: nhận trạng thái từ hệ thống xe | KN |

`KAD` ở ô mua mới V1 chỉ nói nghiệp vụ đề nghị mới theo V1 đã ngừng trong phạm vi bài toán. Nó **không** lan sang các ô hồ sơ quyền lợi, thay đổi hoặc nghĩa vụ còn lại. Với V2, chưa tự xử lý không có nghĩa không nhận yêu cầu hoặc từ chối quyền lợi.

Những kết nối ở bảng không phải một API duy nhất có cùng dữ liệu cho mọi hàng. Ví dụ, hợp đồng nhóm cần lịch sử thành viên và quyền đại diện tổ chức; tài sản xe cần nhận diện đối tượng và sự kiện tương ứng. Cổng có thể dùng một giao diện tiếp nhận chung nhưng phải định tuyến đúng và không tự tính quyền lợi bằng quy tắc sức khỏe cá nhân.

### 5.3. Mở chi tiết ô quyền lợi SK-CN-V1

Hợp đồng `HD-SK-101` thuộc V1 có các dữ kiện đã được xác minh:

- Bên mua: **Minh**; người được bảo hiểm: **Lan**.
- **Thu** được chỉ định cho quyền lợi tử vong, không phải người nhận khoản hoàn trả điều trị đang xét.
- Với quyền lợi điều trị của ví dụ, Lan là người có quyền nhận tiền; việc nhận thay cần hồ sơ hợp lệ theo quy tắc giả định của sản phẩm.
- Kỳ bảo hiểm từ 01/01/2027 đến hết 31/12/2027.
- Hạn mức điều trị năm **100**, dùng chung giữa các quyền lợi điều trị nội trú và phẫu thuật của chính Lan trong kỳ này.
- Chi phí được xác minh theo cùng sự kiện được cộng dồn; khấu trừ **1/sự kiện**; giới hạn **50/sự kiện**; không có đồng chi trả trong bài toán.
- Bổ sung cùng sự kiện được tính lại tổng quyền lợi rồi trừ số đã thanh toán cho chính hồ sơ, không trừ thêm khấu trừ vì có đợt giấy tờ mới.
- Danh mục V2 có mức **150**, nhưng chỉ dành cho hợp đồng phát hành theo V2, không tự sửa HD-SK-101.

| Mục trong bản ghi phạm vi | Kết luận đã chốt |
|---|---|
| Điểm bắt đầu | Nhận hồ sơ có thể nhận diện người, hợp đồng và sự kiện; nếu thiếu thì mở bước xác minh, chưa tính tiền |
| Nguồn hợp đồng | Hệ thống hợp đồng cung cấp V1 và bộ cấu hình đã phát hành, gồm lịch sử sửa đổi nếu có |
| Cổng tự xử lý | Liên kết chứng từ, đánh giá số tiền theo quy tắc đã chốt, quản lý phiên bản quyết định và công việc phê duyệt |
| Công việc chuyên viên | Xác minh chứng từ, kết luận trách nhiệm và phê duyệt theo quyền được cấp |
| Sổ hạn mức | Một sổ chuẩn dùng chung cho hai quyền lợi của Lan, gồm đã chi và giữ chỗ hợp lệ |
| Nguồn thanh toán | Hệ thống chi tiền thực hiện khoản phải trả, gửi trạng thái cùng mã tương quan |
| Kết thúc bình thường | Khoản phải trả đã đối soát, kết quả và căn cứ được lưu; không chặn quyền bổ sung hợp lệ sau đó |
| Ngoại lệ phải hỗ trợ | Thiếu nguồn, gửi trùng, chứng từ bổ sung, hai hồ sơ cạnh tranh số dư, trả kết quả thanh toán muộn |

### 5.4. Đi từ sự kiện đến lần chi đầu

Hồ sơ `HS-A` của Lan có sự kiện ngày **20/06/2027**, được nhận ở cổng ngày **10/07/2027**. Chi phí điều trị ban đầu được xác minh thuộc phạm vi là **18**. Các hồ sơ khác của Lan đã chi **75** trong cùng hạn mức năm; không có khoản giữ chỗ khác tại lần tính đầu.

Cổng phải chọn hợp đồng V1 của HD-SK-101. Ngày nhận hồ sơ sau khi V2 mở bán không đổi phiên bản của hợp đồng hoặc ngày sự kiện.

```text
Chi phí sau khấu trừ = max(18 - 1, 0) = 17
Trần sự kiện = 50
Hạn mức năm còn trước HS-A = 100 - 75 = 25
Quyền lợi lần đầu = min(17, 50, 25) = 17
```

Chuyên viên phê duyệt 17. Cổng ghi khoản phải trả `PT-A-01`, xác minh Lan là người nhận cho quyền lợi này, gửi sang hệ thống chi tiền và theo dõi kết quả. Sau khi đối soát thanh toán thành công:

```text
Đã chi của hồ sơ khác = 75
Đã chi của HS-A = 17
Tổng đã chi = 92
Giữ chỗ hồ sơ khác = 0
Số dư chưa sử dụng = 100 - 92 = 8
```

Công đoạn “gửi lệnh thành công” chưa đủ chứng minh đã chi 17. Trong thời gian chờ, giữ chỗ và khoản phải trả phải được quản lý theo cơ chế đã chốt để tránh cấp cùng số tiền cho hồ sơ khác. Khi chuyển từ giữ chỗ sang đã chi, không ghi cả hai như hai khoản tiêu hạn mức độc lập.

### 5.5. Bổ sung và yêu cầu gửi lại là hai nhánh khác nhau

**Nhánh bổ sung, không có hồ sơ cạnh tranh.** Ngày 25/07, nhận chứng từ mới hợp lệ cho chính sự kiện của HS-A, tăng chi phí thêm **10**. Bản tính lại dùng dữ kiện cộng dồn:

```text
Tổng chi phí hợp lệ = 18 + 10 = 28
Tổng sau khấu trừ một lần = max(28 - 1, 0) = 27
Phần hạn mức dành được cho toàn bộ HS-A = 100 - 75 = 25
Tổng quyền lợi HS-A = min(27, 50, 25) = 25
Đã trả cho chính HS-A = 17
Khoản phải trả thêm = 25 - 17 = 8
Tổng đã chi sau bổ sung = 75 + 17 + 8 = 100
```

Nếu chỉ hỗ trợ “tạo hồ sơ mới” và “đóng hồ sơ”, ma trận đã bỏ thiếu năng lực bổ sung có phiên bản. Nếu phần bổ sung bị gửi sang hệ thống khác không có lịch sử đã chi 17, việc tính thêm sẽ không đủ an toàn.

**Nhánh yêu cầu gửi lại.** Nếu bộ chứng từ ngày 25/07 chỉ là bản chụp lại của chứng từ đã tính, chi phí hợp lệ không tăng. Cổng liên kết lần tiếp nhận mới với hồ sơ gốc, giữ dấu vết đối chiếu và không tạo khoản phải trả mới. Không dùng riêng tên tệp hoặc thời điểm gửi để kết luận có sự kiện mới.

**Nhánh thanh toán thử lại.** Nếu phản hồi `PT-A-01` bị chậm, tra soát hoặc gửi lại cùng ý định thanh toán không được làm Lan nhận thêm 17. Phải đối chiếu khoản phải trả gốc, mã giao dịch và kết quả đã có. Nếu có quyết định bổ sung 8, nó là khoản phải trả mới gắn với phần chênh lệch đã được duyệt, không phải lần thử lại của khoản 17.

Ba nhánh này cần ba loại kiểm chứng khác nhau: chứng từ thực sự mới, ý định yêu cầu trùng và trạng thái giao dịch thanh toán. Gộp chúng vào một nút “xử lý lại” sẽ che mất phạm vi nghiệp vụ cần xây.

### 5.6. Nhánh độc lập: một hồ sơ khác đang giữ 6

Xét lại thời điểm sau khi HS-A đã trả 17, **chưa trả bổ sung 8**. Giả sử hồ sơ độc lập `HS-B` thuộc cùng Lan, cùng kỳ và cùng nhóm hạn mức, đã được giữ chỗ **6** theo thứ tự phân bổ được phê duyệt trong ví dụ. Đây là nhánh thay thế, không cộng với kết quả đã hết hạn mức ở mục trước.

```text
Hạn mức năm = 100
Hồ sơ khác đã chi = 75
HS-A đã chi = 17
HS-B đang giữ chỗ = 6
Số còn có thể phân bổ thêm = 100 - 75 - 17 - 6 = 2

Tổng quyền lợi HS-A có thể dành được ở thời điểm này
  = min(27, 50, 100 - 75 - 6)
  = min(27, 50, 19)
  = 19
Khoản bổ sung cho HS-A = 19 - 17 = 2
```

Sau khi 2 được chi, tổng đã chi là **94**, giữ chỗ là **6**, khả dụng là **0**. Không được vừa duyệt thêm 8 cho HS-A vừa giữ nguyên 6 cho HS-B vì tổng sẽ vượt 100.

Điều này dẫn tới một quyết định phạm vi quan trọng: hai hồ sơ không được dùng hai sổ hạn mức riêng nếu về nghiệp vụ chúng cùng dùng một hạn mức. Nếu HS-B được xử lý thủ công, người xử lý vẫn phải dùng nguồn kiểm soát chung hoặc cơ chế phối hợp đã đủ để ngăn cấp trùng số dư. Không giả định rằng “thủ công ngoài phạm vi” có thể ghi nợ độc lập.

Nếu HS-B bị hủy hoặc khoản giữ chỗ hết điều kiện, cần có một giao dịch giải phóng có căn cứ và đánh giá lại phần quyền lợi còn chờ. Không tự tăng quyền lợi của HS-A chỉ vì có số dư mới; phải theo quy tắc xét lại và thẩm quyền đã được chấp thuận.

### 5.7. Bộ bàn giao phạm vi cuối cùng

Từ ca trên, nhóm phân tích chốt các kết quả phải có trước vận hành:

| Mã | Kết quả được giao | Bằng chứng hoàn tất |
|---|---|---|
| SC-01 | Nhận diện phiên bản hợp đồng V1 dù danh mục đang bán V2 | HS-A lưu được mã nguồn V1 và lý do không dùng mức 150 |
| SC-02 | Phân biệt các vai trò theo quyền lợi đang xét | Minh không tự nhận khoản điều trị, Thu không tự nhận do được chỉ định tử vong |
| SC-03 | Lấy lịch sử đã chi và giữ chỗ theo khóa hạn mức | Hai quyền lợi nội trú/phẫu thuật của Lan cùng dùng một số dư |
| SC-04 | Xử lý bổ sung trên hồ sơ gốc | Bản tính lại thể hiện 28 chi phí, 1 khấu trừ, tổng quyền lợi 25, thêm 8 ở nhánh chính |
| SC-05 | Không tạo quyền lợi mới từ bộ chứng từ trùng | Có liên kết tiếp nhận và lý do không tăng số tiền |
| SC-06 | Không trả trùng khi kết quả giao dịch chậm | PT-A-01 có một tác động chi 17, lần thử lại truy được kết quả gốc |
| SC-07 | Điều phối cùng số dư với hồ sơ khác | Nhánh HS-B giữ 6 chỉ cho HS-A thêm 2; tổng đã chi và giữ chỗ bằng 100 |
| SC-08 | Nhận và bàn giao hồ sơ sản phẩm ngoài tự xử lý | Có mã đích, trạng thái, đầu mối và kết quả phản hồi, không bị từ chối vì ngoài hệ thống |

Đây là sản phẩm bàn giao có thể dùng để chọn đợt triển khai và thiết kế kiểm thử. Ma trận tổng quan giúp tìm ô nào cần làm; bản chi tiết và ca số liệu cho biết ô đó chỉ được xem là xong khi nào.

### 5.8. Tiêu chí nghiệm thu đầu-cuối cho đợt 1

Các tiêu chí dưới đây cụ thể hóa ma trận và các bản ghi SC-01 đến SC-08 thành kết quả kiểm thử. Mỗi dòng dùng đúng dữ kiện đã nêu; nhánh bổ sung không cạnh tranh và nhánh HS-B giữ 6 là hai lần chạy độc lập, không cộng dồn.

| Mã | Cho trước (Given) | Khi (When) | Thì: kết quả và bằng chứng đạt (Then) |
|---|---|---|---|
| AC-01 | V1 ngừng nhận đề nghị mới nhưng HD-SK-101 còn được phục vụ theo phạm vi đã chốt | Lập và duyệt phạm vi đợt 1 | Chỉ ô đề nghị mới V1 là KAD; các ô quyền lợi, lịch sử và nghĩa vụ còn lại giữ mức hỗ trợ đã xác nhận, có nơi xử lý, không bị xóa theo tình trạng bán |
| AC-02 | Cổng có danh mục V2 mức 150 nhưng chưa lấy được lịch sử HD-SK-101 | Nhận HS-A về sự kiện 20/06/2027 vào ngày 10/07/2027 | Cổng vẫn cấp mã tiếp nhận và mở xác minh; chưa tự kết luận trách nhiệm, số tiền hoặc người nhận. Lưu được nguồn còn thiếu và người xử lý, không thay V1 bằng V2 |
| AC-03 | Đã xác minh V1, phạm vi, chứng từ và người nhận; chi phí HS-A là 18, hồ sơ khác đã chi 75, không có giữ chỗ | Chuyên viên duyệt lần đầu và hệ thống thực hiện, đối soát khoản PT-A-01 | Quyết định là 17 theo V1 mức năm 100; Lan nhận khoản điều trị, không tự chọn Minh hay Thu. Sau đối soát, tổng đã chi là 92, khả dụng 8; căn cứ phiên bản và vai trò truy nguyên được |
| AC-04 | HS-A đã trả 17; có thêm 10 chi phí thực sự mới cùng sự kiện; không có HS-B hay sử dụng khác chen giữa | Kiểm chứng chứng từ và phê duyệt bổ sung | Tính tổng chi phí 28, khấu trừ một lần 1, tổng quyền lợi 25 và khoản mới 8; sau thanh toán tổng đã chi là 100. Quyết định bổ sung liên kết quyết định gốc, không tạo hạn mức năm mới |
| AC-05 | HS-A đã trả 17 và bộ giấy nộp lại chỉ chứa chứng từ đã dùng, không có chi phí mới | Tiếp nhận qua kênh khác | Lưu liên kết và dấu vết tiếp nhận, không cộng chi phí và không tạo khoản phải trả mới; khi không có giữ chỗ khác, tổng đã chi vẫn 92 và khả dụng vẫn 8 |
| AC-06 | PT-A-01 đã được hệ thống chi tiền thực hiện 17 nhưng phản hồi về cổng bị chậm | Tra soát hoặc thử lại cùng ý định thanh toán, rồi nhận phản hồi lặp | Lan chỉ nhận 17 một lần cho PT-A-01; kết quả trả về liên kết khoản gốc. Một quyết định bổ sung hợp lệ phải có khoản phải trả riêng, không bị gộp thành thử lại hoặc tự trả thêm 17 |
| AC-07 | Nhánh độc lập: đã chi 75 cho hồ sơ khác, 17 cho HS-A; HS-B đang giữ 6 trên cùng hạn mức 100 | Xét bổ sung 10 chi phí cho HS-A, dù HS-B được chuyên viên xử lý ngoài luồng XL | Chỉ phân bổ thêm 2 cho HS-A; sau khi chi 2, đã chi 94 cộng giữ chỗ 6 bằng 100. Cả hai luồng dùng kiểm soát số dư chung, không duyệt 8 rồi giữ nguyên 6 |
| AC-08 | G1 do hệ thống nhóm và chuyên viên chịu trách nhiệm đánh giá, cổng chỉ tiếp nhận, chuyển và theo dõi | Một thành viên đã rời tổ chức gửi hồ sơ về sự kiện cũ | Cổng chuyển đúng mã người, hợp đồng, sự kiện và nhu cầu xác minh lịch sử; không tự từ chối từ danh sách hiện tại hoặc tính bằng quy tắc cá nhân. Việc chỉ kết thúc theo kết quả có căn cứ từ đúng bên có thẩm quyền |
| AC-09 | Cổng đã bàn giao một yêu cầu G1 và lưu mã tương quan, chưa có kết quả hợp lệ | Kết quả đến muộn, đến lặp hoặc không khớp mã | Kết quả đúng được liên kết, kết quả lặp không tạo quyết định hay khoản chi thứ hai; kết quả sai mã vào nhánh đối chiếu có người xử lý. Không đóng hồ sơ chỉ vì lệnh gửi đã thành công |

Để nghiệm thu, phải quan sát được cả kết quả nghiệp vụ và dấu vết giữa các hệ thống: phiên bản đã đọc, bản quyết định, người nhận, sổ hạn mức, mã khoản phải trả và trạng thái đối soát tương ứng. Không dùng ảnh màn hình “thành công” của riêng cổng để thay cho chứng cứ về số tiền đã chi ở hệ thống ngoài.

### 5.9. Các điểm phân tích cần giữ lại

1. **Ngừng bán khác ngừng phục vụ.** V1 vẫn cần lịch sử và luồng quyền lợi dù cột đề nghị mới là KAD.
2. **Không tự động khác không có trách nhiệm.** V2, hợp đồng nhóm và tài sản xe có điểm tiếp nhận và bên xử lý được chốt.
3. **Một ô có thể cần nhiều hệ thống nhưng phải có một kết quả rõ.** Phê duyệt không phải thanh toán; thanh toán gửi đi không phải đối soát xong.
4. **Phiên bản sản phẩm khác phiên bản quyết định.** V1/V2 định danh cấu hình cam kết; quyết định lần đầu và bổ sung định danh kết quả xử lý hồ sơ theo dữ kiện từng lần.
5. **Ranh giới phạm vi không được phá vỡ ranh giới hạn mức.** Nếu cùng một hạn mức thì phải kiểm soát tổng sử dụng, kể cả khi hai nhóm xử lý khác nhau.
6. **Quyền nhận tiền không suy từ kênh nộp.** Cổng thống nhất có thể nhận từ bên mua hoặc người được ủy quyền, nhưng vẫn phải chọn người nhận theo quyền lợi và hồ sơ hợp lệ.

## 6. Lỗi thường gặp và cách sửa

| Lỗi trong ma trận | Hệ quả | Cách sửa |
|---|---|---|
| Một hàng cho mọi phiên bản của sản phẩm | Áp quy tắc đang bán lên hợp đồng cũ | Tách điều kiện phiên bản và dữ liệu cấu hình đã phát hành; kiểm sự kiện cũ |
| Một ô “bồi thường: có” không có điểm kết thúc | Các nhóm hiểu khác nhau về tiếp nhận, quyết định và chi tiền | Tách kết quả hoặc mở chi tiết theo mã ô; chốt ai sở hữu từng kết quả |
| Đánh dấu KAD cho sản phẩm ngừng bán trên cả hàng | Bỏ mất phục vụ hợp đồng và nghĩa vụ còn tồn tại | Chỉ kết luận không áp dụng ở nghiệp vụ có căn cứ; kiểm các hợp đồng còn cần phục vụ |
| Dùng HL như KAD | Nhu cầu bị mất sau đợt đầu, không có cách phục vụ tạm thời | Ghi lý do hoãn, phụ thuộc và phương án chuyển tiếp có chủ sở hữu |
| KN chỉ có tên hệ thống đích | Hồ sơ mất dấu khi gửi lỗi, phản hồi muộn hoặc không khớp | Đặc tả mã tương quan, trạng thái, đối soát và người xử lý lệch |
| TC nghĩa là xử lý bằng bảng riêng rồi nhập tổng | Trả trùng hoặc vượt hạn mức chung | Chốt sổ chuẩn, quyền thao tác và kiểm soát phân bổ kể cả khi chuyên viên quyết định |
| Không đưa hồ sơ bổ sung vào phạm vi | Tạo hồ sơ hưởng hạn mức mới hoặc trừ khấu trừ lặp | Có liên kết hồ sơ gốc, bản tính lũy kế và khoản đã chi của chính hồ sơ |
| Coi mọi lần gửi giống nhau là trùng | Bỏ mất chứng từ thực sự mới hoặc quyết định bổ sung hợp lệ | Kiểm người, hợp đồng, sự kiện, chứng từ, phiên bản và ý định thao tác |
| Lấy bên mua làm người nhận mặc định | Thanh toán sai người có quyền | Tách dữ liệu vai trò và kiểm tra người nhận theo quyền lợi cùng ủy quyền liên quan |
| Chốt xây tính tiền trước, lịch sử để sau | Luồng chạy được trên dữ liệu mẫu nhưng sai khi vận hành | Đưa dữ liệu lịch sử vào phụ thuộc nghiệm thu của chính ô tính tiền |
| Không có chủ xử lý câu hỏi CXN | Phạm vi được ký nhưng quy tắc vẫn do người triển khai tự đoán | Ghi câu hỏi, bằng chứng cần có, người quyết và điều kiện mở lại |
| Đếm số ô XL để báo phần trăm hoàn thành | Một ô lớn che nhiều rủi ro và phụ thuộc | Đánh giá kết quả hoàn tất theo phạm vi đã định, không suy công sức từ số dấu tích |

Một ô được tô màu xanh chỉ có ích khi người khác dựng lại được câu chuyện của nó. Nếu không xác định được dữ kiện, kết quả và nơi chịu trách nhiệm, màu sắc không làm phạm vi rõ hơn.

## 7. Bài thực hành

Các bài là tình huống độc lập, trừ khi đề dẫn rõ dữ kiện từ ca HD-SK-101. Đơn vị tiền trong các bài là triệu đồng. Không cộng số dư giữa các bài.

### Bài 1: Sửa một ma trận gây hiểu nhầm

Nhóm dự án đang ghi như sau:

```text
SK-CN-V1: mua mới = Không; phục vụ = Không; lý do = đã ngừng bán.
SK-CN-V2: quyền lợi = Có; ghi chú = gửi sang lõi.
SK-NHOM-G1: quyền lợi = Không; ghi chú = chuyên viên làm ngoài.
```

Dữ kiện đã chốt: V1 còn hợp đồng và yêu cầu hợp lệ cần phục vụ; V2 được cổng tiếp nhận nhưng hệ thống lõi đánh giá/phê duyệt; G1 được cổng cấp mã rồi chuyên viên nhóm xử lý, có nơi trả kết quả. Hãy viết lại trạng thái và nội dung tối thiểu của ba dòng. Nêu một câu hỏi dữ liệu phải làm rõ cho mỗi dòng.

### Bài 2: Chọn phụ thuộc bắt buộc cho hồ sơ cũ

Cổng nhận HS-A của HD-SK-101: sự kiện 20/06/2027, nhận ngày 10/07/2027; hợp đồng V1 có mức 100. V2 mở bán 01/07 chỉ cho hợp đồng V2 và có mức 150. Bên mua Minh, người được bảo hiểm Lan, Thu được chỉ định quyền lợi tử vong; khoản đang xét là hoàn trả điều trị cho Lan. Hệ thống mới chỉ có danh mục V2 hiện tại và dữ liệu tên Minh, chưa có lịch sử hợp đồng hoặc vai trò.

- Những dữ liệu hoặc kết nối nào còn thiếu để được đánh giá hồ sơ?
- Kết quả nào chưa được tự động tạo ở trạng thái hiện tại?
- Có thể kết luận dùng 150 hoặc trả Minh vì hai trường đang có sẵn không?
- Đề xuất hai tiêu chí nghiệm thu cho việc nhận đúng phiên bản và người nhận.

### Bài 3: Kiểm tra ô bổ sung với số dư dùng chung

Một ca độc lập có khấu trừ 1/sự kiện, giới hạn 50/sự kiện và hạn mức năm dùng chung 100. Hồ sơ khác đã chi 68, không có giữ chỗ khác. Hồ sơ A có chi phí hợp lệ ban đầu 21 và đã được chi đúng theo các quy tắc trên. Sau đó, chứng từ mới hợp lệ cùng sự kiện tăng chi phí thêm 15; không có sử dụng khác chen giữa.

Tính lần đầu, tổng quyền lợi sau bổ sung, khoản chi thêm và tổng sử dụng năm. Chỉ ra ba năng lực hoặc nguồn dữ liệu mà ô bổ sung phải có. Nếu bộ giấy sau thực tế là bản gửi lại của chứng từ đã dùng, kết quả khác ra sao?

### Bài 4: Khoanh phạm vi đợt 1 mà không bỏ người xử lý

Đợt 1 chưa tự động tính quyền lợi của sản phẩm nhóm G1. Cổng được phép nhận hồ sơ, hệ thống nhóm giữ lịch sử thành viên và sổ hạn mức, chuyên viên nhóm quyết định, hệ thống nhóm gửi kết quả về cổng. Một thành viên đã rời tổ chức gửi hồ sơ về sự kiện trước ngày rời; cần xác minh lịch sử tham gia và điều khoản, chưa có kết luận thuộc phạm vi.

Soạn một bản ghi phạm vi ngắn, gồm: mức hỗ trợ, điểm bắt đầu/kết thúc, bên quyết định, dữ liệu cần trao đổi, hai ngoại lệ và một tiêu chí nghiệm thu. Không tự kết luận từ chối do thành viên hiện không còn trong danh sách, cũng không tự kết luận được trả chỉ vì ngày sự kiện trước ngày rời.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1**

| Hàng cần sửa | Trạng thái và điểm cuối phù hợp với dữ kiện | Câu hỏi dữ liệu cần làm rõ |
|---|---|---|
| V1 | Mua mới có thể KAD theo quyết định ngừng bán đã chốt; phục vụ phải mở thành các nghiệp vụ cụ thể, không đánh Không cả hàng | Các hợp đồng/phiên bản và kỳ cũ nào cần đọc, lịch sử nằm ở đâu? |
| V2 | Nhận hồ sơ XL; đánh giá/phê duyệt KN đến lõi; theo dõi kết quả phản hồi và trách nhiệm xử lý lỗi | Khóa tương quan, trạng thái và dữ liệu V2 nào lõi trả lại? |
| G1 | Nhận và cấp mã XL; quyết định do chuyên viên/ hệ thống nhóm, thể hiện TC và/hoặc KN theo từng bước, không gộp là không phục vụ | Lịch sử thành viên và sổ hạn mức chuẩn được cung cấp, cập nhật thế nào? |

Không đủ dữ kiện để tự gán mọi nghiệp vụ V1 thành XL. Phải khảo sát và chốt từng kết quả. Bản sửa loại bỏ kết luận sai, không thay một giả định bằng một giả định khác.

**Bài 2**

Cần nguồn hợp đồng đã phát hành và lịch sử hiệu lực/ sửa đổi liên quan, cấu hình quyền lợi V1, danh tính Lan, vai trò và quyền nhận của khoản điều trị; ngoài ra cần dữ kiện sự kiện, chứng từ, phạm vi và sổ đã chi/giữ chỗ trước khi tính số tiền. Chưa được tự động kết luận trách nhiệm, áp mức 150, tính khoản chi hoặc chọn Minh làm người nhận dựa trên dữ liệu thiếu.

Hai tiêu chí có thể kiểm chứng:

1. Với HD-SK-101 và sự kiện 20/06, hệ thống truy được nguồn V1 và không thay mức 100 bằng 150 chỉ vì nhận hồ sơ sau 01/07.
2. Với quyền lợi điều trị trong giả định, màn hình và khoản phải trả thể hiện Lan là người có quyền nhận sau kiểm chứng; Minh là bên mua, Thu thuộc chỉ định tử vong, không tự nhận khoản này.

Ngày sự kiện và đúng phiên bản là đầu vào cần thiết, không phải bằng chứng duy nhất đủ để chấp nhận toàn bộ hồ sơ.

**Bài 3**

```text
Ban đầu:
  Hạn mức còn lại = 100 - 68 = 32
  Quyền lợi A = min(max(21 - 1, 0), 50, 32) = 20

Sau bổ sung:
  Tổng chi phí = 21 + 15 = 36
  Tổng sau khấu trừ một lần = 35
  Tổng quyền lợi A = min(35, 50, 100 - 68) = 32
  Khoản phải trả thêm = 32 - 20 = 12
  Tổng sử dụng năm = 68 + 20 + 12 = 100
```

Ba năng lực tối thiểu: liên kết và kiểm chứng chứng từ theo sự kiện gốc; đọc khoản đã chi cho A cùng sử dụng/giữ chỗ của các hồ sơ khác; tính lại lũy kế và xác lập khoản chênh lệch, cập nhật cùng sổ hạn mức có kiểm soát. Cần cả quy tắc đúng phiên bản và người phê duyệt/nhận tiền, không chỉ ba nguồn này.

Nếu là chứng từ trùng, không tăng chi phí, tổng quyền lợi giữ 20, không chi bổ sung; tổng sử dụng vẫn 68 + 20 = 88, khả dụng 12 trong giả định không có giữ chỗ. Không dùng khoản 12 của nhánh bổ sung hợp lệ cho nhánh chứng từ trùng.

**Bài 4**

Một bản ghi phù hợp có thể ghi: cổng XL tiếp nhận, cấp mã và theo dõi; KN đến hệ thống nhóm, TC cho công việc chuyên viên. Bắt đầu khi yêu cầu được tiếp nhận và nhận diện cần xác minh; kết thúc khi cổng nhận kết quả có căn cứ và thông báo trạng thái phục vụ tương ứng, không tự đóng bằng trạng thái gửi đi.

Bên nhóm chịu trách nhiệm đánh giá và quyết định; cổng không thay quy tắc nhóm bằng bộ quy tắc sức khỏe cá nhân. Dữ liệu cần gồm hợp đồng, thành viên, sự kiện, lịch sử tham gia theo thời gian, chứng từ, khóa tương quan và trạng thái; phía nhóm chịu trách nhiệm sổ hạn mức và gửi kết quả liên quan. Phạm vi thanh toán cần chỉ rõ có hay không nằm trong kết quả trả về, không tự coi quyết định là đã trả tiền.

Hai ngoại lệ: thiếu hoặc mâu thuẫn lịch sử thành viên; kết quả từ nhóm chậm/đến lặp hoặc không khớp mã hồ sơ. Tiêu chí nghiệm thu: với thành viên đã rời, cổng vẫn tiếp nhận và chuyển sự kiện cùng dữ liệu lịch sử cần xác minh, không tự từ chối từ danh sách hiện tại; chỉ thông báo kết quả đánh giá khi nhận được quyết định từ bên có thẩm quyền và lưu được căn cứ liên kết.

</details>

## 8. Câu hỏi tự kiểm tra

1. Vì sao “sản phẩm ngừng bán” không đủ để đánh KAD cho toàn bộ dòng của ma trận?
2. Ô quyền lợi có mã KN phải mô tả gì ngoài tên hệ thống đích?
3. Trong ca HD-SK-101, tại sao cổng nhận ngày 10/07 không được tự dùng danh mục V2 mức 150?
4. Bên mua, người được bảo hiểm, người thụ hưởng và người nhận tiền có thể được gộp thành một trường “khách hàng” để xác định người nhận không?
5. Vì sao ô bổ sung cần biết khoản đã trả cho chính hồ sơ và khoản đã chi/giữ chỗ của hồ sơ khác?
6. Một luồng TC ở ngoài hệ thống mới có được dùng sổ hạn mức riêng khi nghiệp vụ cùng hạn mức với luồng XL không?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Ngừng bán chỉ nói về kinh doanh mới theo quyết định có phạm vi cụ thể. Hợp đồng đã phát hành, yêu cầu từ sự kiện cũ, điều chỉnh hoặc nghĩa vụ còn lại vẫn có thể cần phục vụ. Phải đối chiếu từng nghiệp vụ và bộ hợp đồng liên quan.
2. Cần điểm bàn giao, kết quả bên ngoài chịu trách nhiệm, mã tương quan, dữ liệu hai chiều, ý nghĩa trạng thái, cách xử lý lỗi/kết quả muộn hoặc lặp, người theo dõi và điều kiện đóng việc. Chỉ kết nối gửi thành công chưa chứng minh kết quả nghiệp vụ hoàn tất.
3. HD-SK-101 được phát hành V1; V2 trong đề chỉ dành cho hợp đồng phát hành theo V2, không tự thay HD-SK-101. Phải đọc phiên bản và lịch sử áp dụng tại ngày sự kiện cùng phạm vi sửa đổi liên quan, không chọn bản danh mục hiện hành theo ngày tiếp nhận.
4. Không. Các vai trò có thể trùng một người nhưng ý nghĩa khác nhau. Phải xác định theo hợp đồng và quyền lợi cụ thể, kiểm tra chỉ định/đại diện/ủy quyền hoặc căn cứ nhận tiền liên quan. Trong ví dụ, Minh mua, Lan được bảo hiểm và nhận khoản điều trị, Thu được chỉ định cho quyền lợi tử vong.
5. Khoản đã trả của chính hồ sơ dùng để tính phần chênh lệch sau tính lại; sử dụng và giữ chỗ của hồ sơ khác quyết định phần hạn mức còn có thể dành cho hồ sơ. Nếu trộn hai nhóm, có thể trừ khoản đã chi của chính hồ sơ hai lần hoặc cho nhiều hồ sơ cùng tiêu số dư. Phải giữ đơn vị sự kiện và kỳ bảo hiểm đúng theo quy tắc.
6. Không được để hai sổ tự phân bổ độc lập cùng một số dư. Có thể nhiều nơi thao tác hoặc một bước quyết định thủ công, nhưng phải có nguồn chuẩn và cơ chế kiểm tra, ghi nhận, giải phóng/điều chỉnh thống nhất đủ ngăn vượt hạn mức. Phân chia phạm vi xây mới không tạo thêm hạn mức nghiệp vụ.

</details>

## 9. Checklist rà soát phạm vi hệ thống bảo hiểm

- [ ] Mỗi hàng chỉ rõ sản phẩm, phiên bản và cấu hình khác biệt có ý nghĩa nghiệp vụ.
- [ ] Các cột là kết quả nghiệp vụ đủ rõ, không chỉ tên phòng ban hoặc màn hình.
- [ ] Đã tách kinh doanh mới khỏi phục vụ hợp đồng cũ và nghĩa vụ còn tồn tại.
- [ ] Bộ ký hiệu XL, KN, TC, KAD, HL, CXN có định nghĩa và được dùng nhất quán.
- [ ] Mọi KAD có căn cứ và phạm vi kết luận, không thay cho hoãn triển khai.
- [ ] Ô KN hoặc TC có bên nhận trách nhiệm, điểm bàn giao và kết quả trả về.
- [ ] Dữ liệu lịch sử hợp đồng, người tham gia và điều khoản được xem như phụ thuộc có chủ sở hữu.
- [ ] Ngày sự kiện, ngày hiệu lực sửa đổi, ngày nhận hồ sơ và ngày thanh toán được phân biệt.
- [ ] Bên mua, người được bảo hiểm, người thụ hưởng, người yêu cầu và người nhận tiền không bị gộp sai.
- [ ] Phạm vi bổ sung và yêu cầu trùng có quan hệ với hồ sơ/sự kiện gốc, không tự mở hạn mức mới.
- [ ] Đã kiểm tra nhiều hồ sơ hoặc quyền lợi cùng sử dụng một hạn mức và tình huống đồng thời.
- [ ] Quyết định, khoản phải trả, thanh toán đã thực hiện và đối soát là các kết quả riêng.
- [ ] Mỗi ô quan trọng có dữ liệu đầu vào và bằng chứng nghiệm thu, kể cả nhánh lỗi và kết quả muộn.
- [ ] Mỗi câu hỏi chưa chốt có người giải đáp và phần phạm vi bị ảnh hưởng, không bị tô xanh theo giả định.
- [ ] Cách chia đợt có phương án phục vụ và kiểm soát đủ dùng, không làm mất trách nhiệm bảo hiểm.

## 10. Ghi nhớ

Ma trận sản phẩm × nghiệp vụ không phải bảng đếm tính năng. Nó là bản đồ những cam kết phục vụ mà hệ thống tự thực hiện, điều phối hoặc dựa vào bên khác để hoàn thành, với phiên bản, dữ liệu và trách nhiệm rõ ràng.

Một ma trận tốt dẫn người đọc đi được từ một hợp đồng và sự kiện cụ thể tới đúng quy tắc, đúng người, đúng khoản tiền và đúng nơi xử lý tiếp theo. Trước khi gọi một ô là hoàn tất, hãy thử hồ sơ cũ, bổ sung, yêu cầu trùng và hai hồ sơ cùng dùng số dư. Những nhánh đó thường làm lộ ra phần phạm vi bị bỏ sót mà một dấu tích “có” không thể hiện.

## Tài liệu tham khảo

Các nguồn sau đã được mở đối chiếu ngày 17/12/2026. Ma trận, ký hiệu, mã ô và toàn bộ ca số liệu trong bài là thiết kế minh họa, không được gán cho các tổ chức tham khảo và không phải mẫu phạm vi bắt buộc theo pháp luật.

1. [IAIS — ICP and ComFrame Online Tool](https://www.iais.org/icp-online-tool/), nhất là ICP 19 về conduct of business: dùng làm nguồn tham chiếu giám sát khi rà soát phục vụ khách hàng và xử lý quyền lợi, không phải đặc tả chức năng hệ thống hay điều khoản của hợp đồng cụ thể.
2. [NAIC — What is an Insurance Endorsement or Rider?](https://content.naic.org/article/consumer-insight-what-insurance-endorsement-or-rider): giải thích việc sửa đổi hợp đồng và lý do cần đối chiếu phần thay đổi với hồ sơ gốc. Bối cảnh Hoa Kỳ; không thay cho căn cứ áp dụng tại Việt Nam.
3. [AWS Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): tham khảo nguyên tắc phân biệt yêu cầu thử lại để tránh tác động lặp. Không thay cho quy tắc nhận diện sự kiện, chứng từ hoặc quyền lợi bảo hiểm.
