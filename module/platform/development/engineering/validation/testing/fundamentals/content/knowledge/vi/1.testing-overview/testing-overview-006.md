# Kiểm thử cung cấp bằng chứng gì cho người ra quyết định?

> **Chương:** Bức tranh kiểm thử  
> **Phạm vi:** Nền tảng kiểm thử phần mềm (Validation & Testing Fundamentals)  
> **Thông điệp chính:** Giá trị của kiểm thử nằm ở **bằng chứng có thể kiểm tra lại** về hành vi hệ thống, chất lượng và rủi ro còn lại. Bằng chứng giúp nhóm sản phẩm quyết định phát hành, sửa lỗi, bổ sung kiểm thử hoặc chấp nhận rủi ro một cách có căn cứ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **kết quả quan sát được**, **nhận định từ kết quả** và **quyết định kinh doanh/kỹ thuật**.
2. Giải thích kiểm thử cung cấp những loại bằng chứng nào về yêu cầu, hành vi thực tế, mức bao phủ, lỗi và rủi ro.
3. Liên hệ bằng chứng với **verification**, **validation**, các cấp độ và loại kiểm thử.
4. Nhận diện thông tin cần có để một test case và một lần chạy kiểm thử đáng tin cậy, có thể tái hiện.
5. Đọc báo cáo kiểm thử, phân tích các giới hạn của chỉ số và đề xuất quyết định phù hợp với rủi ro.

## 2. Tình huống mở đầu: Có nên phát hành tính năng thanh toán?

Một ứng dụng bán vé chuẩn bị phát hành phiên bản có thanh toán trực tuyến. Nhóm phát triển nói: “Đã chạy 30 test case, 26 test case pass, tỷ lệ pass là 86,7%”. Người quản lý sản phẩm cần quyết định phát hành tối nay.

Con số 86,7% **chưa đủ** để trả lời. Người quyết định còn cần biết:

- Bốn test case còn lại **fail** hay **blocked**? Chúng kiểm tra tình huống nào?
- Một tình huống quan trọng như **nhận hai thông báo thanh toán trùng nhau** đã được kiểm thử chưa?
- Các kết quả được ghi nhận trên phiên bản và môi trường nào? Có tương đồng với môi trường dự kiến phát hành không?
- Các lỗi đang mở gây ảnh hưởng gì đến người mua, đối tác thanh toán và vận hành? Có cách giảm thiểu đáng tin cậy không?
- Điều gì **chưa được kiểm thử**, hoặc không thể kiểm thử trong thời gian hiện tại?

Nếu 26 test case pass chỉ gồm hiển thị giao diện và thao tác thông thường, còn một lỗi có thể khiến khách bị trừ tiền hai lần vẫn mở, việc phát hành mang rủi ro lớn. Ngược lại, một lỗi hiển thị ít ảnh hưởng, có giải pháp tạm thời rõ ràng, có thể được chấp nhận theo tiêu chí phát hành đã thống nhất.

**Kiểm thử không trực tiếp quyết định “phát hành hay không”.** Kiểm thử tạo ra thông tin được kiểm chứng để những người có thẩm quyền cân nhắc tác động kinh doanh, kỹ thuật, pháp lý và mức rủi ro chấp nhận được.

## 3. Bằng chứng kiểm thử là gì?

**Bằng chứng kiểm thử (test evidence)** là tập hợp dữ liệu có thể truy vết, cho thấy **điều gì đã được kiểm tra, bằng cách nào, trong điều kiện nào, quan sát thấy gì, và kết quả đó hỗ trợ kết luận nào**.

Một tuyên bố “tính năng hoạt động tốt” là ý kiến. Một bằng chứng cụ thể hơn là:

> Trên bản dựng `v1.4.0-rc3`, môi trường staging dùng cổng thanh toán sandbox, test case `PAY-02` gửi lại cùng một thông báo thanh toán hai lần cho một đơn hàng. Hệ thống chỉ tạo một vé, nhưng lịch sử giao dịch ghi nhận hai lệnh thu tiền. Test case **fail**; đã lưu request ID, thời điểm chạy và mã lỗi `BUG-27`.

Ví dụ trên cho biết **phạm vi quan sát**. Nó chưa chứng minh mọi giao dịch ngoài production đều bị trừ hai lần; nhóm cần điều tra thêm. Nhưng đây là cơ sở đủ cụ thể để khoanh vùng nguy cơ và ưu tiên xử lý.

