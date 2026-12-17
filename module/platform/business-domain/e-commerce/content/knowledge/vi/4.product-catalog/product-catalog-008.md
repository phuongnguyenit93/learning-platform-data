# Xử lý chuyển danh mục, ngừng danh mục và sản phẩm chưa được phân loại

> Trọng tâm là thay đổi cách phân loại mà không làm mất dấu sản phẩm, cam kết bán hoặc căn cứ hậu mãi của từng dòng đơn. Nguyên tắc cốt lõi: một danh mục bị chuyển hoặc ngừng không tự chứng minh sản phẩm hết hàng, đơn phải hủy hay tiền hoàn phải tính lại theo danh mục mới.

## Mục tiêu học tập

- Phân biệt chuyển sản phẩm, chuyển nhánh cây, ngừng danh mục và ngừng bán sản phẩm để chọn đúng phạm vi tác động.
- Xác định kết quả của một thay đổi đối với điều hướng, dữ liệu quản trị, quyền dùng ưu đãi và từng giỏ đang mở.
- Thiết kế luồng xử lý sản phẩm chưa được phân loại, có đầu mối giải quyết nhưng không tự gán ngành hoặc tự cấp quyền bán.
- Tính và kiểm chứng tiền phải trả, lượng giữ cùng khoản hoàn khi phân loại thay đổi trước hoặc sau thời điểm chốt đơn.
- Viết tiêu chí nghiệm thu cho chuyển đổi giữa chừng, tranh sản phẩm cuối và yêu cầu đặt hàng hoặc hoàn tiền bị gửi lại.

## 1. Xác định đối tượng đang thay đổi trước khi nói “chuyển danh mục”

Trong một cửa hàng, cùng một từ “danh mục” có thể được dùng cho cây quản trị, menu mua sắm hoặc bộ sưu tập quảng bá. Bài này dùng **ngành quản trị** để chỉ quan hệ phân loại phục vụ dữ liệu và quy tắc; **vị trí điều hướng** là nơi sản phẩm được tìm thấy khi mua sắm. Các ví dụ là chính sách giả định để thực hành phân tích, không phải quy tắc mặc định của mọi nền tảng.

| Yêu cầu thường được nói tắt | Đối tượng thực sự bị đổi | Điều chưa được phép suy ra |
|---|---|---|
| Chuyển cốc sang nhóm bàn ăn | Quan hệ phân loại của một tập sản phẩm | SKU, biến thể, giá và tồn kho đều phải tạo mới |
| Đưa nhóm cốc vào dưới đồ dùng nhà bếp | Quan hệ cha–con của một nhánh cây | Mọi sản phẩm trong nhánh đều đổi danh tính hoặc ngừng bán |
| Bỏ nhóm quà tặng trên menu | Một lối điều hướng hoặc trang tuyển chọn | Mọi sản phẩm từng xuất hiện tại đó đều mất quyền bán |
| Ngừng ngành “Cốc mùa cũ” | Khả năng sử dụng ngành đó cho nghiệp vụ mới | Xóa các đơn đã mua hàng thuộc ngành đó |
| Tạm ngừng bán mẫu cốc A | Trạng thái có thể bán của sản phẩm/chào bán | Tự động ngừng toàn bộ ngành cốc |
| Sản phẩm mới chưa có ngành | Thiếu quan hệ phân loại cần được xử lý | Được thừa hưởng mọi quy tắc của một nhóm mặc định |

Với mỗi yêu cầu, phải chốt được năm thông tin: đối tượng và tập sản phẩm chịu tác động; loại quan hệ bị thay đổi; thời điểm hiệu lực; quy tắc trước/sau; cách xử lý giao dịch đang mở. Nếu chỉ có tên hiển thị mới, chưa đủ căn cứ để quyết định tác động tiền hoặc quyền mua.

Đổi nhãn “Cốc ly” thành “Cốc và ly” có thể chỉ là biên tập. Nhưng đổi ý nghĩa của chính mã ngành từ “Dụng cụ uống” sang “Thực phẩm uống được” làm sai cả lịch sử, thuộc tính và ưu đãi. Không dùng việc đổi tên để che một thay đổi ngữ nghĩa cần được kiểm soát riêng.

## 2. Tách vòng đời danh mục khỏi vòng đời sản phẩm và đơn hàng

### 2.1. Trạng thái phải gắn với hành vi được phép

Có thể chọn một bộ trạng thái như dưới đây cho cửa hàng mẫu. Tên trạng thái là quy ước của bài; hệ thống khác có thể dùng tên khác nhưng vẫn cần mô tả được quyền và điều kiện chuyển.

| Trạng thái ngành quản trị | Gán mới sản phẩm | Dùng cho giao dịch mới | Tra cứu lịch sử |
|---|---|---|---|
| `DRAFT` | Cho phép người có quyền chuẩn bị dữ liệu | Chưa dùng làm căn cứ xuất bản/bán | Có thể tra cứu trong quản trị theo quyền |
| `ACTIVE` | Có, nếu sản phẩm và quan hệ hợp lệ | Có, theo quy tắc được xác định | Có |
| `RETIRING` | Không mở thêm quan hệ mới trong chính sách mẫu | Xử lý các quan hệ hiện có theo kế hoạch hiệu lực đã công bố | Có |
| `RETIRED` | Không | Không nhận làm ngành hiện hành mới | Vẫn tra được mã, ý nghĩa và thời gian từng có hiệu lực |

`RETIRING` hữu ích khi cần chuyển một nhánh lớn, nhưng không phải lý do để để sản phẩm ở trạng thái lửng vô hạn. Phải có danh sách phần đã chuyển, phần còn chờ, người chịu trách nhiệm và điều kiện hoàn tất. Không báo cả nhánh đã ngừng nếu một phần sản phẩm vẫn đang dựa vào ngành đó để bán theo cấu hình cũ.

Trạng thái **hiển thị trên menu** cần được mô tả riêng. Một ngành còn hiệu lực để quản trị không nhất thiết xuất hiện trực tiếp trên menu. Ngược lại, trang cũ còn truy cập được không có nghĩa ngành đó vẫn đủ điều kiện dùng cho một giao dịch mới.

### 2.2. “Ngừng” khác “xóa”

Ngừng danh mục là quyết định cho nghiệp vụ mới. Xóa một mã đang được đơn, chính sách ưu đãi hoặc hồ sơ trả hàng tham chiếu có thể làm mất khả năng giải thích giao dịch. Vì vậy cần giữ được dấu lịch sử đủ để trả lời: dòng đã chốt thuộc phân loại nào, theo phiên bản nào và quy tắc nào đã áp dụng.

Không nhất thiết phải sao chép toàn bộ cây ngành vào từng đơn. Có thể lưu tham chiếu tới phiên bản không bị thay ý nghĩa hoặc lưu những căn cứ thực sự cần cho dòng. Điều bắt buộc về nghiệp vụ là **đơn cũ không đổi kết quả chỉ vì dữ liệu hiện hành đã đổi**.

