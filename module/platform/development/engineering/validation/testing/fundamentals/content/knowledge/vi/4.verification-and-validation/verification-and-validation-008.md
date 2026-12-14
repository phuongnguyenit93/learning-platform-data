# Kết hợp xác minh và xác nhận trong cùng vòng phản hồi

> **Chương:** Xác minh và xác nhận  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, các cấp độ và loại kiểm thử; thiết kế test case, dữ liệu/môi trường kiểm thử, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Tình huống mở đầu: đúng đặc tả nhưng người dùng vẫn gặp khó

Một nền tảng bán vé cho phép khách **giữ ghế trong 10 phút** trước khi thanh toán. Nhóm phát triển đã hoàn thành yêu cầu:

> “Khi khách chọn ghế còn trống và bấm Giữ chỗ, hệ thống tạo một lượt giữ chỗ có thời hạn 10 phút. Sau khi hết hạn, ghế được trả lại trạng thái có thể đặt.”

Kiểm thử API xác nhận lượt giữ chỗ được tạo với thời hạn đúng; kiểm thử tích hợp xác nhận ghế không bị bán cho hai khách; kiểm thử tự động xác nhận hết hạn thì ghế được giải phóng. Nhìn từ **verification (xác minh)**, nhóm có bằng chứng cho thấy bản triển khai đáp ứng các yêu cầu đã ghi.

Khi cho một nhóm khách hàng thực hiện thử tác vụ mua vé, nhiều người **không nhận ra họ chỉ đang giữ ghế, chưa mua thành công**. Một số người đóng trang vì tưởng đã đặt xong; người khác thanh toán quá muộn vì không thấy thời gian còn lại. Nhìn từ **validation (xác nhận sự phù hợp với mục đích sử dụng)**, luồng này chưa giải quyết tốt nhu cầu thực tế: khách phải hiểu trạng thái và có thể hoàn tất mua vé an toàn.

Nếu chỉ tăng số lượng unit test, nhóm vẫn có thể bỏ sót vấn đề trải nghiệm. Nếu chỉ hỏi người dùng “có thích giao diện không?” mà không kiểm tra trạng thái giữ chỗ và tính nhất quán dữ liệu, nhóm có thể tạo trải nghiệm dễ hiểu nhưng vẫn bán trùng ghế.

**Cần kết hợp hai góc nhìn trong một vòng phản hồi liên tục:** hiểu nhu cầu → làm rõ đặc tả → kiểm tra thiết kế và mã → quan sát sản phẩm vận hành → thử với người dùng → điều chỉnh yêu cầu và kiểm thử.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt verification và validation theo **câu hỏi, đối tượng, bằng chứng và tiêu chí kết luận**.
2. Giải thích vì sao hai hoạt động bổ sung nhau và có thể diễn ra **đan xen**, từ lúc hình thành yêu cầu đến sau phát hành.
3. Thiết kế vòng phản hồi liên kết nhu cầu người dùng, acceptance criteria, review, test case, defect, nghiên cứu trải nghiệm và quyết định sản phẩm.
4. Chọn cấp độ, loại kiểm thử, kỹ thuật thủ công/tự động, dữ liệu và môi trường phù hợp với từng câu hỏi cần giải đáp.
5. Xử lý phản hồi bằng cách phân biệt **lỗi so với đặc tả**, **đặc tả chưa phù hợp nhu cầu** và **khoảng trống bằng chứng**.
6. Dùng ma trận truy vết, báo cáo ngắn và tiêu chí theo rủi ro để quyết định vòng cải tiến tiếp theo.

## 2. Hiểu đúng verification và validation

### 2.1. Hai câu hỏi cốt lõi

- **Verification — xác minh:** *Sản phẩm hoặc hiện vật công việc có đáp ứng những yêu cầu/tiêu chí đã được quy định cho nó không?* Ví dụ: “API có từ chối giữ một ghế đang bị giữ bởi đơn khác theo quy tắc đã đặc tả không?”
- **Validation — xác nhận:** *Sản phẩm được tạo ra có đáp ứng nhu cầu và mục đích sử dụng dự kiến trong bối cảnh sử dụng không?* Ví dụ: “Khách có hiểu đang giữ ghế, còn bao nhiêu thời gian và phải làm gì để hoàn thành mua vé không?”

Cách nhớ thường gặp: **“Build the product right”** gợi nhắc verification, còn **“Build the right product”** gợi nhắc validation. Đây chỉ là cách nói ngắn; quyết định đúng cần dựa trên tiêu chí, bối cảnh và bằng chứng cụ thể.

| Khía cạnh | Verification (xác minh) | Validation (xác nhận) |
|---|---|---|
| Câu hỏi | Có đúng **đặc tả/tiêu chí** không? | Có phù hợp **nhu cầu sử dụng thực tế** không? |
| Đối tượng điển hình | Yêu cầu, mô hình, thiết kế, mã, cấu hình, API, hệ thống. | Sản phẩm hoặc trải nghiệm trong tình huống đại diện cho người dùng và mục đích sử dụng. |
| Căn cứ | Yêu cầu được phê duyệt, hợp đồng API, invariant, acceptance criteria, quy định thiết kế. | Mục tiêu nghiệp vụ, nhiệm vụ người dùng, ngữ cảnh vận hành, tiêu chuẩn sử dụng và phản hồi từ người liên quan. |
| Phương pháp thường dùng | Review yêu cầu/thiết kế, phân tích tĩnh, unit/integration/system test đối chiếu đặc tả. | Thử nghiệm tác vụ với người dùng, prototype, thử nghiệm chấp nhận, pilot, quan sát thực tế và đánh giá kết quả nghiệp vụ. |
| Bằng chứng | Biên bản review, kết quả test với expected/actual, log, dữ liệu đối soát. | Tỷ lệ hoàn thành tác vụ, lỗi thao tác quan sát được, phỏng vấn, phản hồi nghiệp vụ, bằng chứng sử dụng. |
| Rủi ro nếu thiếu | Sản phẩm có thể sai quy tắc, sai dữ liệu hoặc hỏng khi tích hợp. | Sản phẩm có thể “đúng yêu cầu” nhưng yêu cầu chưa đúng nhu cầu. |

**Không được đồng nhất verification với kiểm thử tĩnh và validation với kiểm thử động.** Một yêu cầu có thể được xem xét tĩnh để xác minh tính nhất quán; một bản thử nghiệm có thể được kiểm tra bằng hoạt động động để đánh giá sự phù hợp nhu cầu. Nhiều hoạt động, nhất là kiểm thử chấp nhận, có thể đồng thời cung cấp bằng chứng cho **cả hai**.

### 2.2. Verification và validation là hai góc nhìn, không phải hai phòng ban

Phân công công việc tùy tổ chức: lập trình viên, QA, product owner, chuyên gia nghiệp vụ, UX researcher, SRE và người dùng đại diện có thể cùng tham gia. Quan trọng là:

- **Câu hỏi đang được giải đáp** được nói rõ.
- **Nguồn tiêu chí** và **đối tượng đánh giá** được thống nhất.
- **Bằng chứng** có thể truy vết.
- **Người quyết định** hiểu tác động và giới hạn của kết luận.

