# Tổng kết quyết định kiến trúc, kết quả nghiệm thu và giới hạn cần xử lý sau phát hành

> **Trọng tâm bài học:** Nối yêu cầu, quyết định kiến trúc, căn cứ nghiệm thu và công việc còn lại thành một bản tổng kết có thể truy vết. **Nguyên tắc cốt lõi:** Chỉ kết luận trong phạm vi bằng chứng cho phép; việc chấp nhận hồ sơ thiết kế không xác nhận hành vi hay khả năng sử dụng ứng dụng.

## Mục tiêu học tập

- Phân tích ít nhất ba đánh đổi trong các ADR của đồ án và chỉ ra điều kiện phải xem xét lại chúng.
- Phân loại đúng kết luận về hồ sơ, hành vi ứng dụng và khả năng đưa vào sử dụng theo các thẻ HS được cung cấp.
- Lập đường truy vết từ yêu cầu YC qua ADR, HS và quyết định NT đến công việc CV tương ứng.
- Viết bản tổng kết giữ nguyên giới hạn của ba phiếu suy luận, không chuyển chúng thành kết quả thực thi.
- Sắp xếp công việc sau mốc R1 theo ưu tiên, người chủ trì, người chấp nhận và điều kiện đóng trên giấy.

Một đồ án ứng dụng Python không kết thúc bằng danh sách công nghệ đã chọn. Người tiếp nhận cần biết vì sao nhóm chọn kiến trúc đó, đã chấp nhận điều gì, căn cứ nào còn thiếu và ai chịu trách nhiệm cho phần việc tiếp theo. Bản tổng kết tốt giúp họ ra quyết định mà không phải suy đoán từ một câu như “ứng dụng đã hoàn thiện”.

Bài này thuộc chương **Đồ án ứng dụng tổng hợp**, trong phạm vi xây dựng ứng dụng Python từ giao diện dòng lệnh đến dịch vụ web, quản lý môi trường và phụ thuộc, dữ liệu, API, tác vụ nền và ranh giới WSGI hoặc ASGI. Trọng tâm ở đây là lập luận và bàn giao, không phải triển khai thêm tính năng.

> Toàn bộ dự án, nhân sự, hồ sơ và quyết định nghiệm thu dưới đây đều hư cấu, do nhóm học tập giả định sở hữu. “R1” là mốc phát hành **hồ sơ học tập trên giấy**, không phải một bản ứng dụng đã được đưa vào sử dụng. Không có mã nguồn, gói phần mềm, cơ sở dữ liệu thực, máy chủ, tác vụ nền, kết quả kiểm thử, số đo hay bằng chứng vận hành. Mọi chữ “đạt” trong bài chỉ áp dụng cho tiêu chí tài liệu được nêu kèm. Không thực hiện cài đặt, chạy chương trình, gọi dịch vụ hoặc thao tác trên hệ thống nào để làm bài.

Sau bài học, người học có thể nối một quyết định kiến trúc với yêu cầu gốc, phân biệt chấp nhận thiết kế với xác nhận hành vi thực tế, và chuyển giới hạn còn lại thành công việc có người phụ trách cùng tiêu chí hoàn thành rõ ràng.

## Hồ sơ cố định của đồ án

### Dự án và ranh giới

Đồ án **Sổ việc học tập** mô tả một ứng dụng quản lý các đầu việc tự tạo. Đối tượng sử dụng dự kiến ở phạm vi R1 là một điều phối viên, một không gian công việc và dữ liệu tổng hợp không chứa thông tin cá nhân. Giao diện dòng lệnh và giao diện web là hai cách biểu đạt cùng nghiệp vụ. Đây là phạm vi sản phẩm dự kiến trong tài liệu, không phải mô tả một hệ thống đang chạy.

Mỗi đầu việc có mã, tiêu đề và trạng thái. Tiêu đề được loại bỏ khoảng trắng ở hai đầu trước khi xét rỗng. Hai trạng thái dự kiến là **đang mở** và **đã hoàn tất**. R1 không có chức năng mở lại, xóa đầu việc, nhiều tài khoản, thông báo, kết nối bên ngoài hoặc báo cáo xuất tệp. Không suy ra bất kỳ chức năng nào ngoài các yêu cầu sau:

| Mã | Yêu cầu cố định của hồ sơ R1 |
|---|---|
| YC-01 | Hai giao diện dùng chung quy tắc nghiệp vụ: không chấp nhận tiêu đề rỗng sau chuẩn hóa; không để mỗi giao diện định nghĩa một quy tắc khác nhau. |
| YC-02 | Hoàn tất một mã đang mở thì trạng thái dự kiến đổi thành đã hoàn tất. Với mã không tồn tại, kết quả nghiệp vụ phải là không tìm thấy và không có thay đổi đầu việc. |
| YC-03 | Mô hình lưu trữ dự kiến là dữ liệu cục bộ trên cùng máy với ứng dụng; luồng thay đổi dữ liệu được giả định nối tiếp. Hồ sơ phải nói rõ đây là giả định, không phải bảo đảm về tranh chấp ghi. |
| YC-04 | Bàn giao phải phân biệt thông tin môi trường dự kiến, phụ thuộc được khai báo và bằng chứng về môi trường thực tế. Không được gộp ba loại này thành lời hứa tái lập. |
| YC-05 | Tổng kết phải công khai phần ngoài phạm vi và phần chưa có bằng chứng; không dùng sự chấp nhận hồ sơ để phê duyệt sử dụng ứng dụng thật. |

Nhóm hư cấu gồm Mai, người chốt phạm vi; An, người phụ trách kiến trúc và hồ sơ môi trường; Bình, người phụ trách mô hình dữ liệu; Chi, người phản biện và ghi nhận nghiệm thu tài liệu. Các tên này chỉ là vai trò trong bài, không phải người nhận liên lạc hay người đang được giao việc bên ngoài.

### Các thẻ bằng chứng học tập

Sáu thẻ sau là **toàn bộ dữ kiện của tình huống**. Không có tệp đính kèm bị ẩn hay một bản ứng dụng để người học tự đi tìm. Nội dung của các thẻ được cố định ở phiên bản 1.0 cho bài tập này.

| Thẻ | Nội dung được cung cấp | Có thể dùng để kết luận | Không thể dùng để kết luận |
|---|---|---|---|
| HS-01 | Bản phạm vi gồm YC-01 đến YC-05 và các mục loại trừ nêu trên. | Những yêu cầu nào thuộc mốc R1 trên giấy. | Người dùng thật đã đồng ý, hoặc ứng dụng đáp ứng yêu cầu. |
| HS-02 | Mô hình ba trường và hai trạng thái; hợp đồng nghiệp vụ chung như YC-01, YC-02; hai giao diện chuyển đầu vào về cùng hợp đồng, rồi trình bày kết quả theo cách riêng. | Tính nhất quán giữa mô tả miền nghiệp vụ và hợp đồng giao diện. | Hai giao diện đã được viết, thực thi giống nhau hoặc xử lý đúng mọi đầu vào. |
| HS-03 | Năm ADR cố định ở phần tiếp theo, với phương án chọn, phương án không chọn, hệ quả và điều kiện xem xét lại. | Có lý do và ranh giới cho lựa chọn thiết kế. | Lựa chọn đã được hiện thực hóa hoặc có hiệu năng tốt hơn phương án khác. |
| HS-04 | Ba phiếu diễn giải bằng tay: tiêu đề chỉ có khoảng trắng → không hợp lệ; mã TV-01 đang mở → dự kiến đã hoàn tất; mã TV-99 không tồn tại → không tìm thấy, không thay đổi đầu việc. | Ba ví dụ trên không mâu thuẫn với hợp đồng đã viết. | Đây là đầu ra chương trình, nhật ký thực thi hay kết quả kiểm thử. |
| HS-05 | Phiếu môi trường ghi mục tiêu CPython 3.13 và định danh hồ sơ R1; chưa chọn hệ điều hành, kiến trúc máy, bộ phiên bản phụ thuộc cụ thể hay công cụ quản lý tương ứng. | Đã nêu một mục tiêu Python, đồng thời còn thiếu dữ kiện môi trường và phụ thuộc. | Có môi trường sử dụng được, bộ phụ thuộc hoàn chỉnh hoặc bản phân phối đã tạo. |
| HS-06 | Ghi chú bàn giao: xuất báo cáo và xử lý nền nằm ngoài R1; chưa có bằng chứng thực thi, độ trễ, khả năng chịu tải, an toàn dữ liệu, tương thích môi trường hay vận hành. | Các giới hạn đã được nhận diện ở mức hồ sơ. | Các thuộc tính còn thiếu đã được bảo đảm chỉ vì nhóm có ghi chú. |