Nếu một mã chưa từng được sử dụng, việc xóa bản nháp có thể là chính sách khác. Bài này không đồng nhất thao tác đó với ngừng một ngành đã có giao dịch. Không dùng cùng nút “Xóa” mà không làm rõ hai kết quả khác nhau.

## 3. Thiết kế quy tắc chuyển sản phẩm và chuyển nhánh cây

### 3.1. Chuyển quan hệ, không nhân bản hàng hóa

Một SKU có thể được tìm thấy qua nhiều vị trí điều hướng nhưng vẫn trỏ đến cùng mặt hàng bán được. Khi chuyển từ ngành cũ sang ngành mới, không tạo một SKU thứ hai chỉ để có trang mới. Nếu cần tái phân loại một biến thể mà không phải cả sản phẩm, phải xác định mô hình có cho phép mức phân loại đó không; không tự gán ở mức sản phẩm rồi làm mọi biến thể đổi theo.

Bộ bàn giao chuyển sản phẩm nên có những nội dung sau:

| Nội dung cần chốt | Ví dụ kết quả có thể kiểm chứng |
|---|---|
| Tập sản phẩm hoặc biến thể | Chỉ SKU `COC-A-300`; không chuyển mọi cốc của cùng thương hiệu |
| Quan hệ cũ và quan hệ mới | Ngành chính `COC` kết thúc; ngành chính `BAN-AN` bắt đầu |
| Vị trí điều hướng | Trang Quà tặng vẫn có thể dẫn tới cùng SKU nếu còn được xuất bản |
| Thời điểm và phiên bản | Bản `CAT-18` dùng từ điểm hiệu lực đã công bố |
| Thuộc tính bắt buộc của ngành mới | Kiểm tra đủ chất liệu, dung tích và quy cách trước khi công bố |
| Quy tắc thương mại có liên quan | Mã giảm theo `COC` không tự mở rộng sang `BAN-AN` |
| Ngoại lệ | Sản phẩm thiếu thuộc tính ngành mới ở lại hàng chờ, không tự điền giá trị giả |

Nếu chuyển ngành làm mất một thuộc tính bắt buộc, phải phân biệt **giá trị chưa biết** với **không áp dụng**. Gán “khác” cho mọi trường thiếu có thể giúp thao tác lưu thành công nhưng phá bộ lọc, mô tả và quyền ưu đãi. Bộ phận quản trị cần biết sản phẩm nào chưa đủ dữ liệu, thay vì nhận báo cáo “đã chuyển 100%” không phản ánh khả năng bán.

### 3.2. Chuyển nhánh cần tính cả hậu duệ và kế thừa

Khi chuyển một nhánh, lập phạm vi theo quan hệ thật, không theo chuỗi tên gần giống. Cần kiểm tra ít nhất:

- Ngành đích có nằm trong chính nhánh đang chuyển không; không cho cây tự trở thành con của nó.
- Các ngành con và sản phẩm có được chuyển cùng không; trường hợp chỉ đổi cha khác với đưa toàn bộ sản phẩm sang một ngành lá.
- Thuộc tính, điều kiện xuất bản hoặc ưu đãi có kế thừa từ cha cũ/cha mới không.
- Người quản trị có còn quyền quản lý phần đã chuyển không; quyền theo nhánh cũ không tự chứng minh quyền ở nhánh mới.
- Các đường tìm và bộ lọc có còn dẫn tới đúng tập SKU, không tạo kết quả trùng.
- Lịch sử trước chuyển có còn phân biệt được với dữ liệu hiện hành không.

Nếu ưu đãi được khai báo “áp dụng cho nhánh X gồm hậu duệ”, việc đổi cha có thể làm thay đổi tập đủ điều kiện mà không sửa nội dung mã ưu đãi. Đây vẫn là thay đổi thương mại cần nhìn thấy trong phân tích tác động, không phải một chỉnh sửa thuần điều hướng.

### 3.3. Khi quá trình chuyển chỉ hoàn tất một phần

Với một tập lớn, có thể không công bố mọi thay đổi cùng một lần. Phải lựa chọn rõ **đơn vị hiệu lực**: toàn bộ bộ phiên bản, từng nhánh hoặc từng sản phẩm. Không lấy trạng thái tiến độ công việc thay cho trạng thái hiện hành mà khách được dùng.

Ví dụ chọn công bố theo từng sản phẩm thì sản phẩm A dùng quan hệ mới sau khi bản A được duyệt; B vẫn dùng quan hệ cũ tới khi B sẵn sàng. Nếu cửa hàng cần toàn bộ chương trình ưu đãi đổi một lần, phải giữ bản chuẩn cũ cho đến khi gói thay đổi đủ điều kiện. Không để cùng một lần tính tiền lấy danh mục mới nhưng điều kiện ưu đãi còn từ bản cũ mà không có quy tắc kết hợp.

Khi gặp lỗi, kết quả cần trả lời được phần nào đã có hiệu lực, phần nào chưa. Chỉ hoàn tác phần còn an toàn để hoàn tác; không dùng việc khôi phục ngành cũ để xóa những đơn đã được chấp nhận hợp lệ trong khoảng chuyển. Đơn đó phải tiếp tục theo cam kết riêng của nó.

## 4. Ngừng danh mục và xử lý sản phẩm chưa được phân loại

### 4.1. Không ngừng một nhánh bằng cách làm mất toàn bộ lối bán

Trước khi ngừng, phân nhóm các sản phẩm liên quan:

| Nhóm | Quyết định cần có trước hiệu lực |
|---|---|
| Đã có ngành thay thế hợp lệ | Công bố quan hệ mới, kiểm tra thuộc tính và quy tắc thương mại |
| Còn bán qua vị trí điều hướng khác | Kiểm chứng vị trí đó trỏ đúng SKU và sản phẩm đủ điều kiện bán |
| Không còn phù hợp để bán mới | Thực hiện quy trình ngừng bán riêng, gồm cách xử lý giỏ và cam kết mở |
| Chưa có ngành đích hoặc thiếu dữ liệu | Đưa vào hàng chờ phân loại theo chính sách, không tự tuyên bố chuyển xong |
| Có đơn/giữ hàng/trả hàng đang mở | Giữ khả năng thực hiện và truy vết của giao dịch gốc theo quy tắc đã chốt |

Nếu sản phẩm phải ngừng vì lý do chất lượng hoặc không còn được phép cung cấp, đó là quyết định khác có thể tác động đơn đã nhận. Không dùng bài học này để khẳng định mọi đơn luôn phải giao bất kể lý do. Phải xác định sự kiện và quy trình xử lý riêng; một thao tác ngừng ngành tự nó không thay thế quyết định đó.

Đối với đường dẫn cũ, có thể chọn thông báo ngừng, trang giải thích hoặc chuyển tới trang thay thế phù hợp. Không âm thầm đưa khách đang xem cốc A sang sản phẩm B rồi giữ nguyên tên/giá như thể khách đã chọn B. Lối điều hướng mới không phải bằng chứng đồng ý thay sản phẩm.

### 4.2. “Chưa phân loại” là tình trạng cần xử lý, không phải một ngành thương mại mặc định