Ví dụ, product owner có thể cùng QA review một acceptance criterion để phát hiện mâu thuẫn (**verification của tài liệu yêu cầu**), rồi quan sát khách hàng thực hiện tác vụ với prototype (**validation của giả thuyết giải pháp**). Hai việc đều diễn ra **trước khi viết đầy đủ mã sản phẩm**.

### 2.3. Một kết quả có thể “đúng” ở góc nhìn này nhưng “chưa đủ” ở góc nhìn khác

| Quan sát | Bằng chứng verification | Câu hỏi validation còn mở |
|---|---|---|
| Giữ ghế đúng 10 phút | Thời gian hết hạn được tính và thực thi đúng trên build đã thử. | 10 phút có đủ để người dùng thực hiện các bước thanh toán phổ biến không? |
| Nút “Giữ chỗ” trả kết quả thành công | API phản hồi đúng, trạng thái ghế được lưu nhất quán. | Khách có hiểu họ **chưa mua vé** không? |
| Hết hạn tự giải phóng ghế | Job và dữ liệu đáp ứng quy tắc hết hạn. | Cảnh báo hết giờ có đủ rõ và kịp thời để tránh bất ngờ không? |
| Thanh toán bị từ chối không phát hành vé | Test trạng thái thanh toán thất bại đạt. | Người dùng có biết cách thử lại an toàn mà không mua trùng không? |

Một kết luận verification **không thay thế** validation; ngược lại, người dùng hoàn thành tác vụ trong buổi thử nghiệm **không chứng minh** API, bảo mật hay xử lý đồng thời đều đúng.

## 3. Vì sao cần cùng một vòng phản hồi?

Nếu hai luồng công việc tách rời, các vấn đề thường xuất hiện muộn:

1. Nhóm kỹ thuật triển khai chính xác một đặc tả có giả định sai về người dùng.
2. Nhóm sản phẩm nghiên cứu nhu cầu nhưng không chuyển hiểu biết thành acceptance criteria có thể kiểm tra.
3. Test pass bị hiểu thành “người dùng hài lòng”, hoặc phản hồi “dễ dùng” bị xem là bằng chứng hệ thống không có defect.
4. Sau khi chỉnh trải nghiệm, nhóm quên kiểm thử hồi quy những luồng nghiệp vụ bị thay đổi.

Vòng phản hồi thống nhất xử lý cả **hai chiều thay đổi**:

- **Kết quả verification → phản hồi về cách xây dựng:** sửa defect, bổ sung test, làm rõ yêu cầu mơ hồ, cải thiện thiết kế hoặc môi trường.
- **Kết quả validation → phản hồi về thứ nên xây:** thay đổi mục tiêu, hành trình, mức ưu tiên, nội dung giao diện hoặc chính acceptance criteria; sau đó verification cần được cập nhật theo tiêu chí mới.

### 3.1. Sơ đồ vòng lặp

```mermaid
flowchart TD
    A["Nhu cầu và bối cảnh người dùng"] --> B["Giả thuyết giá trị / tiêu chí thành công"]
    B --> C["Đặc tả, acceptance criteria và rủi ro"]
    C --> D["Review yêu cầu/thiết kế (verification sớm)"]
    D --> E["Triển khai và kiểm thử các cấp (verification)"]
    E --> F{"Đáp ứng tiêu chí kỹ thuật?"}
    F -->|Chưa| G["Ghi failure/defect, sửa và retest"]
    G --> E
    F -->|Có, trong phạm vi test| H["Demo, thử tác vụ, UAT hoặc pilot (validation)"]
    H --> I{"Đáp ứng nhu cầu sử dụng?"}
    I -->|Chưa hoặc chưa rõ| J["Phân tích phản hồi, cập nhật giả thuyết/yêu cầu"]
    J --> B
    I -->|Đủ căn cứ trong phạm vi| K["Quyết định triển khai theo rủi ro"]
    K --> L["Quan sát sử dụng và sự cố thực tế"]
    L --> J
```

Sơ đồ là một mô hình tư duy. Trong thực hành agile/iterative, nhiều bước có thể chạy song song: review yêu cầu khi đang phát triển, thử prototype trước khi có backend hoàn chỉnh, chạy test tự động mỗi commit và quan sát người dùng ở mỗi bản thử.

### 3.2. Hai nhịp phản hồi bổ trợ nhau

| Nhịp | Nguồn tín hiệu | Phản hồi cho ai? | Ví dụ điều chỉnh |
|---|---|---|---|
| **Nhanh, kỹ thuật** | Static checks, review, unit/integration tests, CI, defect và log môi trường thử. | Developer, QA, tech lead. | Sửa race condition, bổ sung giới hạn dữ liệu, sửa test oracle. |
| **Theo hành trình người dùng/nghiệp vụ** | Prototype, phiên thử tác vụ, UAT, pilot, phỏng vấn, sự kiện sử dụng và hỗ trợ khách. | Product owner, UX, nghiệp vụ, QA, kỹ thuật. | Thêm đồng hồ đếm ngược, thay nội dung trạng thái, đổi cách khôi phục giỏ hàng. |

Một thay đổi từ nhịp thứ hai thường tạo việc cho nhịp thứ nhất: đổi UI hoặc quy tắc giữ chỗ phải cập nhật test case, code và hồi quy. Ngược lại, một ràng buộc kỹ thuật phát hiện từ verification có thể làm nhóm sản phẩm phải điều chỉnh giả thuyết trải nghiệm.

## 4. Đầu vào và đầu ra của một vòng phản hồi có chất lượng

### 4.1. Trước khi triển khai: bắt đầu từ nhu cầu, không chỉ chức năng

Phát biểu nhu cầu:

> “Khách mua vé cần chọn đúng ghế, biết ghế được giữ trong bao lâu và hoàn thành thanh toán mà không lo mất ghế hoặc mua trùng.”

Từ đó tách hai loại giả thuyết:

- **Giả thuyết về hành vi hệ thống:** Một lượt giữ ghế phải được tạo nhất quán, không trùng; hết hạn được xử lý đúng; thanh toán sau hết hạn có quy tắc rõ.
- **Giả thuyết về hành vi người dùng:** Đồng hồ đếm ngược và thông báo rõ trạng thái sẽ giúp khách nhận biết thời gian còn lại, giảm nhầm lẫn giữa “đã giữ ghế” và “đã mua vé”.

Người phụ trách sản phẩm cần xác định **kết quả mong muốn** (outcome) và phạm vi kiểm tra, ví dụ khả năng hoàn thành nhiệm vụ đặt vé của nhóm người dùng mục tiêu. QA giúp chuyển hành vi hệ thống thành điều kiện có thể quan sát. UX/nghiệp vụ giúp thiết kế cách quan sát hiệu quả sử dụng.

### 4.2. Truy vết từ nhu cầu đến bằng chứng