CPython 3.13 ở HS-05 là lựa chọn giả định của tình huống, không phải khẳng định phiên bản mới nhất hoặc khuyến nghị cho mọi dự án. Ba phiếu HS-04 là ví dụ suy luận từ đặc tả, không phải ba lượt chạy. Không được đổi tên chúng thành “ba ca đã vượt qua”.

## Nhìn lại quyết định kiến trúc bằng ADR

**ADR** là bản ghi quyết định kiến trúc. Một ADR hữu ích lưu được bối cảnh, lựa chọn, lý do, hệ quả và điều kiện mở lại. Nó không chỉ ghi “dùng công nghệ X”. Trong bản tổng kết, ADR giúp giải thích tại sao một đánh đổi từng hợp lý ở phạm vi cũ nhưng có thể cần xem lại khi phạm vi đổi.

Việc lưu lý do, hệ quả và liên kết sang quyết định thay thế phù hợp với cách ghi ADR do Michael Nygard trình bày trong [Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions). Các điều kiện mở lại và cách dùng mã trong bài là quy ước của tình huống học tập, không phải yêu cầu bắt buộc của mọi mẫu ADR.

Trạng thái của cả năm ADR dưới đây là **chấp nhận làm đường cơ sở thiết kế R1 trên giấy**. Không ADR nào mang trạng thái “đã hiện thực hóa”. Các nhận xét lợi ích và chi phí là lập luận thiết kế của nhóm hư cấu, không phải kết quả đo.

### ADR-01: Một lõi nghiệp vụ, hai bộ chuyển đổi giao diện

- **Bối cảnh:** YC-01 yêu cầu giao diện dòng lệnh và web có cùng ý nghĩa nghiệp vụ. Nếu hai nơi tự quyết định tiêu đề hợp lệ hay kết quả không tìm thấy, thay đổi sau này dễ lệch nhau.
- **Quyết định cố định:** Chọn ứng dụng nguyên khối có phân chia trách nhiệm: lõi nghiệp vụ mô tả quy tắc; bộ chuyển đổi dòng lệnh và web nhận, chuyển và trình bày dữ liệu; phần lưu trữ có ranh giới riêng. Đây là sơ đồ trách nhiệm, chưa phải cấu trúc mã nguồn.
- **Phương án không chọn:** Hai ứng dụng độc lập tự sao chép nghiệp vụ. Lợi ích giả định là mỗi giao diện được sửa riêng; chi phí là phải duy trì hai bản quy tắc. Nhóm ưu tiên tính nhất quán vì phạm vi nhỏ và cùng chủ sở hữu.
- **Hệ quả chấp nhận:** Nhóm phải phân biệt lỗi định dạng của từng giao diện với kết quả nghiệp vụ chung. Việc tách trách nhiệm cũng làm tài liệu dài hơn so với một mô tả chức năng đơn giản.
- **Giới hạn và điều kiện mở lại:** HS-02 chỉ mô tả ý định dùng chung. Khi có nhu cầu nhóm sở hữu độc lập, chu kỳ thay đổi khác nhau hoặc hợp đồng giao diện khác nghĩa, An phải mở ADR kế tiếp, không xóa lý do của ADR-01.

Không nên viết “kiến trúc này loại bỏ lỗi trùng lặp”. Câu chính xác hơn là “thiết kế đặt quy tắc chung ở một ranh giới để giảm nguy cơ lệch; chưa có bằng chứng về cách hiện thực”.

### ADR-02: Web yêu cầu–phản hồi, định hướng WSGI