### 3.1. Ba tầng thông tin cần tách biệt

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| **Quan sát (observation)** | Hệ thống thực sự trả về gì? | Hai bản ghi thu tiền xuất hiện sau hai callback giống nhau. |
| **Đánh giá (assessment)** | Kết quả có đáp ứng tiêu chí mong đợi không? | Không đáp ứng quy tắc “một đơn chỉ được thu tiền một lần”; `PAY-02` fail. |
| **Quyết định (decision)** | Với tác động và mức rủi ro này, cần làm gì? | Tạm hoãn phát hành luồng thanh toán cho đến khi sửa và kiểm thử lại. |

Nhóm kiểm thử cần mô tả trung thực phần quan sát, lý giải tiêu chí đánh giá và công khai các giả định. Quyền chấp nhận rủi ro phát hành thường thuộc chủ sở hữu sản phẩm hoặc cơ chế phê duyệt đã được tổ chức quy định.

### 3.2. Bằng chứng tốt cần có những thuộc tính nào?

| Thuộc tính | Cách thể hiện | Nếu thiếu thì sao? |
|---|---|---|
| **Liên quan** | Gắn với yêu cầu, câu hỏi kinh doanh hoặc rủi ro cụ thể. | “100 test pass” có thể không liên quan đến rủi ro quan trọng nhất. |
| **Kiểm chứng được** | Có expected result, actual result, log, ảnh, trace hoặc kết quả đối soát. | Khó phân biệt lỗi sản phẩm với nhận định cảm tính. |
| **Truy vết được** | Có mã yêu cầu, test case, build/commit, defect và người thực hiện. | Không biết thay đổi nào đã được kiểm tra. |
| **Tái hiện được** | Ghi dữ liệu đầu vào, bước thực hiện, môi trường và cấu hình. | Không thể điều tra hoặc xác nhận đã sửa lỗi. |
| **Đúng thời điểm** | Ghi thời gian và bản dựng được chạy; làm rõ thay đổi kể từ lần chạy. | Kết quả trên bản cũ có thể đã hết giá trị. |
| **Minh bạch giới hạn** | Nêu các trường hợp chưa chạy, bị chặn, giả lập hoặc khác production. | Người đọc tưởng đã kiểm tra cả phần thực tế chưa được kiểm tra. |

Một video hoặc ảnh chụp màn hình có thể hỗ trợ bằng chứng, nhưng không luôn đủ: với lỗi thanh toán, cần đối chiếu cả bản ghi giao dịch, phản hồi của cổng thanh toán và trạng thái đơn hàng. Không nên đưa dữ liệu cá nhân, thông tin thẻ hoặc bí mật xác thực vào báo cáo và log chia sẻ.

## 4. Sáu nhóm bằng chứng giúp đưa ra quyết định

### 4.1. Bằng chứng về việc đáp ứng yêu cầu

Mục tiêu: trả lời **“Sản phẩm có làm đúng những gì đã cam kết không?”**

Nguồn bằng chứng thường gồm tiêu chí chấp nhận (acceptance criteria), test case có kết quả mong đợi, kết quả chạy thực tế và bảng truy vết yêu cầu–kiểm thử (requirements traceability matrix).

Ví dụ: Yêu cầu `REQ-PAY-01` nêu rằng khi nhận lại cùng một sự kiện thanh toán, hệ thống **không được tạo thêm giao dịch thu tiền hoặc vé**. Kết quả test `PAY-02` xác nhận yêu cầu được đáp ứng hay bị vi phạm trong điều kiện đã thử.

Một test case pass chỉ hỗ trợ kết luận rằng **một trường hợp cụ thể** thỏa tiêu chí; nó không tự động bảo đảm toàn bộ yêu cầu đúng với mọi dữ liệu và tình huống.

### 4.2. Bằng chứng về hành vi người dùng và tính phù hợp mục đích

Mục tiêu: trả lời **“Sản phẩm có giải quyết đúng nhu cầu thực tế không?”**

Kiểm thử chấp nhận cùng đại diện nghiệp vụ, thử nghiệm luồng người dùng, kiểm thử khả dụng và trợ năng giúp xác định sản phẩm có dễ hiểu và sử dụng được trong bối cảnh thực tế.

Ví dụ: Chức năng thanh toán trả về HTTP 200 và tạo đúng đơn hàng nhưng không hiển thị trạng thái rõ ràng sau khi mạng chập chờn. Hệ thống có thể đúng theo một đặc tả kỹ thuật hẹp nhưng vẫn khiến người dùng bấm thanh toán lần nữa. Bằng chứng từ luồng sử dụng thực tế làm lộ ra vấn đề mà kiểm thử API đơn lẻ có thể bỏ qua.

### 4.3. Bằng chứng về lỗi và tác động

Mục tiêu: trả lời **“Điều gì đã sai và hậu quả nghiêm trọng đến đâu?”**