| Nhu cầu / rủi ro | Yêu cầu hoặc tiêu chí | Verification dự kiến | Validation dự kiến | Phản hồi nếu chưa đạt |
|---|---|---|---|---|
| Không bán trùng ghế | Mỗi ghế chỉ có tối đa một lượt giữ chỗ còn hiệu lực tại một thời điểm. | Integration test đồng thời, kiểm tra invariant DB. | Quan sát hành trình chọn ghế; kiểm tra khả năng xử lý ghế vừa bị người khác lấy. | Sửa cơ chế giữ chỗ hoặc thay cách thông báo ghế không còn. |
| Biết trạng thái đang giữ | Sau khi giữ thành công, UI phải hiển thị trạng thái và thời hạn. | UI test xác nhận text, countdown và dữ liệu đồng bộ với server. | Người dùng giải thích được trạng thái và bước tiếp theo. | Chỉnh ngôn ngữ, bố cục, phản hồi hoặc tiêu chí chấp nhận. |
| Thanh toán an toàn | Callback lặp không phát hành vé hoặc ghi nhận thu tiền trùng. | Unit/integration test retry, lỗi mạng, giao dịch. | Khách không phải tự đoán khi mạng chập chờn và biết trạng thái đơn. | Bổ sung xử lý idempotency và luồng hướng dẫn khôi phục. |
| Hoàn tất tác vụ trong thời hạn | Quy tắc hết hạn và thông báo được thực thi đúng. | Test giá trị biên và chuyển trạng thái với thời gian điều khiển được. | Thử nhiệm vụ trên thiết bị và nhóm người dùng đại diện, xem thời hạn có phù hợp. | Điều chỉnh thời hạn/quy trình theo dữ liệu và mục tiêu nghiệp vụ. |

Đây là **ma trận truy vết nhẹ**, có thể quản lý trong hệ thống yêu cầu/issue/test hiện có. Không cần công cụ phức tạp: quan trọng là mỗi phản hồi phải dẫn tới **quyết định, cập nhật tiêu chí và bằng chứng mới**, tránh chỉ ghi nhận ý kiến rồi để mất.

### 4.3. Một thẻ công việc nên lưu được điều gì?

| Trường thông tin | Ví dụ |
|---|---|
| **Outcome** | Khách hiểu thời gian giữ ghế và có thể hoàn tất thanh toán phù hợp bối cảnh. |
| **User story** | Là khách mua vé, tôi muốn biết ghế còn được giữ bao lâu để quyết định thanh toán kịp thời. |
| **Acceptance criteria** | Trạng thái “Đang giữ chỗ”, giờ hết hạn và bước thanh toán hiển thị nhất quán với server. |
| **Rủi ro** | Bán trùng ghế, hiểu nhầm mua thành công, thanh toán sau hết hạn. |
| **Verification evidence** | Review, unit/integration/UI test IDs, kết quả, build, môi trường. |
| **Validation evidence** | Phiên thử tác vụ, số người tham gia, nhóm người dùng, quan sát thành công/nhầm lẫn, giới hạn mẫu. |
| **Quyết định** | Giữ nguyên, sửa defect, cập nhật yêu cầu hoặc thử thêm trước phát hành. |
| **Owner và mốc xem lại** | Người chịu trách nhiệm phản hồi và điều kiện hoàn thành vòng tiếp theo. |

## 5. Thiết kế test case từ cùng một tình huống

### 5.1. Verification: quy tắc giữ chỗ phải có oracle rõ

Giả sử hệ thống có các trạng thái `AVAILABLE`, `HELD`, `SOLD` và `EXPIRED`; đây là mô hình minh họa, không phải yêu cầu bắt buộc của mọi hệ thống. Nhóm cần thống nhất:

- Một ghế `AVAILABLE` có thể chuyển sang `HELD` khi giữ thành công.
- Một ghế đang `HELD` và chưa hết hạn không được có lượt giữ khác còn hiệu lực.
- Giữ ghế thành công có thời hạn cụ thể do server quyết định; client hiển thị để người dùng hiểu.
- Sau khi hết hạn, việc thanh toán và mở lại ghế được xử lý theo quy tắc nghiệp vụ đã duyệt.
- Các thao tác lặp/retry không tạo lượt giữ hoặc vé trùng không mong muốn.

Ví dụ test theo cú pháp Gherkin:

```gherkin
Feature: Giữ chỗ khi mua vé

  Scenario: Giữ ghế thành công với thời hạn mười phút
    Given ghế A12 đang có trạng thái "AVAILABLE"
    And đồng hồ thử nghiệm của hệ thống đang là 10:00:00
    When khách H1 yêu cầu giữ ghế A12
    Then hệ thống trả về một lượt giữ chỗ hợp lệ cho khách H1
    And thời điểm hết hạn do server ghi nhận là 10:10:00
    And ghế A12 không thể được giữ đồng thời bởi khách khác

  Scenario: Khách khác không thể giữ ghế còn thời hạn
    Given ghế A12 đang được giữ bởi khách H1 đến 10:10:00
    And đồng hồ hệ thống là 10:05:00
    When khách H2 yêu cầu giữ ghế A12
    Then yêu cầu không được xác nhận giữ thành công
    And lượt giữ của khách H1 không bị thay thế
```

Các thời điểm ở đây phục vụ ví dụ. Trong hệ thống thật, cần xác định quy tắc chính xác ở mốc biên 10:10:00, múi giờ, độ lệch đồng hồ, độ trễ mạng và xử lý thao tác đang diễn ra khi thời hạn kết thúc.

### 5.2. Đa dạng hóa dữ liệu và điều kiện kiểm thử

| Nhóm trường hợp | Dữ liệu / điều kiện thử | Mục đích |
|---|---|---|
| Luồng bình thường | Ghế trống; giữ một lần; thanh toán kịp thời. | Xác minh hành vi chính đáp ứng đặc tả. |
| Giá trị biên | Trước, đúng và sau thời điểm hết hạn theo quy tắc đã định. | Phát hiện lỗi so sánh thời gian `<` / `<=` và chuyển trạng thái. |
| Tranh chấp đồng thời | Hai khách giữ cùng một ghế gần như đồng thời. | Xác minh không tạo hai lượt giữ hợp lệ. |
| Retry | Cùng yêu cầu gửi hai lần khi mạng mất phản hồi. | Kiểm tra idempotency và tránh giao dịch/vé trùng. |
| Lỗi phụ thuộc | Database chậm, callback đến trễ, dịch vụ thanh toán timeout. | Kiểm tra xử lý lỗi và phục hồi nhất quán. |
| Bảo mật | Người dùng sửa ID lượt giữ hoặc truy cập lượt giữ của người khác. | Kiểm tra xác thực và phân quyền. |
| Tương thích | Trình duyệt, kích thước màn hình, mạng chậm thuộc phạm vi hỗ trợ. | Kiểm tra hành vi/hiển thị trong điều kiện đại diện. |

Chọn trường hợp theo **rủi ro và mức ảnh hưởng**, kết hợp phân vùng tương đương, giá trị biên, bảng quyết định, chuyển trạng thái và kiểm thử khám phá khi phù hợp. Không thể suy ra “đã verification toàn diện” chỉ vì happy path pass.

### 5.3. Validation: kiểm tra tác vụ và hiểu biết của người dùng

Một phiên thử tác vụ có thể đặt mục tiêu:

> “Hãy chọn ghế cho buổi diễn, giữ ghế và hoàn tất mua vé. Trong quá trình đó, hãy nói bạn hiểu trạng thái hiện tại như thế nào và thời điểm bạn nghĩ ghế không còn được giữ nữa.”