- **Bối cảnh:** R1 chỉ mô tả các thao tác ngắn theo kiểu yêu cầu–phản hồi; không có cập nhật thời gian thực hay kết nối kéo dài trong HS-01.
- **Quyết định cố định:** Mô tả bộ chuyển đổi web theo định hướng WSGI; chưa chọn máy chủ hay framework cụ thể. PEP 3333 định nghĩa giao diện giữa máy chủ web và ứng dụng hoặc framework Python, không định nghĩa toàn bộ kiến trúc sản phẩm. [Nguồn: PEP 3333](https://peps.python.org/pep-3333/).
- **Phương án không chọn:** Chưa dùng định hướng ASGI chỉ để có thêm nhãn công nghệ. ASGI dùng giao tiếp sự kiện bất đồng bộ và có đặc tả cho các kiểu giao thức khác nhau, trong đó có WebSocket. Khác biệt này là cơ sở cân nhắc khi nhu cầu giao tiếp đổi, không phải bằng chứng rằng ứng dụng sẽ tự nhanh hơn. [Nguồn: đặc tả ASGI](https://asgi.readthedocs.io/en/latest/specs/main.html).
- **Hệ quả chấp nhận:** Phạm vi giải thích hiện tại đơn giản hơn, nhưng hồ sơ chưa giải quyết yêu cầu giao tiếp kéo dài. Không có suy luận về năng lực phục vụ, số tiến trình hoặc thời gian đáp ứng.
- **Điều kiện mở lại:** Mai chấp nhận một yêu cầu giao tiếp thời gian thực cụ thể thì An soạn quyết định thay thế có liên kết ADR-02. Việc xuất hiện một mong muốn xử lý nền riêng lẻ chưa đủ để kết luận phải đổi giao thức web.

WSGI và ASGI là ranh giới giao tiếp máy chủ–ứng dụng. Chọn một ranh giới không tạo ra hàng đợi công việc, không quyết định chính sách dữ liệu và không cung cấp bằng chứng ứng dụng đã sẵn sàng sử dụng.

### ADR-03: Lưu trữ cục bộ dự kiến bằng SQLite

- **Bối cảnh:** HS-01 có một người điều phối và giả định thay đổi nối tiếp, không có yêu cầu nhiều máy cùng truy cập trực tiếp tệp dữ liệu.
- **Quyết định cố định:** Chọn SQLite trong mô hình lưu trữ cục bộ, với trách nhiệm truy cập dữ liệu nằm sau ranh giới lưu trữ của ADR-01. Chưa có tệp dữ liệu thực hay mô tả hoàn chỉnh về giao dịch.
- **Phương án không chọn:** Chưa chọn hệ quản trị cơ sở dữ liệu máy chủ riêng. Lý do là phạm vi giả định chưa đòi hỏi thêm thành phần đó, không phải khẳng định SQLite phù hợp mọi quy mô.
- **Hệ quả chấp nhận:** Hồ sơ cần công khai giả định về nơi đặt dữ liệu và cách phối hợp thay đổi. Python mô tả SQLite là cơ sở dữ liệu trên đĩa không cần tiến trình máy chủ riêng; tài liệu SQLite lưu ý chỉ có một bên ghi tại một thời điểm. Đó là đặc tính công nghệ, không chứng minh cách ứng dụng xử lý tranh chấp. [Nguồn: Python sqlite3](https://docs.python.org/3/library/sqlite3.html), [SQLite: Appropriate Uses](https://www.sqlite.org/whentouse.html).
- **Giới hạn và điều kiện mở lại:** Bình chịu trách nhiệm phần ngữ nghĩa thay đổi dữ liệu còn thiếu. Yêu cầu nhiều bên ghi đồng thời hoặc dữ liệu đặt ở máy khác làm giả định R1 không còn đủ; cần quyết định mới trước khi mở rộng phạm vi. Không lấy số người dùng làm ngưỡng hiệu năng khi chưa có căn cứ.

Một người điều phối không đồng nghĩa chỉ có một thao tác ghi: hai giao diện có thể tạo nhu cầu thay đổi chồng nhau. Vì thế “luồng thay đổi nối tiếp” là điều kiện cần nói rõ, không phải hệ quả tự động của việc chọn SQLite.

### ADR-04: Tách ý định phụ thuộc khỏi bằng chứng môi trường

- **Bối cảnh:** Một dòng ghi phiên bản Python hoặc danh sách tên thư viện chưa mô tả đầy đủ môi trường đích. HS-05 hiện thiếu nhiều trường quan trọng.
- **Quyết định cố định:** Hồ sơ phân biệt ba lớp: mục tiêu hỗ trợ; phụ thuộc ứng dụng dự kiến; bộ thông tin cụ thể về môi trường và phụ thuộc dùng cho một lần xác minh có phạm vi riêng trong tương lai. Không gọi HS-05 là hồ sơ tái lập hoàn chỉnh.
- **Phương án không chọn:** Không dùng câu “có khai báo phụ thuộc nên có thể tái tạo ở mọi máy”. Tài liệu PyPA phân biệt yêu cầu trừu tượng của dự án với thông tin cụ thể của môi trường; đặc tả pylock.toml nhằm hỗ trợ cài đặt tái lập trong môi trường Python. Những tài liệu này không chứng nhận một ứng dụng khi chưa có hiện vật tương ứng. [Nguồn: PyPA về khai báo phụ thuộc](https://packaging.python.org/en/latest/discussions/install-requires-vs-requirements/), [đặc tả pylock.toml](https://packaging.python.org/en/latest/specifications/pylock-toml/).
- **Hệ quả chấp nhận:** Báo cáo phải để lộ ô còn thiếu thay vì điền phiên bản theo trí nhớ. Không lựa chọn công cụ, định dạng khóa hay bộ gói thực cho dự án hư cấu trong bài này.
- **Điều kiện mở lại:** Trước một phạm vi sử dụng thật được phê duyệt riêng, An phải đề xuất hồ sơ đích cụ thể. Hoàn thiện biểu mẫu tài liệu vẫn không tương đương đã tạo hay sử dụng được môi trường đó.

### ADR-05: Hoãn xuất báo cáo và xử lý nền

- **Bối cảnh:** Xuất báo cáo chỉ là ý tưởng mở rộng, chưa có yêu cầu được chốt về nội dung, thời điểm có kết quả hay cách báo thất bại.
- **Quyết định cố định:** Giữ cả xuất báo cáo và xử lý nền ngoài R1. HS-02 không có trạng thái công việc nền; không có hàng đợi hoặc bên xử lý nền trong hồ sơ kiến trúc được chấp nhận.
- **Phương án không chọn:** Không bổ sung một thành phần nền chỉ để đủ danh sách công nghệ của đồ án. Nhóm chưa có tiêu chí để đánh giá giá trị của nó.
- **Hệ quả chấp nhận:** R1 không hứa cung cấp báo cáo. Chi phải ghi đúng “ngoài phạm vi” thay vì “đã xử lý xong” hoặc “tạm thời hoạt động thủ công”.
- **Điều kiện mở lại:** Mai chốt được một đề xuất chức năng có người sử dụng, đầu ra, chính sách giữ kết quả và ý nghĩa hoàn thành thì mới cần cân nhắc một ADR khác. Lúc đó cũng chưa được mặc định tác vụ nền đồng nghĩa với ASGI.

## Từ bằng chứng đến quyết định nghiệm thu

### Phân biệt đối tượng được nghiệm thu

Có ba đối tượng khác nhau: **chất lượng hồ sơ**, **hành vi ứng dụng** và **khả năng đưa vào sử dụng**. Bài này chỉ có bằng chứng cho đối tượng thứ nhất. Một đặc tả đúng có thể chưa được hiện thực; một chương trình đúng vài hành vi cũng chưa đủ chứng minh mọi điều kiện sử dụng.

Mỗi kết luận nên có cấu trúc: **tiêu chí + hiện vật + phạm vi + quyết định + điều chưa được kết luận**. Chẳng hạn:

> Chấp nhận tính nhất quán của mô tả nghiệp vụ YC-01, YC-02 trong hồ sơ R1 dựa trên HS-02 và ba phiếu suy luận HS-04. Quyết định chỉ nói về các mô tả được cung cấp; không xác nhận ứng dụng thực hiện đúng nghiệp vụ.

Không thay câu đó bằng “chức năng tạo và hoàn tất đầu việc đã đạt”. Câu sau đổi đối tượng từ tài liệu sang ứng dụng mà không bổ sung bằng chứng.

Các trạng thái trong biên bản hư cấu được hiểu như sau:

- **Đạt ở mức hồ sơ:** Tiêu chí tài liệu được đáp ứng bằng các thẻ đã cung cấp.
- **Chưa đủ bằng chứng:** Đối tượng cần kết luận không có căn cứ tương ứng. Đây không phải lời khẳng định đã tìm thấy lỗi trong một chương trình.
- **Ngoài phạm vi:** HS-01 không cam kết chức năng đó; không được tính là đã đạt hoặc là lỗi phải sửa của R1.
- **Không phê duyệt sử dụng thật:** Không có cơ sở và thẩm quyền trong tình huống để chuyển từ hồ sơ học tập sang ứng dụng sử dụng thật.

“Chấp nhận có điều kiện” chỉ hữu ích nếu điều kiện, người chốt và ranh giới trước khi đáp ứng đều rõ. Nó không phải cách đổi tên một thiếu hụt quan trọng để báo cáo trông tích cực hơn.

### Biên bản quyết định tổng hợp cố định

Bảng dưới đây là quyết định giả định của Mai và Chi đối với sáu thẻ, không phải biên bản của một đợt chạy ứng dụng.

| Mã | Tiêu chí và đối tượng | Căn cứ | Quyết định R1 trên giấy | Giới hạn phải giữ trong câu tổng kết |
|---|---|---|---|---|
| NT-01 | Hồ sơ có phạm vi và lý do cho từng lựa chọn kiến trúc. | HS-01, HS-03; mỗi ADR có phương án không chọn và điều kiện mở lại. | Đạt ở mức hồ sơ. | Chưa xác nhận các ranh giới đã có trong mã nguồn hay hệ thống. |
| NT-02 | Mô tả quy tắc chung và ba ví dụ không mâu thuẫn với YC-01, YC-02. | HS-02, HS-04. | Đạt ở mức hồ sơ, chỉ cho các mô tả và ví dụ đã nêu. | Không có kết quả thực thi; chưa phủ các tình huống khác như hoàn tất lại một đầu việc đã hoàn tất. |
| NT-03 | Khả năng ứng dụng bảo toàn dữ liệu khi các thay đổi chồng nhau. | HS-01 chỉ có giả định nối tiếp; HS-06 nêu chưa có bằng chứng. | Chưa đủ bằng chứng; không phê duyệt thuộc tính này. | Không suy ra an toàn dữ liệu từ việc chọn SQLite hay từ mô hình ba trường. |
| NT-04 | Khả năng sử dụng cùng một môi trường ứng dụng cụ thể. | HS-05 thiếu hệ điều hành, kiến trúc máy và bộ phụ thuộc; không có hiện vật thực. | Chưa đủ bằng chứng. | CPython 3.13 là mục tiêu trong hồ sơ, không phải kết quả tương thích hay tái lập. |
| NT-05 | Chức năng xuất báo cáo và xử lý nền của R1. | HS-01, HS-06, ADR-05. | Ngoài phạm vi; không ghi nhận là tính năng đã đạt. | Không có báo cáo, tác vụ nền hay kết quả xử lý để bàn giao. |
| NT-06 | Cho phép một ứng dụng được đưa vào sử dụng thật. | Tất cả thẻ đều là tài liệu hư cấu; HS-06 liệt kê khoảng trống. | Không phê duyệt sử dụng thật. Chỉ chấp nhận mốc bàn giao hồ sơ học tập R1. | Không có kết luận về độ tin cậy, hiệu năng, bảo mật hoặc mức sẵn sàng vận hành. |

Không cộng NT-01 và NT-02 thành tỷ lệ “thành công” của ứng dụng. Các dòng đánh giá những đối tượng khác nhau, trong đó có cả mục ngoài phạm vi; việc cộng chia sẽ làm mất ý nghĩa của quyết định.

Tài liệu triển khai chính thức của Django phân biệt nhiều nhóm quan tâm như cấu hình, an toàn, hiệu năng và vận hành. Nó minh họa vì sao một lời kết luận “đã sẵn sàng” cần phạm vi rộng hơn việc mô tả WSGI hay dữ liệu. Dự án trong bài không chọn Django, không áp dụng một quy trình triển khai và không coi việc đọc danh mục này là bằng chứng đạt. [Nguồn: Django deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/).

## Viết tổng kết có thể truy vết

Một đường truy vết tối thiểu là **yêu cầu → quyết định → thẻ bằng chứng → nghiệm thu → phần việc còn lại**. Truy vết không biến ý định thành sự thật; nó làm rõ mỗi câu dựa vào đâu và thiếu gì.

```mermaid
flowchart TD
    A["Yêu cầu YC và phần loại trừ R1"] --> B["ADR: lựa chọn và đánh đổi"]
    B --> C["Đối chiếu thẻ HS phù hợp"]
    C --> D{"Kết luận đang xét thuộc phạm vi nào?"}
    D -->|"Chất lượng hồ sơ"| E["NT-01 và NT-02: chỉ chấp nhận mô tả đã có"]
    D -->|"Hành vi hoặc môi trường thực"| F["NT-03 và NT-04: chưa đủ bằng chứng"]
    A --> G["NT-05: báo cáo và xử lý nền ngoài phạm vi"]
    E --> H["CV: ưu tiên, chủ trì và điều kiện đóng trên giấy"]
    F --> H
    G --> H
    H --> I["Tổng kết R1 giữ NT-06: không phê duyệt sử dụng thật"]
```

Sơ đồ mô tả việc đọc và lập hồ sơ, không phải luồng chạy ứng dụng. NT-02 chỉ bao gồm các mô tả và ba ví dụ đã nêu; mũi tên tới CV không biểu thị vấn đề thực tế đã được khắc phục.

| Yêu cầu | Quyết định liên quan | Căn cứ hiện có | Kết luận liên quan | Việc tiếp theo |
|---|---|---|---|---|
| YC-01, YC-02 | ADR-01 | HS-02, HS-04 | NT-02 | CV-04 làm rõ ranh giới tiêu chí chưa được mô tả. |
| YC-03 | ADR-03 | HS-01, HS-03, HS-06 | NT-03 | CV-02 hoàn thiện quyết định về thay đổi dữ liệu. |
| YC-04 | ADR-04 | HS-05 | NT-04 | CV-03 phân biệt trường dữ kiện còn thiếu với lời khẳng định đã xác minh. |
| YC-05 | ADR-02, ADR-05 và giới hạn cả năm ADR | HS-01, HS-06 | NT-01, NT-05, NT-06 | CV-01 giữ nguyên ranh giới bàn giao; CV-05 xử lý đề xuất mở rộng. |

Ví dụ đoạn tổng kết phù hợp với hồ sơ cố định:

> Tại mốc bàn giao tài liệu R1 của Sổ việc học tập, nhóm giữ đường cơ sở gồm lõi nghiệp vụ chung cho dòng lệnh và web, định hướng WSGI và mô hình lưu trữ SQLite cục bộ dưới giả định thay đổi nối tiếp. Các lựa chọn có lý do và điều kiện xem xét lại trong ADR-01 đến ADR-05. NT-01 và NT-02 chấp nhận tính nhất quán của hồ sơ, không xác nhận hành vi ứng dụng. NT-03 và NT-04 chưa đủ bằng chứng; xuất báo cáo và xử lý nền nằm ngoài phạm vi theo NT-05. NT-06 không phê duyệt sử dụng thật. Ưu tiên sau mốc tài liệu là giữ rõ ranh giới bàn giao, làm rõ ngữ nghĩa dữ liệu, hồ sơ môi trường và tiêu chí còn thiếu.

Đoạn này có thể ít ấn tượng hơn “đã hoàn thành ứng dụng từ CLI đến web”, nhưng người tiếp nhận biết chính xác nên tin điều gì. Không cần tạo một số đo hoặc nhật ký giả để làm đoạn tổng kết thuyết phục hơn.

### Ghi nhận bài học mà không viết lại lịch sử

Bản tổng kết nên phân biệt **lý do lúc chọn** với **nhận xét lúc nhìn lại**. Ví dụ, ADR-03 được chọn vì phạm vi cục bộ và giả định thay đổi nối tiếp. Nhận xét lúc tổng kết là giả định đó chưa đủ để kết luận cho hai giao diện có thể dùng chồng nhau. Nhận xét mới không chứng minh lựa chọn cũ sai, nhưng chỉ ra phần hồ sơ phải bổ sung.

Tương tự, việc HS-05 chưa đầy đủ không cho phép kết luận đóng gói ứng dụng thất bại. Trong tình huống không có bản phân phối và không có thực thi, kết luận đúng là chưa có bằng chứng. Cần tránh cả hai thái cực: báo cáo lạc quan quá mức và gán lỗi thực tế cho một thứ chưa từng được tạo.

## Chuyển giới hạn thành công việc sau mốc R1

“Sau phát hành” trong tình huống này nghĩa là sau mốc phát hành hồ sơ học tập. Các công việc dưới đây đều là **sản phẩm tài liệu trên giấy**, không ủy quyền thực hiện thao tác kỹ thuật hoặc dùng một dịch vụ thật. Một phiếu được đóng cũng không đổi NT-06 thành được phê duyệt sử dụng ứng dụng.

Thứ tự ưu tiên được chọn theo hậu quả của một kết luận sai và sự phụ thuộc giữa các quyết định:

1. Trước hết ngăn hiểu nhầm về thứ đã được bàn giao.
2. Sau đó làm rõ dữ liệu, môi trường và khoảng trống tiêu chí của phạm vi đã chọn.
3. Cuối cùng mới cân nhắc thêm chức năng chưa có yêu cầu rõ.

P0 ở đây là điều kiện trước khi chia sẻ lại hồ sơ như một bản tổng kết; P1 là phần cần giải quyết trước khi đề xuất mở rộng phạm vi sử dụng; P2 là công việc cải thiện hoặc khám phá. Đây là thứ tự trong tình huống học tập, không phải thông báo sự cố hay mức độ khẩn cấp của một hệ thống thật.

| Phiếu, ưu tiên | Phần việc và lý do | Chủ trì; người chấp nhận | Điều kiện nghiệm thu tài liệu cụ thể | Mốc và phụ thuộc |
|---|---|---|---|---|
| CV-01, P0 | Tạo trang tuyên bố phạm vi bàn giao để NT-01, NT-02 không bị hiểu thành ứng dụng đã đạt. | An; Chi. | Một đoạn mở đầu ghi đủ: R1 là hồ sơ hư cấu; không có thực thi hay số đo; không phê duyệt sử dụng thật. Bảng quyết định giữ đủ sáu mã NT và đúng trạng thái của từng mã; không có câu “đã triển khai” hoặc “đã chạy đạt” gán cho dự án. | Trước mọi lần dùng lại bản tổng kết ngoài ngữ cảnh bài học; không phụ thuộc phiếu khác. |
| CV-02, P1 | Bổ sung bản quyết định về ý nghĩa thay đổi dữ liệu, vì giả định nối tiếp chưa giải quyết chồng thao tác. | Bình; An. | Bản đề xuất phân biệt bốn tình huống bằng lời: thay đổi nối tiếp; hai yêu cầu sửa cùng đầu việc; hoàn tất lại đầu việc đã hoàn tất; thao tác không hoàn thành trọn vẹn. Mỗi tình huống có kết quả mong muốn, điều không được phép suy ra và mục còn để ngỏ. Nếu thay giả định YC-03, phải chỉ rõ yêu cầu sửa đổi và ADR bị ảnh hưởng; chưa đánh dấu hành vi đã đạt. | Trước đề xuất nhiều người thao tác; dựa trên ADR-01, ADR-03. Không sửa ngầm HS-01 của R1. |
| CV-03, P1 | Hoàn thiện mẫu hồ sơ môi trường và phụ thuộc, không bịa hiện vật còn thiếu. | An; Chi. | Mẫu tách ba mục: mục tiêu hỗ trợ, khai báo phụ thuộc, căn cứ cụ thể của môi trường. Có trường định danh phiên bản hồ sơ, Python, hệ điều hành, kiến trúc máy, phụ thuộc trực tiếp và gián tiếp, công cụ cùng phiên bản, nguồn căn cứ và trạng thái xác minh. Mọi mục chưa có dữ kiện đều ghi “chưa xác định” hoặc “chưa có bằng chứng”, không để ô trống mang nghĩa đã đạt. Phần kết luận giữ NT-04 chưa đủ bằng chứng. | Trước đề xuất một môi trường ứng dụng cụ thể; dựa trên HS-05, ADR-04. |
| CV-04, P1 | Lập phụ lục tiêu chí, ngăn ba ví dụ HS-04 bị coi là bao quát toàn bộ nghiệp vụ. | Mai; Chi. | Phụ lục nêu rõ trường hợp hoàn tất lại chưa được YC-02 chốt, tách nó khỏi ba ví dụ đã có. Với mỗi thuộc tính mong muốn được nêu trong NT-03, NT-04, ghi đối tượng cần chứng minh, loại căn cứ còn thiếu và người có quyền chấp nhận. Không điền kết quả giả và không đưa hướng dẫn thực thi. | Trước lần đánh giá hồ sơ tiếp theo; dùng kết quả đề xuất CV-02 nếu có nhưng giữ dấu vết R1 ban đầu. |
| CV-05, P2 | Quyết định có mở đề xuất xuất báo cáo hay không, thay vì mặc định cần hàng đợi. | Mai; An. | Một phiếu lựa chọn ghi “tiếp tục loại trừ” kèm lý do, hoặc “đề xuất phạm vi mới” kèm người dùng dự kiến, nội dung đầu ra, ý nghĩa hoàn thành, chính sách giữ kết quả và cách diễn đạt thất bại. Nếu còn thiếu một mục thì trạng thái là chưa đủ đầu vào, không phải đã duyệt chức năng. ADR-05 chỉ được thay bằng ADR mới có liên kết, không sửa lịch sử R1. | Sau CV-01 và sau khi phạm vi hiện tại đã được làm rõ; chưa có cam kết thời điểm cung cấp báo cáo. |
| CV-06, P2 | Biên tập bản tổng kết để người khác đọc không phải đoán thuật ngữ hoặc phạm vi bằng chứng. | Chi; Mai. | Mỗi mã YC, ADR, HS, NT, CV trong bản tổng kết có định nghĩa hoặc vị trí chỉ tới trong cùng hồ sơ; từ “đạt” luôn kèm đối tượng; từ “chưa đủ bằng chứng” không bị thay bằng “thất bại”; không có thống kê thành công của ứng dụng. | Sau khi kết luận tài liệu ổn định; không thay thế CV-01. |

Chủ trì là người làm rõ phần việc; người chấp nhận là người đối chiếu điều kiện hoàn thành. Ghi cả hai tránh tình trạng “nhóm sẽ xử lý sau” nhưng không ai chịu trách nhiệm đóng phiếu. Khi một người phụ trách nhiều mảng, vẫn nên giữ vai trò phản biện tách biệt trong hồ sơ.

Không đặt một công việc như “chuyển sang ASGI để tăng tốc” lên đầu chỉ vì nó nghe có tính kỹ thuật. HS-06 không có số đo hay nhu cầu giao thức mới; ADR-02 chưa có điều kiện mở lại. Việc đó vừa thiếu căn cứ ưu tiên vừa không có tiêu chí đóng phù hợp. Trong tình huống này, giải thích giới hạn chính xác có giá trị hơn thêm một công nghệ.

### Đóng phiếu không đồng nghĩa đóng rủi ro

CV-03 có thể hoàn thành khi mẫu tài liệu đủ trường và trạng thái thiếu dữ kiện được ghi đúng. Điều đó chỉ đóng vấn đề **thiếu cấu trúc hồ sơ**, không đóng câu hỏi **môi trường ứng dụng có sử dụng được hay không**. Tương tự, CV-02 hoàn thành khi đề xuất có ngữ nghĩa rõ, không phải khi độ bền dữ liệu đã được xác nhận.

Vì vậy, mỗi lần cập nhật cần ghi hai dòng khác nhau: “sản phẩm tài liệu đã được chấp nhận” và “kết luận về ứng dụng thay đổi hay không”. Với tất cả công việc trong bài này, dòng thứ hai vẫn là **không có bằng chứng mới về hành vi hoặc vận hành**. Nếu tương lai có một phạm vi công việc khác, cần biên bản riêng với thẩm quyền và căn cứ phù hợp, không dùng sự im lặng để mở rộng kết luận R1.

## Sản phẩm mẫu: Phiếu tổng kết bàn giao hồ sơ R1

**Kịch bản đầu-cuối:** Chi nhận HS-01 đến HS-06 ở phiên bản 1.0 để viết bản bàn giao cho Mai đọc trong vai trò học tập. Đầu vào chỉ có phạm vi YC-01 đến YC-05, năm ADR và ba phiếu diễn giải đã nêu; không bổ sung một hiện vật kỹ thuật nào. Chi đối chiếu các mã, giữ nguyên sáu quyết định NT, rồi rút các phần chưa rõ thành danh sách công việc. Sản phẩm hoàn chỉnh là phiếu dưới đây, không phải mã ứng dụng hay thẻ bằng chứng thứ bảy.

### Phiếu đã điền

| Trường | Nội dung tổng kết R1 trên giấy |
|---|---|
| Phạm vi bàn giao | Hồ sơ hư cấu Sổ việc học tập, R1; một điều phối viên, một không gian công việc, dữ liệu tổng hợp không chứa thông tin cá nhân. Không có thực thi, số đo hoặc phê duyệt sử dụng thật. |
| Đường cơ sở và đánh đổi | ADR-01 đặt quy tắc chung sau ranh giới hai giao diện để tránh hai bản mô tả lệch nhau, đổi lại phải mô tả trách nhiệm rõ. ADR-02 giữ định hướng WSGI vì chưa có yêu cầu thời gian thực; chưa giải quyết giao tiếp kéo dài. ADR-03 dự kiến SQLite cục bộ với thay đổi nối tiếp; chưa có căn cứ về chồng thao tác. ADR-04 tách mục tiêu, khai báo và bằng chứng môi trường; ADR-05 không hứa báo cáo hay xử lý nền. |
| Phần được chấp nhận | NT-01: phạm vi và lý do kiến trúc có trong HS-01, HS-03. NT-02: mô tả HS-02 và ba phiếu HS-04 nhất quán với YC-01, YC-02. Cả hai chỉ đạt ở mức hồ sơ; không xác nhận chức năng ứng dụng. |
| Phần chưa đủ bằng chứng | NT-03 chưa xác nhận bảo toàn dữ liệu khi thay đổi chồng nhau; HS-01 chỉ cho giả định nối tiếp. NT-04 chưa xác nhận môi trường cụ thể; HS-05 còn thiếu hệ điều hành, kiến trúc máy và bộ phụ thuộc. Không chuyển hai kết luận này thành “đã thất bại”. |
| Phần loại trừ và quyền sử dụng | NT-05 ghi xuất báo cáo, xử lý nền ngoài R1. NT-06 không phê duyệt sử dụng thật, kể cả khi các công việc tài liệu dưới đây được đóng. |
| Công việc ưu tiên | CV-01/P0: An chủ trì, Chi chấp nhận khi đoạn phạm vi đủ ba cảnh báo và bảng giữ đúng sáu trạng thái NT. CV-02/P1: Bình chủ trì, An chấp nhận bản đề xuất đủ bốn tình huống dữ liệu, kết quả mong muốn, điều không được suy ra và mục còn mở. CV-03/P1: An chủ trì, Chi chấp nhận mẫu môi trường đủ ba lớp thông tin, các trường quy định và nhãn thiếu căn cứ. Điều kiện đầy đủ giữ theo bảng CV, không được rút gọn khi đóng phiếu. |
| Phần theo dõi không được bỏ | CV-04 vẫn ở P1 để làm rõ tiêu chí còn thiếu, Mai chủ trì và Chi chấp nhận. CV-05, CV-06 giữ P2 và đúng phụ thuộc đã nêu; chưa có cam kết cung cấp chức năng mới. |
| Điều kiện xem xét lại | Nhu cầu giao tiếp thời gian thực được chốt làm phát sinh đề xuất kế tiếp cho ADR-02; nhu cầu ghi đồng thời hoặc đổi nơi đặt dữ liệu làm giả định ADR-03 không còn đủ. Chỉ ghi nhận nhu cầu và quyết định trên giấy; không tự thay đường cơ sở R1. |

Hai điều kiện chấp nhận **đối với phiếu tài liệu**, được viết theo cấu trúc Cho trước–Khi–Thì:

- **AC-TL-01:** Cho trước HS-04 là ba diễn giải bằng tay; khi đọc phần được chấp nhận; thì chỉ thấy kết luận về tính nhất quán mô tả, không có lời khẳng định hai giao diện đã thực hiện đúng. Chi đối chiếu câu chữ với NT-02, không đánh giá chương trình.
- **AC-TL-02:** Cho trước HS-05 thiếu thông tin môi trường; khi kiểm phần giới hạn và CV-03; thì NT-04 vẫn là chưa đủ bằng chứng, các trường chưa biết không được điền thành phiên bản tự chọn. Điều kiện này bảo vệ tính trung thực của phiếu, không xác minh môi trường.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Giữ mã thay vì kể lại theo trí nhớ:** Liên kết YC–ADR–HS–NT–CV cho phép người phản biện lần về đúng căn cứ; đoạn tổng kết không tự trở thành một căn cứ mới.
2. **Tách trạng thái theo đối tượng:** Dùng riêng “đạt ở mức hồ sơ”, “chưa đủ bằng chứng”, “ngoài phạm vi” và “không phê duyệt sử dụng thật” tránh một nhãn “hoàn tất” che mất khác biệt.
3. **Giữ đánh đổi và điều kiện mở lại:** Phiếu không chỉ liệt kê WSGI, SQLite hay Python; mỗi lựa chọn đi cùng giả định và giới hạn để người đọc biết khi nào cần quyết định kế tiếp.
4. **Giao việc có điểm dừng:** Chủ trì làm rõ tài liệu, người chấp nhận đối chiếu điều kiện; không dùng việc đóng phiếu để thay đổi NT-03, NT-04 hay NT-06 khi chưa có căn cứ mới.

**Nhánh biên:** Mai hỏi “nếu hoàn tất lại TV-01 thì sao?”. HS-04 chỉ có lần chuyển từ đang mở sang đã hoàn tất, còn YC-02 chưa chốt lần hoàn tất lại. Chi ghi “chưa có quy tắc được chốt”, dẫn CV-02 và CV-04, không tự chọn kết quả thành công hay lỗi. NT-02 vẫn chỉ chấp nhận ba ví dụ ban đầu; không phủ thêm trường hợp này. Nếu có một đề xuất quy tắc mới, phải tách nó khỏi dữ kiện R1 và xin chấp nhận trong hồ sơ kế tiếp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi HS-04 là “ba ca đã vượt qua”. | Nhầm suy luận đặc tả với kết quả thực thi, khiến NT-02 bị mở rộng thành xác nhận ứng dụng. | Đổi thành “ba diễn giải bằng tay nhất quán với mô tả”; thêm câu không xác nhận hành vi hai giao diện và giữ nguyên NT-02. |
| Ghi “chọn SQLite nên dữ liệu an toàn”, rồi đóng NT-03. | Dùng đặc tính công nghệ thay cho căn cứ về ngữ nghĩa ứng dụng; bỏ sót giả định nối tiếp và trường hợp chồng thao tác. | Giữ NT-03 chưa đủ bằng chứng; dẫn HS-01, HS-06 và CV-02. Không kết luận đã tìm thấy lỗi dữ liệu. |
| Xóa ADR-02 khi xuất hiện một đề xuất thời gian thực. | Viết lại lịch sử làm mất lý do quyết định tại R1 và khó xác định phạm vi bị ảnh hưởng. | Giữ ADR-02; ghi đề xuất mới có liên kết, bối cảnh thay đổi, người chấp nhận và trạng thái riêng. Chưa có yêu cầu được chốt thì chưa đổi đường cơ sở. |
| Điền hệ điều hành và phiên bản gói theo trí nhớ vào HS-05. | Nhầm hoàn thiện biểu mẫu với có dữ kiện, tạo lời hứa tái lập không có căn cứ. | Không sửa thẻ cố định; trong mẫu CV-03 ghi “chưa xác định” hoặc “chưa có bằng chứng” ở các trường còn thiếu, giữ NT-04. |
| Đưa “chuyển ASGI để tăng tốc” thành ưu tiên đầu. | Không có yêu cầu giao thức mới hay số đo; công việc không truy được về khoảng trống đã biết. | Ưu tiên CV-01 rồi các phiếu P1; giữ CV-05 ở P2. Chỉ ghi điều kiện xem xét ADR-02, không khẳng định lợi ích hiệu năng. |
| Giao “nhóm sẽ xử lý sau”, hoặc đóng CV-03 rồi ghi R1 đã sẵn sàng. | Thiếu chủ trì, người chấp nhận và đối tượng đóng; cải thiện tài liệu bị đánh đồng với giảm rủi ro thực tế. | Dùng cột chủ trì/người chấp nhận và điều kiện cụ thể của bảng CV; ghi riêng “mẫu tài liệu được chấp nhận” và “không có bằng chứng mới về ứng dụng”, giữ NT-06. |

## Bài thực hành

Chỉ dùng các dữ kiện cố định trong bài; không thay kiến trúc, thêm thư viện, giả lập đầu ra hay tìm một hệ thống thật. Mỗi bài độc lập và chỉ yêu cầu sản phẩm bằng văn bản.

### Bài 1: Lập ba dòng truy vết

**Đầu vào:** HS-03 chứa năm ADR; HS-04 chứa ba diễn giải bằng tay; HS-05 nêu mục tiêu CPython 3.13 nhưng thiếu môi trường và phụ thuộc cụ thể.

**Yêu cầu:** Lập bảng ba dòng, mỗi dòng có thẻ HS, một kết luận NT liên quan, câu có thể kết luận và câu không thể kết luận. Chọn kết luận gần nhất với nội dung từng thẻ, không cộng chúng thành tỷ lệ ứng dụng thành công.

### Bài 2: Giữ ranh giới ở trường hợp chưa chốt

**Đầu vào:** YC-02 và HS-04 đã cho kết quả dự kiến của mã đang mở TV-01, mã không tồn tại TV-99; chưa cho kết quả khi hoàn tất lại một đầu việc đã hoàn tất.

**Yêu cầu:** Viết ba dòng phân biệt “đã có mô tả” với “chưa chốt”. Với dòng chưa chốt, ghi giới hạn của NT-02, phiếu cần xử lý và vai trò có quyền chấp nhận. Không đề xuất một kết quả nghiệp vụ mới như thể R1 đã chọn nó.

### Bài 3: Chọn thứ tự và điểm đóng công việc

**Đầu vào:** Ba phiếu được chọn để xem xét là CV-01/P0, CV-02/P1, CV-05/P2; các nội dung, vai trò và phụ thuộc giữ đúng bảng CV.

**Yêu cầu:** Lập bảng ưu tiên ba phiếu; mỗi dòng nêu lý do xếp, chủ trì, người chấp nhận, điều kiện đóng tài liệu cụ thể và một điều không được suy ra khi đóng. Giải thích vì sao không chọn ý tưởng báo cáo làm công việc đầu. Chỉ đánh giá ba phiếu được giao, không ngầm xóa các phiếu khác khỏi hồ sơ.

### Bài 4: Tổng hợp bản bàn giao

**Đầu vào:** Toàn bộ hồ sơ R1 cố định, gồm YC-01 đến YC-05, HS-01 đến HS-06, ADR-01 đến ADR-05, NT-01 đến NT-06 và CV-01 đến CV-06.

**Yêu cầu:** Soạn một bản tổng kết ngắn gồm:

1. Một đoạn nêu đường cơ sở kiến trúc cùng ít nhất hai đánh đổi đã chấp nhận.
2. Một đoạn nói chính xác những gì NT-01, NT-02 chấp nhận và tại sao NT-03, NT-04 không đủ căn cứ.
3. Ba công việc ưu tiên đầu tiên, mỗi việc có chủ trì, người chấp nhận và điều kiện đóng có thể đối chiếu trên tài liệu; ghi nhận CV-04 vẫn thuộc P1.
4. Một câu ngăn người nhận hiểu R1 là phê duyệt sử dụng thật; giữ chức năng ngoài phạm vi đúng NT-05.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Một bảng phù hợp:

| Thẻ | Quyết định | Có thể kết luận | Không thể kết luận |
|---|---|---|---|
| HS-03 | NT-01 | Năm ADR ghi lựa chọn, phương án không chọn, hệ quả và điều kiện mở lại. | Các lựa chọn đã có trong mã hoặc hệ thống. |
| HS-04 | NT-02 | Ba diễn giải cụ thể không mâu thuẫn với quy tắc đã mô tả. | Hai giao diện đã thực hiện đúng hoặc mọi tình huống đã được phủ. |
| HS-05 | NT-04 | Mục tiêu Python có trong hồ sơ, nhưng căn cứ môi trường còn thiếu. | Môi trường cụ thể đã tương thích hoặc có thể tái lập. |

Các dòng cùng là truy vết tài liệu nhưng có đối tượng kết luận khác nhau; vì thế không cộng chúng thành số đo thành công của ứng dụng.

**Bài 2.** TV-01 đang mở → dự kiến đã hoàn tất; TV-99 không tồn tại → không tìm thấy, không thay đổi đầu việc. Cả hai là mô tả đã có, không phải kết quả thực thi. Hoàn tất lại một đầu việc đã hoàn tất → chưa chốt quy tắc; không nằm trong ba ví dụ được NT-02 chấp nhận. CV-02 do Bình chủ trì, An chấp nhận đề xuất ngữ nghĩa; CV-04 do Mai chủ trì, Chi chấp nhận phụ lục tiêu chí. Vai trò chốt phạm vi thuộc Mai. Cần giữ các vai trò này vì chấp nhận một phụ lục không tự động sửa YC-02 của R1.

**Bài 3.** Thứ tự phù hợp cho ba phiếu được hỏi:

| Phiếu | Chủ trì; người chấp nhận | Lý do và điều kiện đóng | Không được suy ra |
|---|---|---|---|
| CV-01/P0 | An; Chi | Ngăn hiểu sai ngay khi dùng lại tổng kết. Đoạn mở đầu đủ ba cảnh báo, bảng đủ sáu NT đúng trạng thái, không gán “đã triển khai” hoặc “đã chạy đạt” cho dự án. | Ứng dụng được phép sử dụng thật. |
| CV-02/P1 | Bình; An | Làm rõ khoảng trống trong phạm vi đã chọn. Đề xuất đủ bốn tình huống dữ liệu, mỗi tình huống có kết quả mong muốn, điều không được suy ra và mục còn mở; nêu ảnh hưởng YC/ADR nếu đổi giả định. | Dữ liệu thực tế đã được bảo toàn. |
| CV-05/P2 | Mai; An | Chỉ cân nhắc sau CV-01 và khi phạm vi hiện tại rõ. Phiếu chọn tiếp tục loại trừ kèm lý do, hoặc đề xuất mới đủ người dùng, đầu ra, ý nghĩa hoàn thành, chính sách giữ và cách diễn đạt thất bại. Thiếu mục thì chưa đủ đầu vào. | Chức năng báo cáo đã được phê duyệt hoặc cung cấp. |

CV-05 chưa có yêu cầu đầu ra được chốt nên không thể đứng trước việc ngăn hiểu nhầm và làm rõ dữ liệu. Đây không phải lệnh thực hiện kỹ thuật hay thay thứ tự của CV-03, CV-04 ngoài phạm vi câu hỏi.

**Bài 4.** Một bản tổng kết đáp ứng đầu ra:

> R1 của Sổ việc học tập là hồ sơ hư cấu. ADR-01 chọn một lõi nghiệp vụ chung với hai bộ chuyển đổi để giảm nguy cơ mô tả lệch, đổi lại cần ranh giới trách nhiệm rõ. ADR-02 chọn định hướng WSGI theo phạm vi yêu cầu–phản hồi, chưa giải quyết nhu cầu thời gian thực. ADR-03 dự kiến SQLite cục bộ dưới giả định thay đổi nối tiếp, chưa kết luận được trường hợp chồng thao tác. ADR-04 tách mục tiêu, khai báo và căn cứ môi trường; ADR-05 giữ báo cáo, xử lý nền ngoài R1.
>
> NT-01 chấp nhận phạm vi và lý do kiến trúc từ HS-01, HS-03; NT-02 chấp nhận tính nhất quán của mô tả HS-02 và ba ví dụ HS-04. NT-03 chưa có căn cứ về bảo toàn dữ liệu khi thay đổi chồng nhau; NT-04 còn thiếu môi trường và bộ phụ thuộc cụ thể. Không có kết quả thực thi hay số đo. NT-05 không ghi nhận báo cáo và xử lý nền là chức năng đạt.
>
> Ưu tiên CV-01/P0: An chủ trì, Chi chấp nhận trang phạm vi đủ ba cảnh báo và sáu trạng thái NT đúng, không gán thực thi cho dự án. Tiếp theo CV-02/P1: Bình chủ trì, An chấp nhận bản đề xuất đủ bốn tình huống dữ liệu cùng kết quả mong muốn, điều không được suy ra, mục còn mở và ảnh hưởng YC/ADR nếu đổi giả định. CV-03/P1: An chủ trì, Chi chấp nhận mẫu đủ ba lớp, các trường đã quy định và nhãn thiếu dữ kiện, vẫn giữ NT-04. CV-04 vẫn ở P1 để bổ sung tiêu chí, không bị loại khỏi kế hoạch.
>
> NT-06 không phê duyệt sử dụng thật; việc đóng các phiếu tài liệu không thay đổi kết luận này.

Một phương án thứ tự hợp lý là CV-01 trước, rồi CV-02 và CV-03 ở cùng nhóm P1; CV-04 cũng cần được giữ trong nhóm P1 thay vì bị bỏ quên. Không cần khẳng định một thứ tự tuyệt đối giữa CV-02 và CV-03 khi tình huống không cho dữ kiện về nguồn lực. Quan trọng là giải thích sự phụ thuộc, giữ đúng ranh giới tài liệu và không đẩy ý tưởng xuất báo cáo lên trước các khoảng trống của phạm vi hiện tại. Các điều kiện đóng đầy đủ vẫn theo bảng CV.

</details>

## Câu hỏi tự kiểm tra

Với câu 1–4, nhận xét câu có phù hợp dữ kiện không và sửa nếu cần. Không tìm thêm bằng chứng ở ngoài tình huống.

1. “Ba phiếu nghiệp vụ chứng minh hai giao diện hoạt động đúng.”
2. “Không có yêu cầu thời gian thực nên hồ sơ chọn định hướng WSGI; chưa có kết luận hiệu năng.”
3. “Đã chọn SQLite nên phần dữ liệu có thể đóng nghiệm thu.”
4. “Xuất báo cáo nằm ngoài R1; trước khi cân nhắc xử lý nền cần chốt đầu ra và ý nghĩa hoàn thành.”
5. Tại sao quyết định thay thế phải liên kết ADR cũ thay vì xóa ADR cũ? Điều kiện mở lại có tự động cho phép đổi kiến trúc không?
6. Nếu CV-03 được chấp nhận vì mẫu đủ trường, NT-04 và NT-06 có được đổi trạng thái không? Vì sao?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Vượt quá căn cứ.** HS-04 chỉ là diễn giải bằng tay; có thể viết lại thành “ba ví dụ trong hồ sơ nhất quán với các quy tắc được mô tả, chưa xác nhận hành vi hai giao diện”. Không có đầu ra chương trình để xác nhận hành vi.
2. **Phù hợp.** Câu này giữ lý do của ADR-02 và không gắn hiệu năng tưởng tượng vào quyết định. Nó cũng không khẳng định WSGI phù hợp mọi phạm vi tương lai.
3. **Vượt quá căn cứ.** Chọn công nghệ không chứng minh ngữ nghĩa ứng dụng; cần giữ NT-03 chưa đủ bằng chứng và giao CV-02. Viết lại: “SQLite là lựa chọn thiết kế cục bộ của R1; chưa có căn cứ xác nhận bảo toàn dữ liệu khi thay đổi chồng nhau”.
4. **Phù hợp.** Câu giữ đúng ADR-05, không ngầm bổ sung tính năng. Các đầu vào này là điều kiện cần cho việc cân nhắc, chưa phải quyết định phải dùng tác vụ nền.
5. **Giữ lịch sử bối cảnh và đánh đổi.** Liên kết giúp phân biệt quyết định từng được chấp nhận ở R1 với đề xuất kế tiếp. Điều kiện mở lại chỉ báo lúc cần xem xét, không tự chứng minh phương án mới tốt hơn và không thay sự chấp nhận của vai trò có thẩm quyền.
6. **Không đổi theo dữ kiện bài.** Đóng CV-03 chỉ xác nhận cấu trúc mẫu và nhãn thiếu căn cứ được ghi đúng. Không có bằng chứng mới về môi trường hay ứng dụng nên NT-04 vẫn chưa đủ bằng chứng, NT-06 vẫn không phê duyệt sử dụng thật.

</details>

## Checklist nghiệm thu hồ sơ tổng kết

- [ ] Đoạn mở đầu ghi R1 là hồ sơ hư cấu, không có thực thi hoặc số đo, không phê duyệt sử dụng thật.
- [ ] Phạm vi giữ đúng YC-01 đến YC-05; xuất báo cáo, xử lý nền và các phần loại trừ không được biến thành tính năng đã đạt.
- [ ] Cả năm ADR giữ lý do, phương án không chọn, hệ quả và điều kiện mở lại; không bị đổi thành trạng thái đã hiện thực hóa.
- [ ] Mỗi kết luận về hồ sơ chỉ rõ mã HS và NT liên quan; không dùng bản tổng kết làm thẻ bằng chứng mới.
- [ ] HS-04 vẫn được gọi là ba diễn giải bằng tay, không phải kết quả thực thi, không mở rộng sang trường hợp hoàn tất lại.
- [ ] Sáu trạng thái NT đúng với bảng cố định; NT-03, NT-04 chưa đủ bằng chứng và NT-06 không phê duyệt sử dụng thật.
- [ ] HS-05 chỉ cho mục tiêu CPython 3.13; các trường chưa có dữ kiện trong mẫu CV-03 ghi nhãn thiếu, không điền phiên bản tự đoán.
- [ ] Mỗi phiếu công việc có ưu tiên, chủ trì, người chấp nhận, điều kiện đóng trên tài liệu và phụ thuộc phù hợp bảng CV.
- [ ] CV-01 đi trước việc dùng lại tổng kết; CV-02, CV-03, CV-04 giữ P1, ý tưởng mở rộng CV-05 không lấn lên trước khoảng trống hiện tại.
- [ ] Mỗi câu về đóng phiếu phân biệt tài liệu được chấp nhận với kết luận ứng dụng không có căn cứ mới; không có tỷ lệ thành công tưởng tượng.

## Ghi nhớ

Bản tổng kết đạt mục đích khi người đọc có thể trả lời bốn câu: **đã chọn gì và vì sao; chấp nhận điều gì dựa trên đâu; chưa biết gì; ai làm rõ phần tiếp theo và thế nào mới được coi là xong**. Tính trung thực của những giới hạn đó là một phần chất lượng kỹ thuật của đồ án Python, không phải lời xin lỗi vì chưa có thêm công nghệ.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra khái niệm và ranh giới của lập luận, không phải căn cứ thực thi cho dự án hư cấu. Chỉ đọc phần giải thích liên quan, không làm theo các hướng dẫn thao tác được tài liệu ngoài bài đề cập.

1. [Michael Nygard — Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions). Tra bối cảnh, quyết định, trạng thái, hệ quả và cách giữ liên kết khi một ADR được thay thế.
2. [Python — PEP 3333: WSGI](https://peps.python.org/pep-3333/). Tra phạm vi giao diện máy chủ–ứng dụng để diễn đạt chính xác lựa chọn trong ADR-02, không suy rộng thành bằng chứng sẵn sàng.
3. [ASGI — Main Specification](https://asgi.readthedocs.io/en/latest/specs/main.html). Tra mô hình giao tiếp sự kiện và phạm vi giao thức để phân biệt điều kiện xem xét ASGI với nhu cầu xử lý nền.
4. [SQLite — Appropriate Uses For SQLite](https://www.sqlite.org/whentouse.html) và [Python — sqlite3](https://docs.python.org/3/library/sqlite3.html). Tra mô hình lưu trữ cục bộ, ghi đồng thời và ranh giới thư viện; không dùng đặc tính công nghệ thay cho nghiệm thu dữ liệu ứng dụng.
5. [PyPA — install_requires vs requirements files](https://packaging.python.org/en/latest/discussions/install-requires-vs-requirements/) và [PyPA — pylock.toml Specification](https://packaging.python.org/en/latest/specifications/pylock-toml/). Tra sự khác nhau giữa yêu cầu phụ thuộc trừu tượng và thông tin môi trường cụ thể; đối chiếu giới hạn của HS-05 mà không tự chọn công cụ hay định dạng cho R1.
6. [Django 5.2 — Deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/). Chỉ tra cách phân nhóm quan tâm về an toàn, hiệu năng và vận hành để tránh đồng nhất lựa chọn kiến trúc với mức sẵn sàng; bài không chọn Django và không thực hiện các bước kỹ thuật trong nguồn này.