Ở bài học nền tảng, cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Error (sai sót của con người)** | Quyết định hoặc hành động sai trong phân tích, thiết kế hay lập trình. | Lập trình viên hiểu nhầm callback thanh toán luôn đến đúng một lần. |
| **Defect / fault (khiếm khuyết)** | Vấn đề trong tài liệu, cấu hình hoặc mã khiến hành vi có thể sai. | Logic xử lý callback thiếu kiểm tra tính duy nhất của giao dịch. |
| **Failure (sự cố biểu hiện khi chạy)** | Hệ thống không thực hiện hành vi được yêu cầu khi vận hành. | Gửi callback lặp dẫn tới hai lần thu tiền. |

Một defect có thể tồn tại lâu mà chưa gây failure vì chưa gặp điều kiện kích hoạt. Khi ghi lỗi, hãy mô tả **failure có thể quan sát** và bằng chứng điều tra; không kết luận chắc chắn nguyên nhân gốc chỉ từ triệu chứng.

Phân biệt **severity (độ nghiêm trọng của tác động)** và **priority (mức ưu tiên xử lý)**. Lỗi có severity cao không phải lúc nào cũng có cùng priority, vì ưu tiên còn xét mức độ phơi nhiễm, thời hạn phát hành và khả năng giảm thiểu. Hai thuộc tính cần có lý do rõ ràng, tránh đồng nhất tùy tiện.

### 4.4. Bằng chứng về mức bao phủ và những khoảng trống

Mục tiêu: trả lời **“Đã kiểm tra phần nào, còn phần nào chưa có bằng chứng?”**

Báo cáo có thể thể hiện:

- **Coverage theo yêu cầu:** bao nhiêu yêu cầu có kiểm thử phù hợp và đã chạy; phân biệt “có test case” với “đã thực thi test case”.
- **Coverage theo điều kiện và rủi ro:** các kịch bản then chốt như trả tiền thành công, thất bại, timeout, callback lặp, hoàn tiền có được kiểm tra hay chưa.
- **Coverage theo mã:** statement/branch coverage từ công cụ; chỉ cho biết đoạn mã có được thực thi, **không chứng minh hành vi đúng**.
- **Coverage theo nền tảng:** trình duyệt, thiết bị, hệ điều hành, môi trường tích hợp hoặc cấu hình đã được thử.

Thước đo coverage chỉ có nghĩa khi chỉ rõ **mẫu số, quy tắc tính, phạm vi và thời điểm**. Ví dụ, “80% yêu cầu đã có bài kiểm thử” khác với “80% yêu cầu đã được kiểm thử và đạt”; cả hai cũng không nói phần 20% còn lại rủi ro cao hay thấp.

### 4.5. Bằng chứng về chất lượng phi chức năng

Mục tiêu: trả lời **“Hệ thống hoạt động đáng tin cậy và đủ tốt trong điều kiện sử dụng không?”**

| Khía cạnh | Câu hỏi quyết định | Ví dụ bằng chứng |
|---|---|---|
| Hiệu năng | Khi tăng tải, hệ thống còn đáp ứng mục tiêu không? | Kết quả đo độ trễ p95, tỷ lệ lỗi và thông lượng, kèm cấu hình tải và dữ liệu. |
| Bảo mật | Có kiểm soát truy cập và bảo vệ dữ liệu đúng như yêu cầu không? | Kết quả thử vai trò, phân quyền, kiểm tra lộ dữ liệu, trạng thái phát hiện còn mở. |
| Độ tin cậy | Khi kết nối gián đoạn hoặc dịch vụ phụ trợ lỗi, hệ thống phản ứng ra sao? | Kết quả thử timeout, retry, phục hồi và tránh xử lý lặp. |
| Khả dụng/trợ năng | Người dùng mục tiêu có hoàn thành nhiệm vụ không? | Kết quả quan sát tác vụ, kiểm thử bàn phím, nhãn điều khiển, khả năng đọc lỗi. |
| Tương thích | Có hoạt động trên môi trường được hỗ trợ không? | Ma trận trình duyệt/thiết bị/phiên bản đã chạy. |

Những kết quả này chỉ áp dụng cho tải, cấu hình, dữ liệu và thời gian quan sát đã nêu. Ví dụ, đạt p95 dưới 500 ms tại 100 yêu cầu/giây không có nghĩa sẽ đạt tại 1.000 yêu cầu/giây hoặc trên hạ tầng khác.

### 4.6. Bằng chứng về độ sẵn sàng thay đổi và vận hành

Mục tiêu: trả lời **“Sửa lỗi hoặc phát hành thay đổi có làm hỏng chức năng đã ổn định không?”**