Người điều phối cần quan sát hành vi tự nhiên, tránh gợi ý câu trả lời “bạn có thấy đồng hồ đếm ngược không?”. Có thể ghi:

- Người tham gia có nhận biết trạng thái **“đã giữ nhưng chưa thanh toán”** không?
- Có tìm thấy nút thanh toán và hiểu thời hạn trước khi hết hạn không?
- Khi giữ ghế thất bại/hết hạn, họ biết làm gì tiếp theo không?
- Thông báo lỗi có làm họ hiểu nhầm rằng tiền đã bị trừ hay vé đã được phát hành không?
- Có khác biệt theo thiết bị, khả năng tiếp cận, kinh nghiệm mua vé hoặc tốc độ mạng không?

Ví dụ một bảng quan sát:

| Người tham gia giả định | Hoàn thành tác vụ? | Quan sát | Cần xác minh tiếp |
|---|---|---|---|
| U1 | Có | Hiểu rõ còn 08:30 để thanh toán. | Countdown có hoạt động đúng trên màn hình nhỏ? |
| U2 | Không | Tưởng “Giữ ghế thành công” nghĩa là đã có vé. | Thay tiêu đề và thêm bước xác nhận thanh toán. |
| U3 | Có, cần hỗ trợ | Không nhận ra thời hạn vì thông báo khó đọc bằng trình đọc màn hình. | Kiểm thử trợ năng và thiết kế thông báo có ngữ nghĩa. |
| U4 | Không | Mạng chập chờn, không biết có giữ được ghế hay chưa. | Cải thiện thông báo trạng thái và khả năng truy vấn lại. |

**Đây là dữ liệu minh họa**, không phải bằng chứng thực nghiệm. Với bốn người, không được công bố “50% toàn bộ người dùng không thể đặt vé” như một ước lượng đại diện dân số. Phân tích định tính giúp phát hiện vấn đề và tạo giả thuyết; nếu cần suy luận tỷ lệ ở quy mô lớn, phải thiết kế phép đo/mẫu phù hợp.

### 5.4. Từ phát hiện validation đến acceptance criteria mới

Sau quan sát, nhóm bổ sung tiêu chí:

1. Khi giữ thành công, UI hiển thị rõ **“Ghế đang được giữ, vé chưa được thanh toán”**.
2. Hiển thị thời hạn từ server, cập nhật đồng hồ và thông báo kết thúc theo cách truy cập được.
3. Nếu mất kết nối, người dùng có thể tra cứu lại trạng thái thay vì phải đoán có nên bấm lại hay không.
4. Khi hết hạn, hệ thống giải thích ghế đã được trả lại và đưa ra thao tác tiếp theo an toàn.

Các tiêu chí này trở thành **đầu vào verification của vòng sau**. Đồng thời nhóm cần tiếp tục validation để xem thông điệp mới thực sự được hiểu và hành trình được hoàn tất dễ dàng hơn không.

## 6. Cùng một vòng nhưng bằng chứng xuất hiện ở nhiều cấp độ

Không nên đợi tới cuối dự án mới hỏi người dùng, cũng không nên bỏ các cấp kiểm thử vì đã có phiên thử trải nghiệm.

| Thời điểm/hiện vật | Verification cần có | Validation có thể thực hiện | Phản hồi mong đợi |
|---|---|---|---|
| **Khám phá nhu cầu** | Review giả định, tiêu chí thành công và tính nhất quán của yêu cầu sơ bộ. | Phỏng vấn, nghiên cứu bối cảnh, thử giải pháp giấy/prototype. | Chỉnh vấn đề cần giải quyết và phạm vi. |
| **Thiết kế UX/kiến trúc** | Review trạng thái, API contract, threat model, ràng buộc dữ liệu. | Thử luồng prototype, quan sát cách người dùng hiểu nội dung. | Chỉnh thông điệp, tương tác, kiến trúc, acceptance criteria. |
| **Phát triển component** | Unit test, static analysis, code review, kiểm tra invariant. | Demo sớm với nghiệp vụ hoặc người dùng đại diện nếu hữu ích. | Sửa logic, test và quyết định sản phẩm kịp thời. |
| **Tích hợp** | Integration test database/payment, retry, concurrent requests, permission. | Thử kịch bản có dữ liệu và quy trình tương tự thực tế. | Chỉnh hợp đồng và trải nghiệm lỗi, phát hiện phụ thuộc. |
| **Hệ thống/acceptance** | System/end-to-end test, kiểm tra tiêu chí, hiệu năng, bảo mật, hồi quy. | UAT với đại diện nghiệp vụ, kiểm thử tác vụ toàn hành trình. | Xác định đạt tiêu chí nào, nhu cầu nào còn chưa được đáp ứng. |
| **Pilot/phát hành giới hạn** | Smoke, giám sát lỗi, kiểm tra dữ liệu/triển khai, rollback theo điều kiện. | Quan sát kết quả sử dụng thật hoặc gần thật, thu phản hồi hỗ trợ. | Quyết định giữ, sửa, thu hẹp hay mở rộng rollout. |

Phân biệt **cấp độ kiểm thử** (unit, integration, system, acceptance) với **loại kiểm thử** (chức năng, hiệu năng, bảo mật, khả dụng, trợ năng, độ tin cậy, tương thích...) và **mục tiêu nhận thức** (verification/validation). Một hoạt động có thể đồng thời thuộc nhiều chiều: ví dụ kiểm thử khả dụng ở cấp system để validation nhiệm vụ mua vé; kết quả cũng có thể verification các tiêu chí về nhãn và thông báo đã được quy định.

### 6.1. Kiểm tra tĩnh giúp phản hồi sớm

Trước khi có phần mềm chạy, nhóm có thể review:

- Yêu cầu “10 phút” bắt đầu từ lúc chọn ghế hay khi server xác nhận giữ thành công?
- Nếu khách thanh toán ngay lúc hết hạn, bên nào quyết định kết quả?
- Hai luồng cùng giữ một ghế có quy tắc giải quyết tranh chấp không?
- Có quy định rõ câu chữ phân biệt **giữ chỗ** và **thanh toán thành công** không?
- Hành vi khi mạng chậm, timeout hoặc refresh trang có nhất quán không?

Review này là một phần **verification** đối với chất lượng và tính nhất quán của hiện vật yêu cầu/thiết kế theo tiêu chí đã đặt. Nó cũng có thể gợi mở giả thuyết cần **validation** bằng người dùng, chứ không tự thay thế việc thử tác vụ.

### 6.2. Dữ liệu và môi trường ảnh hưởng kết luận

Test giữ ghế cần dữ liệu kiểm soát được: ghế trống, ghế đã giữ, ghế đã bán, người dùng có phiên khác nhau, yêu cầu trùng, trạng thái thanh toán thành công/thất bại, dữ liệu gần thời điểm hết hạn. Với kiểm thử thời gian, nên dùng đồng hồ kiểm soát được hoặc kỹ thuật phù hợp để giảm flaky test; đồng thời vẫn cần kiểm tra tích hợp với thời gian và cơ chế xử lý thực.