Một sản phẩm có thể chưa phân loại vì nhập mới, mất quan hệ sau thay đổi cây, thiếu thông tin hoặc có tranh chấp về ngành phù hợp. Cần lưu được lý do và đầu mối giải quyết để phân biệt các tình trạng này. Không nhét tất cả vào “Khác” rồi coi là đã quản trị xong.

Có hai lựa chọn nghiệp vụ khác nhau:

1. **Cho phép bán không cần ngành quản trị trong một phạm vi đã xác định.** Khi đó giá, thuộc tính và mọi quyền ưu đãi phải có căn cứ độc lập; không tự nhận ưu đãi theo ngành chưa tồn tại.
2. **Bắt buộc phân loại trước khi bán mới.** Khi chưa đạt, cho lưu bản nháp/hàng chờ nhưng không xuất bản hoặc không chấp nhận đặt mới, tùy chính sách cụ thể. Các đơn đã chốt vẫn truy vết được và không bị biến thành đơn nháp.

Cửa hàng trong ví dụ ở mục 7 chọn lựa chọn thứ hai: mỗi SKU đang bán mới phải có đúng một ngành quản trị chính còn hiệu lực và đủ dữ liệu. Nhiều vị trí điều hướng được phép, nhưng không thay thế yêu cầu ngành chính. Đây là chính sách của ví dụ, không phải kết luận mọi cửa hàng phải chặn bán khi thiếu ngành.

Hàng chờ cần có điều kiện ra rõ ràng: gán ngành phù hợp, bổ sung thuộc tính bắt buộc, kiểm tra điều kiện bán và phê duyệt lại. Gửi lại cùng yêu cầu phê duyệt không làm sản phẩm được xuất bản hai lần hoặc nhận thêm lượt ưu đãi. Không giao việc cho khách hàng tự chọn ngành ở bước thanh toán để thay trách nhiệm quản trị dữ liệu.

## 5. Giỏ hàng và điểm chốt quyết định cách xử lý thay đổi

### 5.1. Đừng dùng một thời điểm duy nhất cho mọi loại dữ liệu

Một giỏ đã lưu từ hôm trước không mặc nhiên có quyền dùng ngành và ưu đãi hôm trước. Một đơn đã được chấp nhận cũng không mặc nhiên phải tính lại theo hôm nay. Cần tách ba căn cứ:

| Căn cứ | Dùng để giải thích | Khi phân loại thay đổi |
|---|---|---|
| Dữ liệu hiện hành | Sản phẩm được tìm thấy và đủ điều kiện mua mới ở thời điểm xét | Có thể dùng quan hệ mới khi hiệu lực đã tới |
| Bản tính khách đã xem | Khách từng thấy điều kiện gì | Không tự coi là khách đã chấp nhận mọi thay đổi sau đó |
| Bản chốt được chấp nhận | Giá, phân bổ ưu đãi, mặt hàng và phạm vi nghĩa vụ của giao dịch | Bảo toàn để thực hiện và tính hậu mãi theo chính sách đã chốt |

Một phiên chốt có thể bảo đảm một số điều kiện trong thời hạn nhất định nếu cửa hàng chọn như vậy. Khi đó phải mô tả đúng điều được bảo đảm: giá, quyền ưu đãi, lượng hàng hay chỉ dữ liệu giao diện. Không suy từ việc còn mã phiên sang việc mọi điều kiện đều được khóa.

### 5.2. Cùng yêu cầu gửi lại không phải một lần mua mới theo ngành mới

Khi yêu cầu đặt đã được tiếp nhận trước điểm chuyển mà khách mất phản hồi, lần gửi lại cùng mã và cùng nội dung phải nối về kết quả của yêu cầu gốc. Không tạo đơn thứ hai chỉ vì quan hệ danh mục hiện tại khác với lúc tiếp nhận.

Nếu yêu cầu gốc chưa được chấp nhận và quy tắc của cửa hàng yêu cầu đánh giá theo bản hiện hành ở lúc chấp nhận, trả trạng thái hoặc kết quả phù hợp của chính yêu cầu đó. Không mập mờ giữa “tiếp tục xác minh giao dịch gốc” với “tự phát sinh một giao dịch mới giá khác”. Cùng mã nhưng đổi sản phẩm hoặc lượng phải bị nhận diện là xung đột, không âm thầm sửa nội dung đã chốt.

### 5.3. Giữ hàng theo mặt hàng và nguồn, không theo tên danh mục

Việc xuất hiện ở hai danh mục không tạo hai đơn vị tồn cho cùng SKU. Chuyển danh mục cũng không nhả rồi giữ lại hàng của đơn đã được chấp nhận nếu không có sự kiện nghiệp vụ cần điều chỉnh phân bổ.

Với sản phẩm cuối, hai yêu cầu mua sau chuyển vẫn phải tranh cùng một tài nguyên khả dụng. Nếu một yêu cầu đi từ trang cũ còn lưu tạm và một yêu cầu từ trang mới, tổng lượng giữ hợp lệ vẫn không được vượt tồn. Kiểm tra đủ điều kiện danh mục không thay thế thao tác giữ tài nguyên có kiểm soát, và giữ hàng thành công không tự chứng minh đã thu tiền.

## 6. Sơ đồ ra quyết định khi thay đổi có hiệu lực

```mermaid
flowchart TD
    A["Tiếp nhận chuyển hoặc ngừng danh mục"] --> B["Xác định quan hệ, phạm vi và bản hiệu lực"]
    B --> C["Kiểm tra sản phẩm và nhánh chịu tác động"]
    C --> D{"Có ngành đích hợp lệ theo chính sách?"}
    D -->|Không| E["Giữ hàng chờ phân loại và chỉ rõ hạn chế bán mới"]
    D -->|Có| F["Kiểm tra thuộc tính và tác động ưu đãi"]
    F --> G["Công bố quan hệ hiện hành đã được duyệt"]
    E --> H["Đánh giá các giỏ và giao dịch đang mở"]
    G --> H
    H --> I{"Đã có cam kết được chấp nhận?"}
    I -->|Chưa| J["Kiểm tra lại điều kiện và yêu cầu xác nhận thay đổi"]
    I -->|Có| K["Giữ căn cứ dòng đơn, lượng giữ và tiền đã chốt"]
    J --> L["Chấp nhận hoặc từ chối yêu cầu đúng chính sách"]
    K --> M["Thực hiện giao và hậu mãi theo giao dịch gốc"]
    L --> N["Đối chiếu kết quả và việc còn chờ"]
    M --> N
```

Sơ đồ tách **công bố phân loại hiện hành** khỏi **kết quả của từng giao dịch**. Một sản phẩm có thể bị hạn chế nhận đơn mới trong lúc đơn cũ vẫn được giao hoặc hoàn. Hàng chờ không phải nhánh cho phép bỏ kiểm tra; nó là kết quả có trạng thái, lý do và trách nhiệm xử lý.

## 7. Ví dụ hoàn chỉnh: chuyển ngành giữa lúc khách mua và trả một phần