Kiểm thử hồi quy (regression testing), smoke test trên bản dựng triển khai, kiểm tra tích hợp, khả năng quan sát qua log/metric và thử cơ chế phục hồi giúp phát hiện tác dụng phụ của thay đổi. Tuy vậy, việc “CI xanh” chỉ phản ánh các bước kiểm tra thực sự có trong pipeline và đã chạy thành công trên đúng phiên bản; cần kiểm tra test bị bỏ qua, flaky test, ngoại lệ và môi trường.

## 5. Verification, validation và cấp độ kiểm thử bổ sung bằng chứng cho nhau

Hai câu hỏi thường gặp là:

- **Verification — “Chúng ta xây dựng sản phẩm đúng theo đặc tả chưa?”** Kiểm tra hiện vật phát triển và kết quả so với yêu cầu/thiết kế: review tài liệu, phân tích tĩnh, kiểm thử logic và kiểm thử tuân thủ tiêu chí.
- **Validation — “Sản phẩm được xây dựng có phù hợp nhu cầu sử dụng thật không?”** Xem xét sự hữu ích và phù hợp với bối cảnh người dùng: luồng nghiệp vụ từ đầu đến cuối, chấp nhận người dùng, thử nghiệm thực tế.

Đây là hai góc nhìn bổ sung, không phải hai hộp kiểm cố định: một hoạt động kiểm thử có thể cung cấp bằng chứng cho cả verification lẫn validation. Kiểm tra tài liệu và review cũng tạo bằng chứng mà không cần chạy chương trình.

| Cấp độ kiểm thử | Đối tượng và giá trị bằng chứng | Giới hạn thường gặp |
|---|---|---|
| **Unit / component** | Logic tính tiền, kiểm tra điều kiện, xử lý trạng thái trong đơn vị nhỏ. | Chưa chứng minh tích hợp với cổng thanh toán hoặc cơ sở dữ liệu thật. |
| **Integration** | Giao tiếp giữa dịch vụ đặt vé, lưu trữ và cổng thanh toán. | Có thể dùng sandbox/mocks khác hành vi của đối tác thật. |
| **System / end-to-end** | Luồng mua vé hoàn chỉnh qua nhiều thành phần. | Khó bao quát mọi nhánh, thường chạy chậm và phụ thuộc môi trường. |
| **Acceptance** | Kịch bản đại diện cho quy tắc và mục tiêu nghiệp vụ, được bên có thẩm quyền chấp nhận. | Không thay thế kiểm thử bảo mật, tải cao hay tình huống kỹ thuật hiếm. |

Về **loại kiểm thử**, có thể xét kiểm thử chức năng, hiệu năng, bảo mật, khả dụng, tương thích, độ tin cậy; hoặc theo mục đích như smoke, hồi quy, kiểm thử lại sau sửa lỗi (confirmation/retest). **Cấp độ** trả lời “kiểm tra ở phạm vi thành phần nào”; **loại/mục đích** trả lời “kiểm tra thuộc tính hay nguy cơ gì”. Chúng có thể kết hợp: ví dụ kiểm thử bảo mật ở cấp API tích hợp, kiểm thử hiệu năng ở cấp hệ thống.

Không có một cấp độ hay một loại kiểm thử duy nhất tạo ra “chứng nhận chất lượng toàn diện”. Độ tin cậy cao hơn đến từ nhiều góc nhìn bổ sung và phù hợp rủi ro.

## 6. Tạo chuỗi bằng chứng từ yêu cầu đến quyết định

```mermaid
flowchart TD
    A["Yêu cầu, mục tiêu sử dụng"] --> B["Nhận diện rủi ro và tiêu chí chấp nhận"]
    B --> C["Thiết kế test case và chọn kỹ thuật"]
    C --> D["Chuẩn bị dữ liệu, môi trường và bản dựng"]
    D --> E["Thực thi: ghi expected và actual"]
    E --> F{"Kết quả?"}
    F -->|Pass| G["Lưu bằng chứng đạt"]
    F -->|Fail| H["Ghi defect, phân tích tác động"]
    F -->|Blocked/Not run| I["Ghi khoảng trống, nguyên nhân"]
    H --> J["Sửa, retest và regression"]
    J --> E
    G --> K["Tổng hợp coverage, lỗi, rủi ro còn lại"]
    H --> K
    I --> K
    K --> L["Đề xuất: phát hành / hoãn / giới hạn phạm vi"]
```

### 6.1. Bắt đầu từ rủi ro và tiêu chí có thể kiểm tra

Trước khi viết test case, cần làm rõ ai có thể bị ảnh hưởng, hậu quả khi lỗi xảy ra, xác suất/phơi nhiễm tương đối và các quy tắc sản phẩm phải đảm bảo. Với ứng dụng bán vé:

| Mã | Tiêu chí chấp nhận / rủi ro | Ưu tiên kiểm thử |
|---|---|---|
| `REQ-01` | Thanh toán thành công tạo đúng một vé, số tiền đúng. | Cao — mất tiền/sai đơn. |
| `REQ-02` | Callback thanh toán gửi lặp không tạo giao dịch thu tiền hoặc vé trùng. | Rất cao — nguy cơ thu tiền hai lần. |
| `REQ-03` | Khi thanh toán timeout, khách biết trạng thái và có thể tra cứu an toàn. | Cao — nguy cơ người dùng thử lại gây trùng. |
| `REQ-04` | Màn hình xác nhận dùng được trên các trình duyệt được hỗ trợ. | Trung bình đến cao tùy đối tượng người dùng. |

Mức ưu tiên ở đây chỉ **minh họa**, phải được điều chỉnh theo ngữ cảnh thật. Chọn test case dựa trên rủi ro giúp thời gian kiểm thử hữu hạn tập trung vào nơi hỏng có hậu quả lớn.

### 6.2. Thiết kế test case để tạo bằng chứng có giá trị

Một test case cần tối thiểu: ID, yêu cầu/rủi ro liên quan, điều kiện trước, dữ liệu, bước thực hiện, expected result, actual result, trạng thái, môi trường/bản dựng và liên kết log/defect nếu có.

Chẳng hạn với `REQ-02`:

```gherkin
Feature: Xử lý thông báo thanh toán lặp
  Scenario: Một sự kiện thanh toán được gửi lại hai lần
    Given đơn hàng ORD-TEST-024 đang chờ thanh toán 250000 VND
    And cổng thanh toán thử nghiệm đã xác nhận một lần thu tiền
    When dịch vụ nhận hai callback có cùng mã giao dịch và mã sự kiện
    Then trạng thái đơn hàng là "Đã thanh toán"
    And hệ thống phát hành đúng một vé
    And hệ thống không yêu cầu cổng thanh toán thu thêm tiền
    And có thể đối soát một giao dịch thanh toán hợp lệ
```

Để test case này đáng tin cậy, cần có **test oracle** (cơ sở xác định đúng/sai): quy tắc nghiệp vụ một đơn–một lần thu, số lượng vé trong cơ sở dữ liệu, lịch sử gọi cổng thanh toán và kết quả đối soát. Chỉ nhìn màn hình “Đã thanh toán” là chưa đủ.

Các kỹ thuật thiết kế kiểm thử hỗ trợ lựa chọn trường hợp có giá trị:

- **Phân vùng tương đương:** số tiền hợp lệ/không hợp lệ, phương thức thanh toán được hỗ trợ/không hỗ trợ.
- **Giá trị biên:** đúng tại ngưỡng áp dụng giảm giá, ngay dưới và ngay trên ngưỡng.
- **Chuyển trạng thái:** chờ thanh toán → thành công/thất bại/timeout; thử các chuyển trạng thái không hợp lệ.
- **Bảng quyết định:** kết hợp trạng thái đơn hàng, kết quả cổng thanh toán và callback đến lại.
- **Kiểm thử khám phá:** quan sát những luồng thực tế, thao tác bất thường hoặc thông báo gây hiểu lầm chưa được đặc tả đầy đủ.

Không cần dùng mọi kỹ thuật cho mọi yêu cầu. Hãy nêu vì sao chọn tập trường hợp có thể phát hiện những failure quan trọng.

### 6.3. Gắn kết quả với dữ liệu và môi trường

Hai lần chạy “cùng test case” có thể cho kết quả khác khi dữ liệu hoặc điều kiện đổi. Vì vậy biên bản chạy cần ghi:

| Nhóm thông tin | Ví dụ cần lưu |
|---|---|
| Phiên bản | Build/commit, cấu hình cờ tính năng, phiên bản API. |
| Môi trường | Staging hay production-like; phiên bản database; cổng thanh toán sandbox/mock; trình duyệt. |
| Dữ liệu đầu vào | Mã đơn thử, giá vé, trạng thái trước thử, tài khoản có vai trò phù hợp (ẩn danh/giả lập). |
| Bước và thời gian | Chuỗi thao tác hoặc request, thời điểm, người/công cụ thực hiện. |
| Expected vs actual | Trạng thái, số lượng bản ghi/vé, phản hồi, log, kết quả đối soát. |
| Kết quả | Pass, fail, blocked, not run; mã defect và liên kết bằng chứng. |

Hãy phân biệt:

- **Pass:** đã thực thi và kết quả đúng tiêu chí trong điều kiện ghi nhận.
- **Fail:** đã thực thi và quan sát hành vi sai tiêu chí.
- **Blocked:** không thể kết luận do phụ thuộc hoặc môi trường ngăn thử nghiệm.
- **Not run:** chưa thực thi; không thể diễn giải là pass hay fail.