Validation cần **ngữ cảnh đại diện**: thiết bị thường dùng, tốc độ mạng, mức độ quen thuộc, yêu cầu trợ năng, hình thức thanh toán và nhiệm vụ thực tế. Prototype giúp kiểm tra hiểu biết sớm nhưng không thể xác minh tính nhất quán database. Môi trường staging kiểm tra được hành vi tích hợp nhưng có thể không phản ánh tải/cấu hình production. Mọi kết luận nên nêu điều kiện áp dụng.

## 7. Một chu kỳ thực hành qua ba vòng thay đổi

### Vòng 1 — Đúng quy tắc, chưa rõ trải nghiệm

**Giả thuyết ban đầu:** Giữ ghế 10 phút là đủ để khách thanh toán thuận lợi.

**Verification:** Review và test xác nhận API, trạng thái, hết hạn và không bán trùng ghế theo đặc tả. Kết quả đã kiểm tra là pass trên build và staging đã ghi.

**Validation:** Người dùng thử mua vé, nhưng một số người tưởng đã hoàn tất khi mới giữ ghế; một số người không nhận thấy thời gian.

**Bài học:** Về kỹ thuật, nhiều tiêu chí đã đạt; về mục đích sử dụng, phản hồi cho thấy thiết kế chưa phù hợp hoàn toàn. Nhóm tạo vấn đề sản phẩm về khả năng hiểu trạng thái, bổ sung tiêu chí UI và kịch bản usability.

### Vòng 2 — Sửa trải nghiệm, phát hiện tác động phụ

**Thay đổi:** Thêm đồng hồ đếm ngược, thông báo rõ “chưa thanh toán” và nút tiếp tục thanh toán.

**Verification:** UI test kiểm tra đồng hồ lấy thời hạn từ server; integration test kiểm tra thời hạn còn đúng sau refresh. Một regression test phát hiện trạng thái UI vẫn báo giữ ghế dù server đã hết hạn sau thời gian mạng mất kết nối.

**Phản hồi kỹ thuật:** Đây là **failure so với tiêu chí mới**, được ghi defect và sửa bằng cách đồng bộ trạng thái/kiểm tra lại với server. Retest tình huống lỗi và regression với phiên thanh toán bình thường.

**Validation:** Người dùng thực hiện lại tác vụ và hiểu rõ phải thanh toán trước khi có vé. Tuy vậy, một số người thấy thông báo lỗi mạng khó hiểu.

**Bài học:** Một vòng validation sinh yêu cầu mới, rồi verification tìm defect trong chính thay đổi đó; tiếp tục điều chỉnh trải nghiệm lỗi.

### Vòng 3 — Từ test thành quyết định phát hành

**Thay đổi:** Bổ sung hành vi khôi phục sau mất mạng và trang tra cứu trạng thái giữ chỗ.

**Verification:** Các ca timeout, retry và chuyển trạng thái được kiểm tra ở unit/integration/system; ca từng fail được retest và bộ regression liên quan pass trong điều kiện đã thử.

**Validation:** Phiên thử tác vụ mới cho thấy người tham gia hiểu rõ trạng thái và đường đi tiếp theo khi mất kết nối. Nhóm ghi giới hạn về số người và điều kiện thử; không khẳng định mọi người dùng sẽ thành công.

**Quyết định:** Product owner và người có thẩm quyền cân nhắc bằng chứng, test chưa chạy, rủi ro tồn dư, khả năng giám sát và phạm vi rollout. Nếu đạt release gate, có thể phát hành giới hạn rồi quan sát thêm.

| Vòng | Câu hỏi quyết định | Bằng chứng chính | Hành động |
|---|---|---|---|
| 1 | Đặc tả có đúng và có phù hợp nhu cầu không? | Test kỹ thuật pass, người dùng hiểu nhầm. | Đổi tiêu chí và thiết kế giao diện. |
| 2 | Bản sửa có đúng và làm hỏng hành vi khác không? | UI/integration test phát hiện stale state; phản hồi mới. | Sửa defect, retest, regression, cải thiện trải nghiệm lỗi. |
| 3 | Giải pháp đã đủ đáng tin để triển khai có kiểm soát chưa? | Test hồi quy, thử tác vụ, đánh giá rủi ro/giới hạn. | Quyết định rollout và giám sát. |

Các kết quả trên **chỉ mang tính minh họa**, mục tiêu là thấy mối quan hệ hai chiều giữa loại phản hồi và hành động tiếp theo.

## 8. Phân loại phản hồi đúng để không sửa nhầm vấn đề

Khi có phản hồi “khách không hoàn tất mua vé”, nhóm không nên ngay lập tức gắn nhãn bug hoặc kết luận UI sai. Cần tìm **cơ sở kỳ vọng** và bằng chứng.

| Loại phát hiện | Ví dụ | Câu hỏi để phân biệt | Cách xử lý thường phù hợp |
|---|---|---|---|
| **Failure/defect so với đặc tả** | Hệ thống giữ ghế 12 phút trong khi yêu cầu là 10 phút. | Expected từ đặc tả là gì? Actual và môi trường nào? | Ghi defect, phân tích nguyên nhân, sửa, confirmation và regression. |
| **Đặc tả chưa phù hợp nhu cầu** | Người dùng hiểu nhầm trạng thái “Giữ chỗ thành công” là đã mua vé, dù câu chữ không vi phạm yêu cầu hiện có. | Nhu cầu/giả thuyết nào không được đáp ứng? | Ghi phát hiện validation, đổi thiết kế/acceptance criteria, đánh giá lại. |
| **Yêu cầu mơ hồ/mâu thuẫn** | Chưa rõ lượt giữ bắt đầu tính từ khi nào. | Có hai cách diễn giải hợp lý không? | Review cùng nghiệp vụ, quyết định quy tắc, cập nhật tài liệu và test. |
| **Khoảng trống bằng chứng** | Test đồng thời bị blocked do môi trường; chưa biết có bán trùng ghế không. | Đã quan sát failure hay chỉ chưa kiểm tra được? | Khắc phục môi trường, thêm test hoặc nêu rủi ro chưa xác minh. |
| **Vấn đề vận hành mới** | Production có độ trễ đối tác thanh toán cao hơn staging. | Điều kiện thực tế nào khác thử nghiệm? | Thu thập log/metric, phân tích rủi ro, kiểm soát và kiểm thử bổ sung. |

Đôi khi một phát hiện thuộc **nhiều loại**. Ví dụ, thông báo sai sau hết hạn vừa vi phạm tiêu chí mới (defect), vừa làm người dùng nhầm lẫn (validation problem). Ghi các mối liên hệ để không sửa một mặt rồi bỏ sót mặt còn lại.

### 8.1. Một báo cáo defect và một báo cáo validation khác nhau ra sao?

**Defect report** cần test ID, bản dựng, điều kiện trước, bước tái hiện, expected/actual, log, tác động, mức ưu tiên, người phụ trách và kết quả sau sửa.

**Validation finding** cần nhóm người dùng, nhiệm vụ, bối cảnh, số lượng/method của phiên thử, hành vi quan sát, bằng chứng (ghi chú/đo đạc đã bảo vệ dữ liệu), cách hiểu có thể có, giả thuyết tiếp theo và quyết định thiết kế/sản phẩm.