### 7.1. Dữ kiện và chính sách của cửa hàng Gốm Mộc

Cửa hàng có hai ngành chính `COC` và `KHAY`, cùng trang điều hướng Quà tặng. SKU cốc A xuất hiện ở trang Quà tặng nhưng trước chuyển có ngành chính `COC`. Bản phân loại `CAT-18` sẽ chuyển cốc A sang ngành chính `BAN-AN`, rồi ngừng ngành `COC` khi mọi sản phẩm liên quan đã có kết quả xử lý hợp lệ.

Các chính sách giả định:

- Bán mới yêu cầu một ngành quản trị chính còn hiệu lực và đủ thuộc tính. Sản phẩm chưa có ngành đích hợp lệ được lưu nháp, không chấp nhận đặt mới.
- Mã giảm theo ngành là **10% tiền hàng thuộc ngành chính `COC`**; không áp vì sản phẩm xuất hiện tại một trang Quà tặng. Không có mức trần trong ví dụ.
- Sau giảm theo ngành, mã đơn giảm **90.000 đồng** nếu tiền hàng còn ít nhất **900.000 đồng**. Mã đơn được phép cộng với giảm ngành; phân bổ theo tỷ lệ tiền từng dòng sau giảm ngành.
- Phí giao là **30.000 đồng**, tách khỏi nền tính và phân bổ ưu đãi. Đây là tổng phí cho phương án giao đã chọn, không tự nhân đôi theo số kho.
- Không giữ giá hoặc quyền ưu đãi chỉ vì khách lưu giỏ. Trước khi chấp nhận đặt, hệ thống kiểm tra theo bản phân loại đang có hiệu lực và khách phải xác nhận nếu tổng tiền thay đổi.
- Đơn đã chấp nhận giữ căn cứ giá và phân bổ của thời điểm chốt. Khi chấp nhận trả một phần, không tính lại ưu đãi của phần giữ lại, không hoàn phí giao trong ca này và không tự cấp lại mã.
- Mỗi yêu cầu đặt hoặc hoàn có nhận diện chống lặp phù hợp với chủ thể và nội dung. Kết quả thu/hoàn chưa rõ phải được xác minh theo giao dịch gốc.

Tồn khả dụng trước giao dịch: cốc A có 1 chiếc tại `K-HN` và 2 chiếc tại `K-HCM`; khay B có 1 chiếc tại `K-HCM`. Không có lượng giữ khác hoặc lượng cách ly trong ca này. Giỏ đặt **2 cốc A, giá 300.000 đồng/chiếc**, và **1 khay B, giá 360.000 đồng**. Giá dùng trong bài là giá phải trả trước các khoản giảm đã mô tả, không có khoản cộng khác ngoài phí giao.

### 7.2. Bản chốt trước chuyển

Yêu cầu `R-41` được chấp nhận thành đơn `O-41` khi bản cũ còn hiệu lực. Phương án cấp hàng giữ 1 cốc tại K-HN, 1 cốc và 1 khay tại K-HCM.

| Thành phần | Trước giảm | Giảm ngành | Sau giảm ngành | Giảm mã đơn phân bổ | Tiền hàng khách trả |
|---|---:|---:|---:|---:|---:|
| L1: 2 cốc A | 600.000 | 60.000 | 540.000 | 54.000 | 486.000 |
| L2: 1 khay B | 360.000 | 0 | 360.000 | 36.000 | 324.000 |
| Tổng tiền hàng | 960.000 | 60.000 | 900.000 | 90.000 | 810.000 |

Tổng thu cần xác nhận là **840.000 đồng** gồm 810.000 tiền hàng và 30.000 phí giao. Mỗi cốc có tiền hàng thực trả **243.000 đồng**. Dấu phân loại cũ dùng để giải thích vì sao L1 nhận 60.000 đồng giảm ngành; trang Quà tặng không tạo thêm một lần giảm.

### 7.3. Giỏ chưa chốt sau chuyển không dùng lại bản tiền cũ

Một giỏ độc lập khác `C-42` có cùng lượng hàng nhưng chưa gửi yêu cầu được chấp nhận trước hiệu lực. Sau khi `CAT-18` có hiệu lực, cốc A không thuộc `COC` hiện hành nên không còn giảm ngành trong ca mua mới này. Mã đơn vẫn đủ ngưỡng vì nền tiền hàng là 960.000 đồng.

| Thành phần | Nền phân bổ mới | Giảm mã đơn | Tiền hàng mới |
|---|---:|---:|---:|
| 2 cốc A | 600.000 | 56.250 | 543.750 |
| 1 khay B | 360.000 | 33.750 | 326.250 |
| Tổng | 960.000 | 90.000 | 870.000 |

Tổng dự kiến mới là **900.000 đồng**, tăng 60.000 đồng so với bản 840.000 đã xem. Phải hiển thị thay đổi và nhận xác nhận theo chính sách, không tự thu 900.000 từ sự đồng ý với 840.000.

Đây chỉ là **bản tính độc lập để so sánh điều kiện giá**, không chứng minh C-42 giữ được hàng sau O-41. Ở tồn của luồng chính, sau O-41 chỉ còn 1 cốc và không còn khay khả dụng. C-42 muốn đặt cùng lượng sẽ còn gặp kiểm tra thiếu hàng; không dùng bảng tính tiền để báo thành công đơn mới.

### 7.4. Nhật ký đầu-cuối và kết quả bàn giao

| Mốc | Bằng chứng và hành động | Kết quả bắt buộc giữ |
|---|---|---|
| 1 | Khách chấp nhận bản tiền của R-41 trước hiệu lực chuyển | Hai dòng, ưu đãi, phí giao và chính sách hậu mãi được gắn đúng yêu cầu |
| 2 | O-41 được chấp nhận sau khi giữ đủ hàng | Giữ đúng 2 cốc và 1 khay; không tạo tồn mới theo số danh mục |
| 3 | Dịch vụ thanh toán xác nhận thu 840.000 | Ghi đã thu theo đúng giao dịch; chưa suy ra đã giao hàng |
| 4 | CAT-18 có hiệu lực; cốc A chuyển sang BAN-AN | Phân loại hiện hành đổi; dấu phân loại, tiền và lượng giữ của O-41 không đổi |
| 5 | Khách gửi lại R-41 cùng nội dung do mất phản hồi | Trả kết quả O-41, không tạo O-42 và không tính lại đơn thành 900.000 |
| 6 | Hai kho giao đúng phần đã phân bổ; khách nhận đủ | Lịch sử nhận theo phần lượng đủ 2 cốc, 1 khay |
| 7 | Cửa hàng chấp nhận trả 1 cốc A | Dành đúng 1 cốc trong lượng còn đủ điều kiện trả; tạo nghĩa vụ hoàn 243.000 |
| 8 | Gửi thực hiện hoàn; phản hồi chưa rõ | Hiện đang xác minh/đang hoàn; không nói khách đã nhận tiền và không tạo hoàn mới mù |
| 9 | Xác nhận hoàn 243.000 thành công | Tổng thu 840.000, tổng hoàn 243.000, thu ròng 597.000; cốc còn lại và khay giữ nguyên quyền lợi |
| 10 | Thông báo hoàn của cùng giao dịch được nhận lại | Không tăng tổng hoàn, không nhận trả thêm một cốc hoặc tự cộng hàng bán lại |