Quy ước trạng thái có thể khác giữa các công cụ; báo cáo cần định nghĩa rõ. Dữ liệu nên có thể tái tạo, có bước làm sạch và cô lập để lần chạy trước không làm sai kết quả lần sau. Dùng dữ liệu giả lập hoặc được bảo vệ phù hợp với chính sách dữ liệu.

### 6.4. Chọn kiểm thử thủ công và tự động theo mục tiêu bằng chứng

**Tự động hóa** phù hợp với tình huống lặp lại, expected result rõ ràng, có thể kiểm tra ổn định như tính giá, idempotency callback, API regression. Bằng chứng nên gồm kết quả CI, log, build và phiên bản test script; cần điều tra test chập chờn (*flaky*) trước khi tin vào tín hiệu pass/fail.

**Thủ công** có giá trị khi cần quan sát trải nghiệm, khám phá hành vi ngoài kịch bản, đánh giá mức độ dễ hiểu và xử lý những tình huống khó tự động hóa. Bằng chứng vẫn cần ghi lại bước, dữ liệu, kỳ vọng và quan sát, thay vì chỉ ghi “đã kiểm tra”.

Hai cách có thể bổ sung nhau. **Số lượng test tự động không phải thước đo trực tiếp của chất lượng**: một bộ lớn các test lặp lại cùng rủi ro thấp có thể kém hữu ích hơn vài test đi đúng vào cơ chế gây thiệt hại lớn.

## 7. Đọc một báo cáo kiểm thử phục vụ quyết định

Giả sử đây là **báo cáo minh họa, không phải kết quả thực nghiệm** của ứng dụng bán vé:

> **Bản dựng:** `v1.4.0-rc3` — **Môi trường:** staging, cổng thanh toán sandbox  
> **Thời điểm chốt dữ liệu:** 16:00, ngày thử nghiệm — **Phạm vi:** đặt vé và thanh toán trực tuyến  
> **Ngoài phạm vi:** đối soát ngân hàng production và kiểm thử tải production.

| Chỉ số | Giá trị giả định | Cách hiểu |
|---|---:|---|
| Test case đã lập kế hoạch | 36 | Mẫu số của tiến độ thực thi; không đồng nghĩa toàn bộ tình huống có thể xảy ra. |
| Đã chạy | 30/36 = **83,3%** | Sáu trường hợp chưa chạy. |
| Pass | 26 | Đạt điều kiện mong đợi trong lần chạy được ghi nhận. |
| Fail | 3 | Có hành vi sai tiêu chí cần xác định tác động. |
| Blocked | 1 | Thiếu bằng chứng do môi trường/phụ thuộc. |
| Tỷ lệ pass trên các case đã chạy | 26/30 = **86,7%** | Có tính cả blocked trong mẫu số; cần nêu rõ quy ước. |
| Yêu cầu có ít nhất một test đã chạy | 12/15 = **80%** | Ba yêu cầu chưa có bằng chứng thực thi, dù có thể đã có test thiết kế. |
| Kịch bản rủi ro cao đã thực thi | 5/6 = **83,3%** | Một kịch bản quan trọng chưa được xác minh. |

**Điểm cần đọc tiếp:** Một trong ba test fail là `PAY-02`, phát hiện nguy cơ thu tiền lặp khi callback trùng. Một test bị blocked liên quan lỗi kết nối sandbox. Trong 6 test chưa chạy, có một kịch bản rủi ro cao; yêu cầu xác định lại mức rủi ro trước quyết định phát hành.

### 7.1. Ma trận bằng chứng theo yêu cầu và rủi ro

| Yêu cầu | Test đại diện | Bằng chứng chính | Kết quả | Rủi ro còn lại |
|---|---|---|---|---|
| `REQ-01` — thanh toán chuẩn | `PAY-01` | Biên nhận sandbox, đúng số tiền, một vé. | Pass | Chưa xác minh đường thanh toán thật. |
| `REQ-02` — callback lặp | `PAY-02` | Hai lệnh thu tiền sau callback lặp; `BUG-27`. | Fail | **Cao**, nguy cơ thu tiền lặp. |
| `REQ-03` — timeout | `PAY-03` | Test bị chặn do sandbox không mô phỏng timeout ổn định. | Blocked | **Chưa rõ**, không được xem là đã đạt. |
| `REQ-04` — trình duyệt hỗ trợ | `UI-05` | Kiểm tra trên các phiên bản trình duyệt có trong phạm vi thử. | Pass | Còn phiên bản không thuộc phạm vi kiểm thử. |