Không được ngụy tạo expected result của defect bằng một sở thích chủ quan chưa được thống nhất thành yêu cầu. Ngược lại, cũng không nên bác phản hồi người dùng chỉ vì “không có bug ticket”: nó có thể chỉ ra vấn đề quan trọng hơn ở đặc tả.

## 9. Chọn kỹ thuật theo câu hỏi và chi phí phản hồi

### 9.1. Tự động hóa những điều có oracle ổn định

Các test có quy tắc rõ, chạy thường xuyên và dễ tạo dữ liệu phù hợp với tự động hóa:

- Unit test kiểm tra tính thời hạn, điều kiện chuyển trạng thái, hàm xử lý retry.
- Integration test kiểm tra lưu giữ ghế, giao dịch, queue và cơ chế tránh giữ trùng.
- API/UI test kiểm tra trạng thái và thông báo cụ thể được đồng bộ với server.
- Regression test chạy lại kịch bản từng phát hiện defect.

Ví dụ khung kiểm tra ở mức API, **mã giả** để làm rõ oracle:

```python
def test_expired_hold_cannot_be_paid(hold_api, payment_api, clock):
    clock.freeze("2030-05-01T10:00:00Z")
    hold = hold_api.reserve(seat_id="A12", customer_id="H1")

    clock.advance(minutes=10, seconds=1)
    result = payment_api.pay_for_hold(hold.id)

    assert result.status == "REJECTED_EXPIRED"
    assert hold_api.get(hold.id).status == "EXPIRED"
    assert payment_api.count_successful_charges(hold.id) == 0
```

Đây là mã minh họa giả định có khả năng điều khiển đồng hồ và API thử nghiệm. Trong triển khai thực tế, cần thống nhất quy tắc mốc hết hạn và xác minh các tác động phụ. Test pass cho một trường hợp không thay thế kiểm tra đồng thời, quyền truy cập và sự cố mạng.

### 9.2. Quan sát người dùng để trả lời câu hỏi chưa thể viết assertion đơn giản

Validation nhiều khi cần:

- **Phỏng vấn/quan sát tác vụ** để hiểu cách người dùng hình thành kỳ vọng.
- **Prototype hoặc thử nghiệm khả dụng** để tìm sai lệch ngay trước khi lập trình.
- **UAT có người đại diện nghiệp vụ** để kiểm tra phù hợp quy trình, tình huống bất thường và quy định sử dụng.
- **Phát hành giới hạn và quan sát có kiểm soát** để xem hành trình hoạt động trong bối cảnh thực tế, khi phù hợp với rủi ro.

Không phải thứ gì cũng được đánh giá chỉ bằng cảm nhận. Validation tốt xác định **mục tiêu quan sát được**, ví dụ “người tham gia tự giải thích đúng trạng thái thanh toán và hoàn thành tác vụ mà không cần gợi ý”, đồng thời ghi cách chọn người tham gia và giới hạn kết luận.

### 9.3. Đừng quy đổi nhầm các thước đo

| Chỉ số/bằng chứng | Có thể hỗ trợ kết luận | Không tự chứng minh |
|---|---|---|
| 100% test case đã thực thi trong bộ test | Tiến độ chạy bộ test được định nghĩa. | Toàn bộ rủi ro đã được bao phủ. |
| 95% test pass | Phần lớn test đã chạy theo mẫu số đã nêu đạt kỳ vọng. | “Chất lượng đạt 95%” hoặc người dùng chắc chắn hài lòng. |
| 90% branch coverage | Nhiều nhánh mã được thực thi trong phạm vi phép đo. | Assertion đủ mạnh hay hành vi phù hợp mục đích. |
| Phần lớn người tham gia phiên thử hoàn thành nhiệm vụ | Thiết kế có tín hiệu khả dụng trong mẫu và điều kiện đã thử. | Tỷ lệ thành công của toàn bộ dân số nếu mẫu không đại diện. |
| Tỷ lệ chuyển đổi tăng sau thay đổi | Có biến động tích cực được đo trong môi trường vận hành. | Chính thay đổi đó là nguyên nhân nếu thiếu thiết kế đánh giá phù hợp. |
| Không có bug production trong một tuần | Chưa phát hiện bug trong khoảng thời gian và mức phơi nhiễm đã quan sát. | Hoàn toàn không còn defect hoặc rủi ro. |

Mọi chỉ số cần mô tả **mẫu số, thời gian, phạm vi, nguồn dữ liệu và giới hạn**. Nếu muốn so sánh hai thiết kế, có thể dùng thử nghiệm kiểm soát phù hợp; cần chú ý sai lệch do nhóm người dùng, mùa vụ, thiết bị hoặc thay đổi hệ thống khác.

## 10. Đưa vòng phản hồi vào công việc nhóm hằng ngày

Một quy trình nhẹ không cần thêm nhiều cuộc họp; cần làm rõ **câu hỏi, người sở hữu và dấu vết quyết định**.

### 10.1. Trong refinement/planning

Product owner, QA và developer cùng:

1. Phát biểu kết quả người dùng hoặc nghiệp vụ cần đạt.
2. Kiểm tra các giả định có thể sai và mức rủi ro nếu sai.
3. Chuyển hành vi hệ thống thành acceptance criteria có oracle rõ.
4. Chọn câu hỏi validation còn mở và cách kiểm tra sớm, chẳng hạn prototype hay một phiên thử tác vụ.
5. Ghi liên kết yêu cầu, rủi ro, test case và người chịu trách nhiệm.

### 10.2. Trong development/review

- Developer thiết kế và triển khai kiểm soát theo invariant.
- QA/dev chạy test ở cấp phù hợp và review các trường hợp lỗi, boundary, đồng thời, bảo mật.
- UX/nghiệp vụ có thể demo luồng sớm để xem mô hình và thông điệp có hợp với mục đích.
- Mọi thay đổi yêu cầu cần cập nhật acceptance criteria, test và giả định validation, thay vì chỉ sửa giao diện một cách không truy vết.

### 10.3. Trong test/UAT

- Verification tổng hợp test pass/fail/blocked/not run, defect và coverage theo rủi ro.
- Validation tổng hợp quan sát tác vụ, khó khăn, nhu cầu chưa đáp ứng và giới hạn mẫu.
- Nhóm phân biệt quyết định **sửa defect**, **thay yêu cầu**, **bổ sung bằng chứng** hoặc **chấp nhận rủi ro có điều kiện**.
- Bản sửa phải được confirmation testing và regression testing tương ứng; cải tiến UX cần được validation lại khi có thể.

### 10.4. Trong rollout/vận hành

- Kiểm tra đúng phiên bản, cấu hình và smoke test.
- Quan sát lỗi, độ trễ, trạng thái dữ liệu, retry và các chỉ báo hành trình người dùng.
- Phân tích tín hiệu theo nhóm người dùng và mức phơi nhiễm; tránh suy luận nguyên nhân chỉ từ một biến động.
- Đưa insight và sự cố về backlog với **mục tiêu, quyết định và bằng chứng**, khép lại vòng phản hồi cho phiên bản tiếp theo.

## 11. Thiết kế “release gate” dùng cả hai loại bằng chứng

Một quyết định phát hành không nên chỉ dựa vào “CI xanh” hoặc “khách trong demo có vẻ thích”. Có thể tổ chức theo bốn câu hỏi:

| Câu hỏi | Bằng chứng cần xem | Ví dụ ngưỡng/điều kiện minh họa |
|---|---|---|
| **Đúng quy tắc kỹ thuật?** | Review, test cấp phù hợp, defect và trạng thái sửa. | Không có failure chưa xử lý ở luồng bán trùng ghế trong phạm vi dự kiến phát hành. |
| **Phù hợp mục đích sử dụng?** | Thử tác vụ, chấp nhận nghiệp vụ, quan sát hiểu trạng thái. | Những nhầm lẫn nghiêm trọng về giữ ghế/thanh toán đã được xử lý hoặc có phương án chấp nhận rõ. |
| **Còn khoảng trống/rủi ro nào?** | Test chưa chạy/bị chặn, giới hạn môi trường, quy tắc chưa rõ, giả định chưa kiểm chứng. | Rủi ro cao có người sở hữu, biện pháp kiểm soát và điều kiện đánh giá lại. |
| **Có thể triển khai và theo dõi an toàn?** | Smoke, giám sát, feature flag/rollback, kế hoạch khôi phục, người chịu trách nhiệm. | Cơ chế giới hạn rollout và ứng phó đã được kiểm tra khi áp dụng. |

Đây là **ví dụ**, tổ chức cần thiết lập release gate theo loại sản phẩm, tác động, nghĩa vụ và khẩu vị rủi ro của mình. Đội kiểm thử đưa ra đánh giá dựa trên bằng chứng; quyết định chấp nhận rủi ro phát hành thuộc người hoặc cơ chế có thẩm quyền.

### 11.1. Khi verification đạt nhưng validation chưa đạt

Ví dụ trạng thái giữ chỗ đúng về kỹ thuật nhưng nhiều người dùng hiểu nhầm đã mua vé. Cần xác định hậu quả, ưu tiên sửa cách truyền đạt hoặc điều chỉnh quy trình. Nếu nguy cơ gây thiệt hại lớn, có thể trì hoãn hoặc giới hạn rollout thay vì cho rằng “không có bug” là đủ.

### 11.2. Khi validation có tín hiệu tốt nhưng verification chưa đạt

Khách trong phiên demo thích trải nghiệm nhưng test đồng thời còn fail, có thể bán trùng ghế. Cần xử lý failure, retest và hồi quy; sự yêu thích không loại bỏ nguy cơ sai dữ liệu.

### 11.3. Khi cả hai đều chưa đủ bằng chứng

Ví dụ test tích hợp bị blocked, prototype chỉ được thử với một nhóm không đại diện. Thông điệp đúng là **“chưa thể kết luận cho điều kiện X”**; đề xuất phương án bổ sung test, nghiên cứu/quan sát và giảm phạm vi triển khai. “Không biết” được nêu có căn cứ là dữ liệu quan trọng cho người quyết định.

## 12. Mẫu ghi nhận phản hồi chung cho sản phẩm và kỹ thuật

Một bảng ngắn có thể dùng ở cuối mỗi vòng:

| ID | Câu hỏi cần xác minh/xác nhận | Nguồn và bằng chứng | Kết luận trong phạm vi | Giới hạn | Hành động/owner |
|---|---|---|---|---|---|
| `VER-01` | Ghế không thể bị giữ bởi hai người cùng lúc? | Test `HOLD-RACE-03` trên build `rc-2`, log/DB. | Pass trong điều kiện đã thử. | Chưa thử mức tải cao nhất dự kiến. | Bổ sung performance/concurrency test; QA/dev. |
| `VAL-01` | Khách có hiểu “đang giữ, chưa thanh toán” không? | Quan sát tác vụ với nhóm người dùng mục tiêu. | Phát hiện người tham gia U2 hiểu nhầm. | Mẫu thử nhỏ, cần kiểm tra thiết kế sửa. | Đổi copy và layout; UX/product. |
| `VER-02` | Đồng hồ và server đồng bộ khi refresh/mất mạng? | Integration/UI test `HOLD-TIME-07`. | Fail, UI hiển thị trạng thái cũ. | Chưa biết mức ảnh hưởng production. | Ghi defect, sửa và retest; dev/QA. |
| `VAL-02` | Khách biết cách xử lý sau khi giữ chỗ hết hạn? | Phiên thử nhiệm vụ và quan sát hỗ trợ khách. | Chưa đủ bằng chứng. | Chưa thử flow mới. | Lập phiên thử/đo tín hiệu; product/UX. |

Số hiệu và kết quả trong bảng là **minh họa**. Trong thực tế, nên bổ sung liên kết tài liệu, phiên bản, ngày, ảnh/log được bảo vệ, trạng thái giải quyết và thời điểm xem lại.

### 12.1. Mẫu quyết định một trang

```text
TÍNH NĂNG / NHÓM NGƯỜI DÙNG: [ ... ]
MỤC TIÊU NGƯỜI DÙNG / NGHIỆP VỤ: [ ... ]
PHIÊN BẢN VÀ PHẠM VI: [build, môi trường, thời điểm]

1. VERIFICATION
   - Yêu cầu/tiêu chí: [...]
   - Review và test đã chạy: [ID, pass/fail/blocked/not run]
   - Defect, tác động và rủi ro còn lại: [...]

2. VALIDATION
   - Giả thuyết giá trị và nhiệm vụ: [...]
   - Phương pháp, người tham gia/nhóm người dùng: [...]
   - Quan sát/kết quả và giới hạn: [...]

3. PHẢN HỒI KẾT HỢP
   - Có cần sửa defect, đổi yêu cầu hay kiểm tra thêm không?
   - Các acceptance criteria và test mới cần cập nhật: [...]
   - Người phụ trách và thời điểm đánh giá lại: [...]

4. KHUYẾN NGHỊ PHÁT HÀNH
   - Phát hành / giới hạn / hoãn: [...]
   - Điều kiện và rủi ro được chấp nhận: [...]
   - Người có thẩm quyền quyết định: [...]
   - Theo dõi và phương án ứng phó: [...]
```

Mục tiêu của mẫu là **biến kết quả thành bước tiếp theo**, không phải tăng thủ tục. Có thể đưa các trường này vào ticket/PR/release note hiện có.

## 13. Các sai lầm thường gặp