Đối soát sau khi hoàn thành: **243.000 đồng** cho cốc khách giữ lại + **324.000 đồng** cho khay + **30.000 đồng** phí giao = **597.000 đồng**. Dòng L1 từng giao 2, đã chấp nhận trả 1; không sửa số đặt gốc thành 1 để làm báo cáo “đẹp”. Việc cốc trả có thể bán lại không phụ thuộc ngành hiện tại một mình mà còn cần kiểm nhận và điều kiện khả dụng.

Các quyết định thiết kế đáng chú ý:

1. **Dùng danh tính SKU ổn định khi chuyển ngành** để tồn và đơn không bị nhân bản giữa trang cũ/trang mới.
2. **Tách bản tiền đã xem và bản chốt được chấp nhận** để C-42 được kiểm tra lại nhưng O-41 không bị đổi giá ngầm.
3. **Giữ căn cứ ưu đãi theo dòng đã chốt** để hoàn 243.000, không dùng tiền thực trả 271.875/chiếc của bản tính mới.
4. **Định danh yêu cầu và nghĩa vụ tiền** để đổi danh mục hoặc nhận tin lặp không tạo thêm đơn, giữ hàng hay hoàn tiền.
5. **Theo dõi các phần lượng đang xử lý** để một yêu cầu trả mới không chiếm lại chiếc đã dành cho khoản hoàn còn chờ.

### 7.5. Các nhánh ngoại lệ độc lập

- **Sản phẩm X chưa có ngành đích:** cho lưu bản nháp/hàng chờ và chỉ rõ dữ liệu thiếu; theo chính sách mẫu không chấp nhận đặt mới. Nếu X đã nằm trên đơn cũ, vẫn tra và xử lý giao dịch đó theo căn cứ đã chốt. Không xóa X khỏi lịch sử.
- **Một sản phẩm trong nhánh chưa đủ thuộc tính mới:** không gán nhãn “đã chuyển toàn bộ” để ngừng nhánh cũ. Chọn rõ giữ bản cũ chưa công bố hoặc công bố từng phần theo đơn vị hiệu lực đã thống nhất; báo đúng phần còn chờ.
- **Hai khách tranh chiếc cốc cuối sau O-41:** chỉ còn 1 cốc K-HCM; yêu cầu từ trang cũ và trang mới đều dùng cùng lượng đó. Tối đa một yêu cầu giữ thành công. Không khôi phục ngành COC để biến một chiếc thành hai.
- **Yêu cầu trả khác mã nhưng cùng chiếc:** chống lặp theo mã chưa đủ; còn phải kiểm tra phần lượng đã dành cho yêu cầu đang mở. Không cho hai nghĩa vụ hoàn cùng 243.000 đối với cùng một đơn vị hàng.
- **Đã tính giá mới nhưng khách không xác nhận:** không coi việc khách ở lại trang là chấp nhận; không thu và không báo đơn thành công theo bản 900.000. Xử lý giỏ/phiên theo thời hạn và chính sách đã mô tả.

## 8. Tiêu chí nghiệm thu theo ranh giới nghiệp vụ

**AC1 — Chuyển phân loại không tạo SKU hoặc tồn mới.** Given cùng cốc A đang xuất hiện ở trang cũ và trang mới, When quan hệ ngành chính chuyển sang BAN-AN, Then hai lối vẫn trỏ đúng một mặt hàng; tổng khả dụng không tăng chỉ vì có hai vị trí hiển thị.

**AC2 — Không ngầm đổi ngành của mọi biến thể.** Given yêu cầu chỉ nêu một tập biến thể và mô hình cho phép phân loại ở mức đó, When công bố thay đổi, Then đúng tập đã duyệt đổi quan hệ; các biến thể khác không bị chuyển do cùng tên sản phẩm cha. Nếu mô hình không cho phép, yêu cầu phải được xử lý rõ trước công bố, không âm thầm mở rộng phạm vi.

**AC3 — Giỏ cũ thấy thay đổi trước khi chấp nhận.** Given C-42 mới xem bản 840.000 và chưa có cam kết giá được bảo đảm, When tính lại sau CAT-18, Then thông báo căn cứ thay đổi, bản 900.000 cùng điều kiện hàng thực tế; không tự thu theo giá mới.

**AC4 — Ngừng danh mục không đổi đơn đã chốt.** Given O-41 đã chấp nhận 840.000, When COC ngừng dùng cho giao dịch mới, Then dòng cũ vẫn truy vết được và tiền hoàn 1 cốc của ca này vẫn là 243.000 theo điều kiện đã chốt.

**AC5 — Yêu cầu đặt gửi lại sau hiệu lực.** Given R-41 đã có O-41, When nhận lại cùng mã và cùng nội dung sau chuyển, Then trả kết quả của O-41; không tạo đơn, giữ tồn hoặc thu thêm. Cùng mã nhưng nội dung khác được trả xung đột theo thiết kế.

**AC6 — Tranh chiếc cuối không phụ thuộc đường vào.** Given chỉ 1 cốc khả dụng và không có giữ trước cho hai yêu cầu mới, When hai yêu cầu từ hai lối danh mục cùng được xử lý, Then tổng lượng giữ hợp lệ không vượt 1; yêu cầu không giữ được không bị báo đã có hàng.

**AC7 — Thiếu phân loại có kết quả rõ.** Given X không có ngành chính còn hiệu lực, When xuất bản hoặc đặt mới theo chính sách cửa hàng mẫu, Then bị giữ ở đúng bước có lý do và đầu mối; không tự nhận ưu đãi của ngành đã ngừng. Đơn cũ không bị xóa hoặc hủy chỉ vì phép kiểm này.