Bảng giúp người đọc biết **đã thấy gì, chưa thấy gì** và tác động của khoảng trống. Kết quả “pass” không tự loại bỏ rủi ro; nó giảm bất định trong phạm vi trường hợp được thử.

### 7.2. Báo cáo lỗi phải hỗ trợ hành động

Một defect report hữu ích với `BUG-27` nên có:

1. **Tiêu đề và tác động:** “Callback lặp có thể gây ghi nhận hai lệnh thu tiền cho một đơn”.
2. **Môi trường:** build, dịch vụ liên quan, sandbox/mock, cấu hình, thời điểm.
3. **Điều kiện trước và bước tái hiện:** một đơn ở trạng thái chờ, gửi lại cùng mã sự kiện.
4. **Expected / actual:** dự kiến một giao dịch; thực tế hai lệnh thu.
5. **Bằng chứng:** request ID, log đã che dữ liệu nhạy cảm, dấu thời gian và bản ghi đối soát.
6. **Severity, priority, trạng thái, người phụ trách:** cùng lý do và rủi ro ảnh hưởng.
7. **Kết quả sau sửa:** chạy lại chính trường hợp lỗi (*retest*) và các kiểm thử hồi quy liên quan (*regression*).

Đừng chỉ báo “có 3 bug”: số lỗi chưa thể hiện tác động. Một lỗi thu tiền hai lần có thể quan trọng hơn nhiều lỗi giao diện nhỏ cộng lại.

## 8. Chuyển bằng chứng thành khuyến nghị quyết định

Người quyết định cần đồng thời nhìn vào **mức độ đáp ứng tiêu chí phát hành**, **rủi ro tồn dư**, **phương án giảm thiểu** và **lợi ích/chi phí của việc phát hành hoặc trì hoãn**.

Quy trình thực tế:

1. **Thống nhất trước release gate**: điều kiện bắt buộc, chẳng hạn không còn lỗi nghiêm trọng chưa có phương án xử lý ở luồng thu tiền; các kịch bản rủi ro cao phải được kiểm chứng; môi trường triển khai có smoke test.
2. **Đối chiếu với bằng chứng hiện có**: yêu cầu nào pass/fail/blocked, phạm vi còn trống và kết quả trên build nào.
3. **Định lượng hoặc xếp hạng rủi ro có lý do**: tác động, khả năng gặp, số người bị ảnh hưởng, khả năng phát hiện và phục hồi; ghi mức độ chắc chắn của ước lượng.
4. **Đưa ra phương án**: sửa rồi kiểm thử lại; thu hẹp phạm vi phát hành/feature flag; tăng giám sát và khả năng rollback; hoặc chấp nhận rủi ro với chủ sở hữu xác định.
5. **Ghi nhận người chịu trách nhiệm và điều kiện tiếp theo**: ai phê duyệt, điều kiện nào cần đạt, bằng chứng nào phải bổ sung và khi nào đánh giá lại.

| Quyết định khả dĩ | Khi nào hợp lý? | Bằng chứng cần có |
|---|---|---|
| **Phát hành** | Các điều kiện bắt buộc đạt, rủi ro tồn dư nằm trong ngưỡng được chấp thuận. | Kết quả trên bản dựng phát hành, coverage rủi ro cao, lỗi còn mở được đánh giá, smoke và kế hoạch theo dõi. |
| **Hoãn phát hành** | Có failure nghiêm trọng chưa xử lý, phụ thuộc chưa xác minh hoặc vượt ngưỡng chấp nhận. | Defect tái hiện được, tác động và nguyên nhân chưa xác định đủ, các test trọng yếu fail/blocked. |
| **Phát hành giới hạn** | Có thể cô lập vùng rủi ro một cách kiểm chứng được, đồng thời vẫn tạo giá trị. | Feature flag/giới hạn đối tượng, kiểm thử cơ chế chặn, quan sát vận hành, rollback và chủ sở hữu rủi ro. |

**Với báo cáo minh họa ở mục 7**, khuyến nghị hợp lý là **chưa bật thanh toán mới cho toàn bộ người dùng**. Cần xử lý `BUG-27`, retest callback lặp, chạy hồi quy liên quan; gỡ chặn kiểm thử timeout và thực hiện kịch bản rủi ro cao còn thiếu. Sau đó đánh giá lại trên đúng build sẽ phát hành. Nếu có lựa chọn phát hành giới hạn, phải chứng minh được cơ chế cô lập lỗi và được người có thẩm quyền chấp thuận.

Không có một “ngưỡng pass 90%” đúng cho mọi hệ thống. 100% pass trên tập test nhỏ hoặc thiếu kịch bản quan trọng vẫn có thể để lại rủi ro lớn; ngược lại, một số test fail thuộc phần không triển khai có thể không ngăn cản việc phát hành phần khác khi đã kiểm soát phạm vi rõ ràng.