| Nhận định hoặc cách làm | Vì sao chưa đủ | Cách tiếp cận tốt hơn |
|---|---|---|
| “Unit test pass, vậy người dùng sẽ dùng được.” | Unit test kiểm tra một phạm vi kỹ thuật, chưa chứng minh nhu cầu và hành trình thực tế. | Bổ sung validation nhiệm vụ trên bối cảnh đại diện. |
| “Người dùng thích demo, khỏi cần integration test.” | Trải nghiệm tốt không chứng minh trạng thái và dữ liệu nhất quán. | Kiểm tra các rủi ro kỹ thuật và hành vi phi chức năng phù hợp. |
| “Verification luôn trước, validation chỉ ở cuối.” | Phát hiện muộn nhu cầu sai khiến chi phí sửa lớn; hai hoạt động có thể đan xen. | Thử giả thuyết/prototype sớm, kiểm tra nhiều lần qua các vòng. |
| “QA lo verification, PO lo validation.” | Chia cứng vai trò dễ tạo khoảng trống; cả nhóm phải trao đổi tiêu chí và bằng chứng. | Làm rõ ownership nhưng chia sẻ phát hiện và quyết định. |
| “Khách không thích nên chắc chắn là bug.” | Không hài lòng có thể do giả thuyết sản phẩm, nội dung, ngữ cảnh hoặc defect. | Phân loại theo tiêu chí và bằng chứng trước khi quyết định sửa. |
| “Đổi yêu cầu rồi, test cũ vẫn đủ.” | Bộ test cũ có thể phản ánh đặc tả không còn hiệu lực. | Cập nhật traceability, test oracle, dữ liệu và regression. |
| “Chỉ cần nhìn conversion để xác nhận đã tốt.” | Chỉ số chịu ảnh hưởng giá, mùa vụ, lưu lượng và nhiều yếu tố khác. | Kết hợp nghiên cứu người dùng, phân tích sự kiện và thiết kế đánh giá phù hợp. |
| “Blocked không phải fail nên xem như pass.” | Chưa có kết quả thực thi, vẫn tồn tại vùng chưa biết. | Ghi rõ blocked/not run và ưu tiên theo rủi ro. |
| “100% pass nghĩa là không còn rủi ro.” | Chỉ khẳng định trong tập test và điều kiện đã thực thi. | Nêu rõ giới hạn, coverage theo rủi ro và thông tin cần bổ sung. |

## 14. Bài tập tình huống và gợi ý tự đánh giá

**Tình huống:** Ứng dụng đặt lịch khám cho phép bệnh nhân đổi lịch trong vòng 24 giờ trước cuộc hẹn. Backend đã vượt qua mọi test cho quy tắc thời gian. Khi thử với bệnh nhân, một số người tưởng rằng nút “Gửi yêu cầu đổi lịch” nghĩa là lịch đã đổi xong, dù hệ thống còn cần phòng khám chấp thuận. Đồng thời, một test tích hợp thông báo xác nhận từ phòng khám đang bị blocked vì môi trường gửi tin nhắn lỗi.

**Yêu cầu:** Hãy đề xuất một vòng phản hồi gồm:

1. Hai nhận định thuộc verification và validation.
2. Điều có thể kết luận, điều chưa thể kết luận từ bằng chứng hiện có.
3. Hai thay đổi acceptance criteria hoặc thiết kế cần cân nhắc.
4. Ba hoạt động kiểm tra/quan sát tiếp theo và tiêu chí đánh giá.
5. Điều kiện để trình quyết định phát hành.

### Gợi ý lời giải

- **Verification:** Các test đã chạy hỗ trợ kết luận backend tuân thủ điều kiện đổi lịch trong 24 giờ trên môi trường và phiên bản được thử. Test gửi thông báo bị blocked nên chưa có bằng chứng rằng người bệnh nhận được trạng thái xác nhận đúng.
- **Validation:** Quan sát bệnh nhân cho thấy nhãn nút và trạng thái hiện tại dễ gây hiểu nhầm về thời điểm lịch đổi có hiệu lực. Đây có thể là khoảng trống của yêu cầu/trải nghiệm dù backend đúng quy tắc.
- **Cập nhật tiêu chí:** Sau khi gửi, UI phải hiển thị trạng thái “Đang chờ phòng khám xác nhận”; chỉ hiển thị “Đã đổi lịch” khi hệ thống đã nhận xác nhận hợp lệ. Người bệnh có thể xem lại trạng thái và hướng dẫn nếu yêu cầu bị từ chối hoặc quá hạn.
- **Kiểm tra tiếp:** (1) Integration test cho các trạng thái chờ/chấp thuận/từ chối và thông báo; (2) UI/system test kiểm tra nhãn và trạng thái đồng bộ với server, kèm regression cho luồng đặt lịch cũ; (3) validation với bệnh nhân đại diện thực hiện tác vụ và giải thích trạng thái mà không bị gợi ý.
- **Quyết định:** Đánh giá kết quả kỹ thuật, việc khắc phục test blocked, tác động của nhầm lẫn và giới hạn nghiên cứu trước phát hành; người có thẩm quyền quyết định phạm vi rollout và rủi ro còn lại.

Ví dụ cho thấy một quy tắc backend có thể được verification tốt, nhưng **ngữ nghĩa giao diện và hành trình xác nhận** vẫn cần validation; phản hồi ấy lại phải được biến thành tiêu chí có thể verification trong vòng sau.

## 15. Checklist để khép kín vòng phản hồi

### Nhu cầu và tiêu chí

- [ ] Đã xác định người dùng mục tiêu, nhiệm vụ, bối cảnh và kết quả mong muốn?
- [ ] Có giả thuyết sử dụng nào cần kiểm chứng bằng validation?
- [ ] Yêu cầu/acceptance criteria có thể quan sát, nhất quán và có test oracle?
- [ ] Rủi ro quan trọng về dữ liệu, trạng thái, bảo mật, tải, lỗi mạng và trải nghiệm đã được nhận diện?

### Verification và validation

- [ ] Đã review yêu cầu/thiết kế trước khi phụ thuộc vào mã triển khai?
- [ ] Đã chọn cấp độ và loại kiểm thử phù hợp, không chỉ happy path?
- [ ] Đã chuẩn bị dữ liệu, môi trường, phiên bản và bằng chứng có thể truy vết?
- [ ] Đã thử với người dùng/nghiệp vụ ở bối cảnh đại diện cho mục tiêu sử dụng?
- [ ] Đã phân biệt pass, fail, blocked và not run; nêu rõ giới hạn mẫu và môi trường?

### Phản hồi và quyết định

- [ ] Mỗi phát hiện được phân loại: defect, yêu cầu chưa phù hợp, mơ hồ hay thiếu bằng chứng?
- [ ] Phản hồi validation đã được chuyển thành giả thuyết hoặc acceptance criteria có người sở hữu?
- [ ] Thay đổi sau phản hồi được retest và regression trong vùng ảnh hưởng?
- [ ] Đã đánh giá rủi ro còn lại, khả năng giám sát và phạm vi rollout?
- [ ] Có quyết định, người chịu trách nhiệm, điều kiện hoàn thành và mốc đánh giá lại?

## 16. Ghi nhớ

**Verification hỏi sản phẩm/hiện vật có đáp ứng tiêu chí đã đặt; validation hỏi sản phẩm có phù hợp mục đích và nhu cầu sử dụng thực tế.** Cả hai cần bằng chứng, đều có thể diễn ra sớm và lặp lại trong quá trình phát triển.

Trong một **vòng phản hồi khép kín**, kết quả verification dẫn tới sửa cách xây dựng, còn kết quả validation có thể làm thay đổi điều cần xây dựng. Mọi thay đổi mới phải được kiểm tra lại, đặt trong bối cảnh rủi ro, rồi tiếp tục quan sát người dùng và vận hành.

Khi một nhóm nói “đã kiểm thử xong”, hãy hỏi tiếp: **“Chúng ta đã xác minh đúng theo tiêu chí nào, đã xác nhận nhu cầu nào, còn điều gì chưa biết và phản hồi này đã thay đổi quyết định tiếp theo ra sao?”**