**AC8 — Không hoàn chồng khi đổi danh mục.** Given 1 cốc của O-41 đang được dành cho yêu cầu trả và hoàn chưa rõ, When có yêu cầu khác cùng đơn vị hoặc nhận tin hoàn cũ lần nữa, Then đối chiếu phần lượng/nghĩa vụ đang tồn tại; không tạo thêm hoàn và không tính theo ngành hiện hành.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa trong đặc tả |
|---|---|---|
| Ngừng danh mục là xóa mọi sản phẩm bên dưới | Mất lối mua, dữ liệu và tham chiếu của đơn cũ | Phân nhóm sản phẩm, xác định ngành đích/hàng chờ và tách quy trình ngừng bán |
| Tạo bản sao SKU cho ngành mới | Nhân tồn, tách lịch sử và có thể bán hai lần chiếc cuối | Chuyển quan hệ, giữ danh tính mặt hàng; định danh vị trí điều hướng riêng |
| Chỉ sửa cha cây, không xét điều kiện kế thừa | Ưu đãi hoặc thuộc tính thay đổi ngoài dự kiến | Phân tích hậu duệ và nguồn kế thừa trước hiệu lực |
| Sản phẩm không phân loại thì hưởng mọi ưu đãi | Cấp giảm không có căn cứ, sai tiền phải trả | Định nghĩa chính sách đủ điều kiện; thiếu căn cứ không biến thành “đủ mọi ngành” |
| Gán mọi sản phẩm thiếu vào “Khác” để hoàn tất | Che dữ liệu thiếu, làm sai bộ lọc và quyền bán | Hàng chờ có lý do, người xử lý và điều kiện ra, không giả dữ liệu |
| Lấy danh mục hiện tại để tính hoàn đơn cũ | Hoàn sai vì giá/ưu đãi khác lúc khách mua | Dùng dấu dòng và phân bổ đã chốt, theo dõi lượng/tiền còn có thể hoàn |
| Chuyển ngành là nhả rồi giữ lại mọi đơn mở | Mất phần hàng đã cam kết hoặc giữ trùng | Giữ phân bổ theo giao dịch; chỉ điều chỉnh khi có sự kiện được phép |
| Dùng mã yêu cầu mới cho mỗi lần mất phản hồi | Tạo đơn/thu/hoàn trùng khi bản danh mục đã đổi | Nối về giao dịch gốc, xử lý kết quả chưa rõ và kiểm tra cả nghĩa vụ cùng phần lượng |
| Báo chuyển toàn bộ khi một phần còn lỗi | Ngừng ngành cũ quá sớm, sản phẩm rơi khỏi phạm vi bán | Chọn đơn vị công bố, ghi tiến độ theo kết quả thật và không đánh đồng hàng chờ với hoàn tất |

## Bài thực hành

### Bài 1 — Phân loại yêu cầu và lập kết quả chuyển

Cửa hàng có ngành chính `CUOC-SONG` với hai ngành con `COC` và `KHAY`; trang Quà tặng tuyển chọn sản phẩm ở cả hai. Quản trị yêu cầu bỏ trang Quà tặng khỏi menu, chuyển COC sang dưới `BAN-AN`, giữ nguyên mã COC và các SKU. Ưu đãi V chỉ áp dụng nhánh CUOC-SONG và các hậu duệ hiện hành tại lúc chấp nhận đặt. Sản phẩm D thuộc COC nhưng thiếu thuộc tính bắt buộc của cha mới. Cửa hàng chỉ công bố toàn bộ nhánh khi dữ liệu đủ, không công bố từng phần.

Hãy chỉ ra hai loại thay đổi khác nhau; xác định tác động tới V, tới tồn SKU và tới D; viết điều kiện để công bố và điều gì không được tự làm với đơn đã chốt. Không coi việc bỏ trang Quà tặng là ngừng mọi sản phẩm được tuyển chọn.

### Bài 2 — Hoàn theo bản chốt, không theo ngành mới

Đơn đã thu gồm 2 bình cùng dòng, giá 250.000 đồng/bình; tại lúc chốt dòng được giảm ngành 10% và giảm đơn thêm 45.000 đồng cho chính dòng đó. Phí giao riêng 20.000 đồng. Sau khi giao đủ, sản phẩm chuyển sang ngành không được giảm; giá niêm yết hiện tại tăng lên 280.000 đồng. Cửa hàng chấp nhận trả 1 bình, không tính lại giảm của bình giữ lại, không hoàn phí giao và chia đều ưu đãi cho hai bình.

Tính tổng thu ban đầu, tiền hoàn được duyệt và thu ròng sau khi hoàn thành. Liệt kê ba căn cứ cần giữ để bảo vệ kết quả trước việc đổi ngành hoặc giá hiện tại; nêu kết quả khi chỉ mới gửi hoàn mà chưa biết thành công.

### Bài 3 — Sản phẩm chưa phân loại và chiếc cuối

Chính sách cửa hàng bắt buộc ngành chính còn hiệu lực trước đặt mới. SKU Z có đúng 1 chiếc khả dụng nhưng quan hệ ngành cũ đã kết thúc, ngành đích chưa được duyệt. Khách K1 gửi R1, chưa có đơn được chấp nhận hoặc giữ hàng. Sau khi bị thông báo chưa đủ điều kiện, K1 gửi lại R1 cùng nội dung. Sau đó quản trị duyệt ngành mới; K1 gửi yêu cầu mới R2 và K2 gửi yêu cầu độc lập R3 cùng mua 1 chiếc. Không có giữ trước, không bán vượt tồn, chỉ khởi tạo thu khi giữ thành công.

Hãy lập kết quả cho R1 trước khi duyệt và lần gửi lại; xác định các nhánh hợp lệ của R2/R3 sau duyệt; viết ba bất biến về số đơn, lượng giữ và tiền. Không tự kết luận K1 thắng vì được nhắc trước; không dùng việc phân loại được duyệt để tự biến R1 bị từ chối thành một đơn thành công không có xác nhận mới.

### Bài 4 — Bàn giao thay đổi phân loại khi hoàn tiền còn đang xử lý

Đây là ca độc lập tại cửa hàng Mây. Đơn O-73 đã thu thành công, giao đủ 2 bình P giá 240.000 đồng/bình và 1 khay Q giá 240.000 đồng. P thuộc ngành chính BINH lúc chốt nên được giảm ngành 25%; Q không được giảm ngành. Sau giảm ngành, mã đơn giảm 60.000 đồng nếu tiền hàng đạt ít nhất 600.000 đồng, phân bổ theo tỷ lệ tiền từng dòng sau giảm ngành. Phí giao riêng 30.000 đồng không được giảm. Chia đều ưu đãi cho hai bình P. Không có thuế hoặc khoản cộng khác.

Sau giao, cửa hàng đã chấp nhận trả đúng một bình P, dành phần lượng đó cho hồ sơ T73 và khởi tạo hoàn theo căn cứ đã chốt; chưa nhận được kết quả hoàn. Không có lần trả hay hoàn nào khác. Chính sách không tính lại giảm của phần giữ lại và không hoàn phí giao. Cùng lúc, phiên bản CAT-9 chuyển P sang BAN-AN, nơi P không được giảm ngành, rồi ngừng BINH. Cửa hàng bắt buộc có ngành chính hiện hành trước khi nhận đơn mới; SKU W còn 5 chiếc vật lý nhưng ngành cũ đã kết thúc và chưa có ngành đích được duyệt.

Một khách khác mở giỏ mới có đúng 2 bình P và 1 khay Q, giá niêm yết không đổi. Bản tính giỏ này chỉ dùng để so sánh giá, không phải bằng chứng đã giữ hàng. Khách của O-73 gửi lại T73 cùng nội dung, sau đó có yêu cầu khác mã nhưng cũng nhắm đúng bình đã dành cho T73.