## 9. Những cách đọc sai bằng chứng thường gặp

| Nhận định dễ gây hiểu lầm | Cách diễn giải đúng hơn |
|---|---|
| “Không tìm thấy bug nên sản phẩm không có bug.” | Chưa phát hiện failure trong **các điều kiện đã thử**; kiểm thử không thể chứng minh tuyệt đối sự vắng mặt của khiếm khuyết. |
| “90% pass nghĩa là chất lượng đạt 90%.” | Tỷ lệ pass mô tả tập test và quy ước đếm; không phải thước đo trực tiếp của chất lượng hoặc an toàn phát hành. |
| “Độ bao phủ mã 95% nghĩa là 95% chức năng đúng.” | Coverage mã cho biết phần mã được thực thi, không cho biết assertion đầy đủ, dữ liệu đại diện hay kết quả đúng. |
| “Mọi test đều xanh trên CI nên production chắc chắn ổn.” | Cần xem phiên bản chạy, môi trường, test bị skip/flaky, tích hợp thật và yếu tố production khác staging. |
| “Blocked không phải lỗi sản phẩm, có thể bỏ qua.” | Blocked là **lỗ hổng bằng chứng**; có thể vẫn tồn tại rủi ro quan trọng chưa được đánh giá. |
| “Sửa bug rồi đánh dấu Done là đủ.” | Cần retest chứng minh lỗi được sửa và regression kiểm tra thay đổi không làm hỏng phần liên quan. |
| “Nhiều test hơn luôn đáng tin hơn.” | Giá trị bằng chứng phụ thuộc trường hợp được chọn, test oracle, chất lượng thực thi và mức liên quan tới rủi ro. |

### Giới hạn không thể bỏ qua

Kiểm thử dựa trên mẫu, điều kiện và các giả định. Không thể thử mọi đầu vào, trạng thái và tương tác có thể xảy ra. Kết quả kiểm thử giúp **giảm sự bất định**, không đưa ra bảo đảm tuyệt đối. Điều này đặc biệt quan trọng với hệ thống có dữ liệu thật, tích hợp bên thứ ba, phân tán, đồng thời hoặc thay đổi tải theo thời gian.

## 10. Mẫu ngắn: Tóm tắt bằng chứng cho một quyết định phát hành

Có thể dùng cấu trúc sau trong báo cáo hoặc buổi họp go/no-go:

```text
PHẠM VI: [tính năng / hành trình người dùng / bản dựng]
CÂU HỎI QUYẾT ĐỊNH: [có phát hành cho ai, khi nào?]
TIÊU CHÍ ĐÃ THỐNG NHẤT: [release gates, ngưỡng/rủi ro bắt buộc]

ĐÃ KIỂM CHỨNG:
- [yêu cầu/rủi ro] -> [test & kết quả] -> [liên kết bằng chứng]
- [kịch bản phi chức năng] -> [số đo, điều kiện và giới hạn]

CHƯA CÓ BẰNG CHỨNG:
- [test blocked / not run / không nằm trong phạm vi]
- [khác biệt staging và production, giả định, phụ thuộc]

LỖI VÀ RỦI RO CÒN LẠI:
- [defect ID] -> [tác động] -> [mức phơi nhiễm] -> [biện pháp]

KHUYẾN NGHỊ:
- [release / delay / limited rollout]
- [công việc cần làm, người phụ trách, điều kiện đánh giá lại]

NGƯỜI CHẤP THUẬN RỦI RO: [vai trò/người có thẩm quyền]
THỜI ĐIỂM VÀ BẢN DỰNG CỦA BÁO CÁO: [...]
```

Mẫu này buộc các kết luận quan trọng phải đi kèm bằng chứng và sự bất định được nêu rõ. Người quản lý có thể dùng nó để quyết định thời điểm và phạm vi phát hành; kỹ sư có thể truy ngược tới ca kiểm thử và lỗi; nhóm vận hành biết cần giám sát điều gì.

## 11. Ghi nhớ

**Một báo cáo kiểm thử hữu ích không dừng ở số test case pass.** Nó nối yêu cầu và rủi ro với phương pháp kiểm tra, kết quả quan sát, giới hạn, tác động của defect và phương án xử lý. Bằng chứng càng rõ ràng, truy vết được và gắn với mức rủi ro kinh doanh, quyết định càng có cơ sở.

Khi đọc bất kỳ kết luận “đã kiểm thử xong”, hãy tự hỏi: **Đã kiểm tra điều gì? Trên phiên bản và điều kiện nào? Còn điểm mù nào? Ai chấp nhận rủi ro còn lại?**