Hãy bàn giao: (a) bảng tiền cũ và bản tính mới; (b) trạng thái lượng trả, khoản hoàn và thu ròng hiện tại so với sau khi hoàn thành; (c) kết quả cho hai yêu cầu gửi lại/chồng phần lượng và cho việc đặt mới W; (d) ba tiêu chí Given–When–Then bảo vệ giao dịch qua thời điểm CAT-9. Không lấy tồn vật lý của W làm bằng chứng đủ quyền bán và không coi CAT-9 là sự kiện xác nhận hoàn thành khoản hoàn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Bỏ trang Quà tặng là thay đổi điều hướng/tuyển chọn; chuyển COC là thay đổi quan hệ cha của nhánh quản trị. Sau chuyển có hiệu lực, COC không còn là hậu duệ CUOC-SONG nên giao dịch mới theo chính sách V không được lấy COC làm căn cứ đủ điều kiện. Quan hệ mới không tăng hoặc giảm tồn của các SKU một cách tự động. D chưa đủ dữ liệu làm gói toàn nhánh chưa đủ điều kiện công bố; phải bổ sung/duyệt đúng thuộc tính và kiểm tra tác động trước khi chuyển toàn bộ. Không tự điền giá trị giả, không tuyên bố xong riêng các sản phẩm đã sẵn sàng trong khi chính sách yêu cầu nguyên nhánh. Đơn đã chốt giữ căn cứ cũ để thực hiện và hậu mãi; không xóa hoặc tính lại vì chuyển cha.

**Bài 2.** Tiền hàng trước giảm `2 × 250.000 = 500.000`; giảm ngành 50.000 còn 450.000; giảm đơn 45.000 còn 405.000. Tổng thu ban đầu **425.000 đồng**, gồm 405.000 tiền hàng và 20.000 phí giao. Mỗi bình thực trả 202.500 nên tiền hoàn được duyệt là **202.500 đồng**. Sau hoàn thành, thu ròng **222.500 đồng** = 202.500 cho bình giữ lại + 20.000 phí giao. Cần giữ định danh dòng/đơn vị và lượng đủ điều kiện; giá cùng thứ tự/phân bổ giảm đã chốt; chính sách trả và lịch sử/nghĩa vụ hoàn. Giá 280.000 hiện tại và ngành mới không thay thế các căn cứ đó. Khi hoàn chưa rõ kết quả, vẫn ghi nhận nghĩa vụ được duyệt nhưng chưa trừ thành khoản hoàn thành công hoặc thông báo khách đã nhận tiền; đối chiếu giao dịch gốc, không gửi một khoản hoàn mới mù.

**Bài 3.** R1 chưa đủ điều kiện danh mục theo chính sách nên không được chấp nhận đặt, không giữ chiếc và không thu tiền. Lần gửi lại cùng mã/cùng nội dung nhận lại kết quả hoặc trạng thái của chính R1, không tạo tác động mới. Khi ngành mới được duyệt, R2 và R3 là hai yêu cầu mới phải kiểm tra điều kiện và tranh cùng một chiếc. Có thể R2 giữ thành công/R3 không giữ được, hoặc ngược lại; không có nhánh cả hai giữ hợp lệ. Ba bất biến: tổng số đơn được chấp nhận thành công cho chiếc đó không vượt 1; tổng lượng giữ hợp lệ không vượt 1; chỉ yêu cầu giữ thành công được khởi tạo thu và gửi lại không tạo lần thu độc lập. Chưa có bằng chứng thu thì không ghi đã thu. Duyệt phân loại không tự cấp lại hay nhân bản tồn và không tự thay kết quả lịch sử của R1.

**Bài 4.** Bảng tiền của hai nhánh độc lập:

| Thành phần | O-73 theo bản chốt cũ | Giỏ mua mới theo CAT-9 |
|---|---:|---:|
| P trước giảm | 480.000 | 480.000 |
| Giảm ngành của P | 120.000 | 0 |
| Nền tiền P sau giảm ngành | 360.000 | 480.000 |
| Nền tiền Q | 240.000 | 240.000 |
| Tổng nền xét mã đơn | 600.000, đạt ngưỡng | 720.000, đạt ngưỡng |
| Giảm mã đơn phân bổ P / Q | 36.000 / 24.000 | 40.000 / 20.000 |
| Tiền hàng P / Q sau mọi giảm | 324.000 / 216.000 | 440.000 / 220.000 |
| Phí giao | 30.000 | 30.000 |
| Tổng | **570.000** | **690.000** |

Mỗi bình P của O-73 thực trả `324.000 / 2 = 162.000 đồng`. Bản tính mới tăng 120.000 đồng nhưng không được thay số tiền hoàn bằng 220.000 đồng/bình của CAT-9. Phân loại hiện hành phục vụ lần mua mới; bản chốt cũ vẫn là căn cứ hậu mãi.

| Điểm quan sát của O-73 | Phần lượng và nghĩa vụ | Tiền có bằng chứng |
|---|---|---|
| Hiện tại | Đã giao 2 bình; 1 bình đã được chấp nhận trả và dành cho T73; chưa đủ dữ kiện kết luận đã nhập lại kho | Thu thành công 570.000; hoàn thành công 0; nghĩa vụ hoàn đang xử lý 162.000; thu ròng thực tế hiện tại 570.000 |
| Sau xác nhận T73 hoàn thành | Hoàn tất đúng nghĩa vụ T73, không tăng số lượng trả thêm | Tổng hoàn thành công 162.000; thu ròng **408.000** = 162.000 cho bình giữ lại + 216.000 cho khay + 30.000 phí giao |

Gửi lại T73 nối tới kết quả/tiến độ của chính T73, không khởi tạo hoàn thứ hai. Yêu cầu khác mã không được tạo nghĩa vụ thứ hai cho đúng bình đã dành, dù khoản hoàn trước chưa thành công; một bình còn lại không bị coi đã trả chỉ để đóng cả dòng. W ở hàng chờ phân loại, chưa được nhận đơn mới theo chính sách; 5 chiếc vật lý không tạo ngành đích hoặc quyền ưu đãi. Các cam kết cũ của W, nếu có, phải được xét riêng theo căn cứ gốc, không tự hủy chỉ vì chặn mua mới.

Ba tiêu chí có thể kiểm thử:

1. **Given** O-73 đã thu 570.000 và T73 đang xử lý, **When** CAT-9 chuyển P/ngừng BINH, **Then** bản chốt và nghĩa vụ hoàn vẫn là 162.000; CAT-9 không tự đổi thu ròng thành 408.000 trước bằng chứng hoàn.
2. **Given** đúng một bình đã dành cho T73, **When** nhận lại T73 hoặc yêu cầu khác mã cho cùng bình, **Then** không tạo nghĩa vụ hoàn trùng; lượng đang được dành vẫn là một, không chiếm luôn bình còn lại. Khi xác nhận thành công được nhận lặp, tổng hoàn vẫn 162.000.
3. **Given** W chưa có ngành đích được duyệt và P có bản tính mới 690.000, **When** xét mua mới, **Then** W bị chặn theo đúng lý do; giỏ P phải xác nhận tiền mới và kiểm tra hàng thực tế trước chấp nhận. Không dùng thành công của O-73 hoặc số tồn W để bỏ hai kiểm tra đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ngừng một danh mục không đủ căn cứ kết luận mọi sản phẩm bên dưới phải ngừng bán hoặc mọi đơn đang mở phải hủy?
2. Chuyển một nhánh sang cha mới có thể làm thay đổi ưu đãi dù cấu hình của mã giảm không bị sửa như thế nào?
3. Khi nào “chưa phân loại” phải là hàng chờ thay vì tự gán vào nhóm “Khác”? Vì sao lựa chọn này không tự quyết định hậu mãi của đơn cũ?
4. Nếu công bố theo từng sản phẩm, bằng chứng nào cần có để báo tiến độ mà không khiến khách mua bằng tổ hợp dữ liệu cũ/mới chưa được cho phép?
5. Vì sao đối chiếu hoàn tiền cần tính phần lượng và nghĩa vụ đang xử lý, không chỉ tổng số tiền đã hoàn thành công?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Danh mục, quyền bán và cam kết đơn có vòng đời riêng.** Sản phẩm có thể đã có ngành thay thế hoặc còn được tìm qua lối khác; đơn đã chấp nhận giữ căn cứ để thực hiện và hậu mãi. Nếu cần ngừng bán hay hủy vì lý do riêng, phải có quyết định và phạm vi xử lý tương ứng, không suy từ thao tác ngừng ngành.
2. **Điều kiện dựa vào quan hệ hiện hành có thể đổi tập khớp.** Một mã áp nhánh cha và hậu duệ có thể bao gồm hoặc loại bỏ sản phẩm sau khi đổi cha. Vì vậy phải kiểm tra phạm vi kế thừa và thời điểm hiệu lực, dù biểu thức mã giảm giữ nguyên.
3. **Khi chưa biết ngành đúng, thiếu thuộc tính hoặc chưa được duyệt theo chính sách.** Gán “Khác” để qua bước lưu che mất thiếu hụt và có thể cấp quy tắc sai. Hàng chờ mô tả khả năng dùng cho nghiệp vụ mới; quyền lợi của đơn cũ vẫn phải truy về bản chốt, không lấy tình trạng phân loại hôm nay để xóa lịch sử.
4. **Cần nhận diện đơn vị công bố, phiên bản và kết quả hiệu lực của từng sản phẩm.** Phần đã duyệt dùng đúng bộ dữ liệu đã được cho phép; phần chưa sẵn sàng phải giữ bản cũ hoặc hàng chờ theo chính sách. Tỷ lệ công việc đã làm không thay cho bằng chứng bộ điều kiện khách được mua; không báo toàn nhánh đã chuyển nếu còn phần chưa hợp lệ.
5. **Một nghĩa vụ chưa hoàn thành vẫn có thể đã dành phần lượng và tiền.** Chỉ trừ những lần hoàn thành công sẽ cho phép yêu cầu khác mã chiếm lại cùng đơn vị, tạo hai khoản hoàn cho một lần trả. Phải phân biệt lượng còn được xét, tiền còn có thể duyệt và tiền đã thực sự trả lại, rồi cập nhật mỗi sự kiện đúng một lần.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ đối tượng đổi là quan hệ sản phẩm, cha nhánh, vị trí điều hướng hay trạng thái bán; không dùng cùng nhãn để che khác biệt.
- [ ] Xác định tập sản phẩm/hậu duệ và mức phân loại chịu tác động, không tự mở rộng từ một biến thể ra cả sản phẩm.
- [ ] Kiểm tra ngành đích, chu trình cây, thuộc tính bắt buộc và quyền quản trị trước công bố.
- [ ] Chọn đơn vị hiệu lực và phiên bản; phần lỗi hoặc chưa đủ dữ liệu không bị báo đã chuyển thành công.
- [ ] Phân tích ưu đãi/thuộc tính kế thừa sau đổi cha và xác định thời điểm dùng quy tắc cũ hoặc mới.
- [ ] Định nghĩa hàng chờ chưa phân loại có lý do, người xử lý và điều kiện ra; không tự cấp ngành hoặc ưu đãi mặc định.
- [ ] Giỏ chưa chốt được kiểm tra lại và xác nhận thay đổi tiền/quyền lợi; không dùng bản đã xem làm sự chấp nhận mới.
- [ ] Dòng đơn cũ giữ được SKU, giá, phân bổ ưu đãi và căn cứ phân loại đã chốt để xử lý giao và hoàn.
- [ ] Hai đường danh mục dùng cùng tài nguyên tồn; tranh chiếc cuối không tạo thêm SKU, lượng giữ hoặc đơn thành công.
- [ ] Gửi lại cùng yêu cầu nối về giao dịch gốc; yêu cầu khác mã cũng được kiểm tra phần lượng đã dành để tránh hoàn chồng.
- [ ] Phân biệt nghĩa vụ hoàn, hoàn đang xử lý và hoàn thành công; chuyển/ngừng ngành không tự làm thay đổi các số dư đó.

## 9. Ghi nhớ khi bàn giao thay đổi phân loại

Một kế hoạch thay đổi danh mục có thể hoàn tất về thao tác mà vẫn chưa hoàn tất về nghiệp vụ nếu chưa biết sản phẩm nào được bán mới, giỏ nào cần xác nhận lại hoặc đơn nào phải giữ căn cứ cũ. Hãy kiểm chứng ba lớp riêng: phân loại hiện hành; cam kết được chấp nhận; việc thực hiện hàng và tiền.

Ngừng một ngành không phải lệnh hủy đơn; thiếu phân loại không phải quyền dùng mọi ưu đãi; chuyển nơi xuất hiện không phải tạo thêm tồn. Với mỗi dòng đã chốt, cần giải thích được mặt hàng nào, giá nào, căn cứ ưu đãi nào, lượng nào đã giữ/giao/trả và số tiền nào còn chờ hoàn. Làm rõ các ranh giới đó giúp thay cây danh mục mà không thay ngầm quyền lợi của khách.

## Tài liệu tham khảo

1. [commercetools — Categories API](https://docs.commercetools.com/api/projects/categories). Tra cứu các hành động đổi cha, đổi dữ liệu ngành và xóa ngành; dùng để đặt câu hỏi về phạm vi cây, tham chiếu sản phẩm và kết quả sau thay đổi. Cơ chế xóa của một nền tảng không thay cho quyết định lưu căn cứ giao dịch trong thiết kế cửa hàng.
2. [Shopify Help Center — Shopify's Standard Product Taxonomy](https://help.shopify.com/en/manual/products/details/product-category). Tra cứu gán/thay đổi danh mục sản phẩm và liên hệ với dữ liệu thuộc tính theo ngành; đối chiếu việc kiểm tra giá trị cần giữ khi tái phân loại. Không đồng nhất taxonomy chuẩn này với mọi menu điều hướng hoặc bộ sưu tập.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ/một phần và lựa chọn liên quan số lượng, tiền, phí giao và nhập lại tồn. Dùng để rà những quyết định hậu mãi cần mô tả riêng, không suy tiền hoàn hoặc hàng sẵn bán từ thay đổi danh mục.
