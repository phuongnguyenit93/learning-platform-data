# TDD, ATDD và BDD: mục đích và mối liên hệ ở mức nền tảng

> **Chương: Kiểm thử trong SDLC** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> TDD, ATDD và BDD đều đưa kiểm thử và ví dụ hành vi vào sớm trong quá trình phát triển, nhưng chúng tập trung vào những câu hỏi khác nhau. **TDD** giúp developer phát triển từng phần nhỏ của mã thông qua vòng lặp test-first; **ATDD** giúp cả nhóm thống nhất tiêu chí chấp nhận trước khi xây dựng tính năng; **BDD** diễn đạt hành vi mong đợi bằng ngôn ngữ chung và ví dụ cụ thể để nghiệp vụ, developer và tester cùng hiểu. Bài học này giải thích mục đích, quy trình và cách kết hợp ba cách tiếp cận trong vòng đời phát triển phần mềm (SDLC).

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích TDD, ATDD và BDD theo mục tiêu, câu hỏi và phạm vi kiểm tra chính.
2. Mô tả vòng lặp **Red – Green – Refactor** của TDD và vai trò của unit test.
3. Phân biệt acceptance criteria, acceptance test, behavioral example và test ở cấp mã.
4. Giải thích cách ATDD và BDD tạo hiểu biết chung giữa chủ sản phẩm/nghiệp vụ, tester và developer.
5. Nhận biết mối liên hệ và khác biệt giữa ba cách tiếp cận; tránh xem chúng là ba công cụ thay thế lẫn nhau.
6. Áp dụng một ví dụ từ làm rõ yêu cầu đến acceptance test, unit test, triển khai, kiểm thử hồi quy và bàn giao.
7. Nhận diện anti-pattern khi dùng TDD, ATDD hoặc BDD máy móc và biết cách chọn mức tự động hóa phù hợp.

## 2. Vì sao cần đưa kiểm thử vào sớm trong SDLC?

Trong quy trình phát triển truyền thống, nhóm có thể viết yêu cầu, thiết kế, code gần xong rồi mới tập trung kiểm thử. Cách làm này vẫn có thể hoạt động trong một số bối cảnh, nhưng thường làm lộ vấn đề muộn:

- Developer hiểu một câu yêu cầu theo cách riêng, tester hiểu theo cách khác.
- Tiêu chí nghiệm thu chỉ được thảo luận khi tính năng gần hoàn thành.
- Mã nguồn khó kiểm thử vì phụ thuộc chặt vào cơ sở dữ liệu, mạng hoặc giao diện.
- Một thay đổi nhỏ gây ảnh hưởng nhiều hành vi nhưng nhóm không có test hồi quy đáng tin cậy.
- Lỗi thiết kế hoặc giả định nghiệp vụ chỉ xuất hiện khi người dùng thử sản phẩm.

TDD, ATDD và BDD đưa các hình thức kiểm tra khác nhau vào **trước hoặc trong lúc phát triển**. Chúng giúp nhóm phát hiện sớm câu hỏi chưa rõ, định hình thiết kế và tạo bằng chứng theo từng mức:

| Cách tiếp cận | Trọng tâm | Câu hỏi chính |
| --- | --- | --- |
| **TDD – Test-Driven Development** | Phát triển mã theo vòng lặp test-first | “Phần logic nhỏ này phải làm gì, và test nào chứng minh được hành vi đó?” |
| **ATDD – Acceptance Test-Driven Development** | Cùng xác định tiêu chí và ví dụ nghiệm thu trước khi xây dựng | “Khi tính năng hoàn thành, những tình huống nào phải được đáp ứng để nghiệp vụ chấp nhận?” |
| **BDD – Behavior-Driven Development** | Mô tả hành vi và ví dụ bằng ngôn ngữ chung | “Hệ thống nên hành xử thế nào trong một tình huống có ý nghĩa với người dùng?” |

Ba cách tiếp cận có thể được dùng đồng thời. TDD thường hoạt động ở vòng lặp phát triển nhỏ; ATDD và BDD hỗ trợ làm rõ hành vi ở cấp tính năng/nghiệp vụ. **Không cách nào tự thay thế review yêu cầu, kiểm thử tích hợp, kiểm thử phi chức năng hoặc validation với người dùng.**

## 3. TDD: phát triển dựa trên kiểm thử

### 3.1. TDD là gì?

**Test-Driven Development (TDD)** là cách phát triển trong đó developer viết một test nhỏ mô tả hành vi mong muốn **trước khi viết phần mã làm test đó đạt**. Developer chạy test để thấy nó thất bại, viết lượng mã tối thiểu để test đạt, rồi refactor để cải thiện thiết kế trong khi vẫn giữ test xanh.

Vòng lặp phổ biến có ba bước:

1. **Red:** viết một test mới và chạy; test phải thất bại vì hành vi chưa được hiện thực hoặc test chưa được đáp ứng.
2. **Green:** viết phần mã tối thiểu để test đạt; chạy lại toàn bộ test liên quan.
3. **Refactor:** cải thiện cấu trúc, tên, tính đơn giản và khả năng bảo trì mà không đổi hành vi; chạy lại test để bảo đảm không làm hỏng chức năng.

```mermaid
flowchart TD
    A["Red: viết test cho hành vi tiếp theo"] --> B["Chạy test và xác nhận thất bại có lý do"]
    B --> C["Green: viết mã tối thiểu để test đạt"]
    C --> D["Chạy lại test mới và test hồi quy"]
    D --> E["Refactor: cải thiện thiết kế"]
    E --> F["Chạy lại test sau refactor"]
    F --> A
```

TDD là một vòng lặp ngắn, có thể kéo dài vài phút cho một hành vi nhỏ. Nó không có nghĩa là viết toàn bộ bộ test của sản phẩm trước khi viết bất kỳ dòng code nào.

### 3.2. Ví dụ TDD: kiểm tra điều kiện mượn sách

Giả sử hệ thống thư viện có quy tắc đã được nghiệp vụ thống nhất:

> Thành viên được mượn sách khi tài khoản không bị khóa, còn ít nhất một bản sách có thể mượn và số lượt mượn đang hoạt động nhỏ hơn giới hạn của thành viên.

Để minh họa một phần logic, ta tách điều kiện kiểm tra thành hàm nhỏ. Trong ví dụ này, việc kiểm tra số bản sách còn khả dụng sẽ được xử lý ở tầng nghiệp vụ khác; hàm dưới chỉ kiểm tra tài khoản và giới hạn lượt mượn.

**Bước Red — viết test trước:**

```python
# test_borrowing.py
from borrowing import can_borrow


def test_member_below_limit_and_not_blocked_can_borrow():
    assert can_borrow(active_loans=2, loan_limit=3, blocked=False) is True


def test_member_at_limit_cannot_borrow():
    assert can_borrow(active_loans=3, loan_limit=3, blocked=False) is False


def test_blocked_member_cannot_borrow_even_below_limit():
    assert can_borrow(active_loans=1, loan_limit=3, blocked=True) is False
```

Nếu module `borrowing` chưa có hoặc hàm `can_borrow` chưa được hiện thực, test sẽ thất bại khi chạy. Điều quan trọng là xác nhận test thất bại **vì lý do mong đợi** (chưa có hành vi), không phải vì lỗi cú pháp hoặc môi trường.

**Bước Green — hiện thực tối thiểu:**

```python
# borrowing.py
def can_borrow(active_loans: int, loan_limit: int, blocked: bool) -> bool:
    if blocked:
        return False
    return active_loans < loan_limit
```

**Bước Refactor — làm rõ quy tắc và kiểm tra thêm biên:**

```python
def can_borrow(active_loans: int, loan_limit: int, blocked: bool) -> bool:
    """Cho biết thành viên còn đủ điều kiện theo giới hạn lượt mượn."""
    if active_loans < 0 or loan_limit < 0:
        raise ValueError("Số lượt mượn và giới hạn không được âm")

    return not blocked and active_loans < loan_limit
```

Refactor ở đây làm rõ kiểm tra dữ liệu đầu vào. Nếu yêu cầu chưa nói số âm phải xử lý thế nào, nhóm cần xác nhận quy tắc trước khi xem exception là expected result chính thức. Một test có thể giúp phát hiện khoảng trống, nhưng không tự cấp thẩm quyền cho tester quyết định chính sách.

### 3.3. TDD mang lại điều gì?

- **Feedback nhanh:** test nhỏ chạy nhanh giúp phát hiện sai lệch ngay khi viết logic.
- **Thiết kế dễ kiểm tra:** developer có động lực tách logic, giảm phụ thuộc và xác định giao diện rõ.
- **Regression ở mức nhỏ:** test giữ lại hành vi đã xây dựng, hỗ trợ thay đổi/refactor.
- **Ví dụ cụ thể về hành vi:** test làm rõ cách hàm phản ứng với dữ liệu và điều kiện.
- **Tập trung vào phạm vi:** developer chỉ cần triển khai phần cần thiết để đáp ứng test hiện tại.

### 3.4. TDD không bảo đảm điều gì?

TDD không tự chứng minh:

- Yêu cầu ban đầu phản ánh đúng nhu cầu người dùng.
- Mọi test đều có expected result chính xác.
- Tích hợp API, DB, hàng đợi và dịch vụ bên ngoài hoạt động đúng.
- Hiệu năng, bảo mật, khả năng tiếp cận và trải nghiệm người dùng đạt yêu cầu.
- Không còn defect ở các tình huống chưa được đưa vào test.

Nếu developer viết test dựa trên cùng một giả định sai với code, cả test lẫn code có thể cùng sai. Vì vậy, TDD cần được đặt trên **test basis đáng tin cậy** và bổ sung bằng review, kiểm thử ở cấp cao hơn cùng validation khi cần.

## 4. ATDD: phát triển dựa trên kiểm thử chấp nhận

### 4.1. ATDD là gì?

**Acceptance Test-Driven Development (ATDD)** là cách nhóm xác định và thống nhất **các tình huống chấp nhận** trước khi hiện thực tính năng. Chủ sản phẩm/nghiệp vụ, tester và developer cùng thảo luận:

- Người dùng muốn hoàn thành công việc nào?
- Điều kiện nào phải đúng trước khi thao tác?
- Hệ thống phải làm gì khi thành công, thất bại hoặc gặp ngoại lệ?
- Kết quả nào có thể quan sát và dùng để xác nhận tiêu chí?

Nhóm thường biến các câu trả lời thành acceptance criteria và acceptance tests. Các test này có thể được tự động hóa ở API hoặc UI, nhưng **ATDD không đồng nghĩa với một công cụ tự động hóa cụ thể**. Điểm cốt lõi là các bên thống nhất ví dụ và điều kiện chấp nhận trước khi xây dựng.

### 4.2. ATDD giúp giải quyết vấn đề gì?

Một yêu cầu như “thành viên đủ điều kiện được mượn sách” có thể tạo ra nhiều cách hiểu:

- Tài khoản đang bị khóa có được mượn không?
- Đã đạt giới hạn lượt mượn thì sao?
- Nếu sách hết bản có thể mượn, hệ thống từ chối hay tạo yêu cầu giữ chỗ?
- Lượt mượn quá hạn có làm tài khoản bị khóa tự động không?

ATDD đưa các câu hỏi đó vào cuộc thảo luận **trước khi code**, giảm khả năng tester và developer tự chọn những cách hiểu khác nhau.

### 4.3. Ví dụ acceptance criteria

Với chính sách thư viện giả định ở trên, nhóm có thể thống nhất các ví dụ:

| ID | Tiền điều kiện | Hành động | Kết quả chấp nhận |
| --- | --- | --- | --- |
| AC-LIB-01 | Tài khoản hoạt động, còn dưới giới hạn, sách có bản khả dụng | Thành viên yêu cầu mượn | Tạo lượt mượn và giảm số bản khả dụng theo quy tắc |
| AC-LIB-02 | Tài khoản hoạt động, đã đạt giới hạn | Yêu cầu mượn | Từ chối; không tạo lượt mượn mới |
| AC-LIB-03 | Tài khoản bị khóa | Yêu cầu mượn | Từ chối; thông báo theo chính sách |
| AC-LIB-04 | Tài khoản đủ điều kiện nhưng sách không còn bản khả dụng | Yêu cầu mượn | Không tạo lượt mượn đang hoạt động; có thể đề xuất giữ chỗ nếu tính năng đó được yêu cầu |

AC-LIB-04 chứa một điểm cần quyết định: chức năng giữ chỗ có nằm trong phạm vi không? Nếu chưa, tiêu chí nên chỉ nói điều chắc chắn đã thống nhất là không tạo lượt mượn khi không có bản khả dụng. Không nên âm thầm thêm tính năng giữ chỗ vào test.

### 4.4. Ai tham gia ATDD?

- **PO/SME:** mô tả mục tiêu và quy tắc, quyết định cách xử lý nghiệp vụ.
- **Tester:** đưa ví dụ biên, dữ liệu bất hợp lệ, ngoại lệ và câu hỏi về oracle.
- **Developer:** đánh giá tính khả thi, phụ thuộc và cách quan sát hành vi.
- **Người dùng đại diện khi phù hợp:** xác nhận các tình huống phản ánh công việc thực tế.

Một kỹ thuật thường dùng là **Three Amigos**: ba góc nhìn nghiệp vụ, phát triển và kiểm thử cùng xem xét một yêu cầu. “Ba người” không nhất thiết là đúng ba cá nhân; điều quan trọng là có đủ ba góc nhìn và người có quyền quyết định.

## 5. BDD: phát triển dựa trên hành vi

### 5.1. BDD là gì?

**Behavior-Driven Development (BDD)** là cách cộng tác để mô tả hành vi mong đợi của hệ thống bằng ngôn ngữ chung, tập trung vào ví dụ cụ thể và giá trị đối với người dùng. BDD phát triển từ các ý tưởng test-first và nhấn mạnh việc dùng ví dụ để thống nhất hiểu biết giữa người nghiệp vụ và kỹ thuật.

BDD thường dùng cấu trúc:

- **Given** — bối cảnh/tiền điều kiện.
- **When** — hành động hoặc sự kiện.
- **Then** — kết quả có thể quan sát.

Đây là cách trình bày hành vi, không phải một ngôn ngữ lập trình hay bằng chứng tự động rằng hệ thống đã được kiểm thử. Gherkin là một cú pháp phổ biến để viết ví dụ Given–When–Then, nhưng **dùng Gherkin không tự động biến một dự án thành BDD**. Nhóm cần thật sự cộng tác, làm rõ hành vi và giữ ví dụ có ý nghĩa.

### 5.2. Ví dụ BDD với thư viện số

```gherkin
Feature: Mượn sách tại thư viện

  Scenario: Thành viên đủ điều kiện mượn một bản sách còn khả dụng
    Given thành viên có tài khoản đang hoạt động
    And thành viên đang có 2 lượt mượn trong giới hạn 3
    And sách có ít nhất một bản có thể mượn
    When thành viên xác nhận yêu cầu mượn sách
    Then hệ thống tạo một lượt mượn cho thành viên
    And số lượt mượn đang hoạt động tăng lên 3
    And số bản có thể mượn giảm đi 1

  Scenario: Thành viên đã đạt giới hạn lượt mượn
    Given thành viên có tài khoản đang hoạt động
    And thành viên đang có 3 lượt mượn trong giới hạn 3
    And sách có bản có thể mượn
    When thành viên xác nhận yêu cầu mượn sách
    Then hệ thống từ chối yêu cầu
    And không tạo lượt mượn mới
    And số bản có thể mượn không thay đổi

  Scenario: Thành viên bị khóa
    Given tài khoản thành viên đang bị khóa
    And sách có bản có thể mượn
    When thành viên xác nhận yêu cầu mượn sách
    Then hệ thống từ chối yêu cầu
    And không tạo lượt mượn mới
```

Các ví dụ này mô tả hành vi ở góc nhìn nghiệp vụ. Chúng không cần phơi bày tên bảng dữ liệu, class hoặc thuật toán nội bộ. Nếu có thể tự động hóa, mỗi bước Gherkin được liên kết với step definition gọi API/UI hoặc một lớp kiểm tra phù hợp.

### 5.3. BDD không phải viết thật nhiều Scenario

Một bộ scenario có giá trị nên:

- Mô tả hành vi có ý nghĩa với người dùng hoặc quy tắc nghiệp vụ.
- Có tiền điều kiện và kết quả đủ rõ để nhiều người hiểu giống nhau.
- Tập trung vào một mục đích chính; tránh nhồi nhiều hành vi không liên quan.
- Dùng từ vựng thống nhất với nghiệp vụ.
- Có thể được xem xét và cập nhật khi chính sách thay đổi.

Không nên viết scenario cho từng click nhỏ hoặc từng dòng code. Điều đó làm tài liệu khó đọc, gắn chặt với giao diện và tốn chi phí bảo trì. Các chi tiết kỹ thuật nhỏ thường phù hợp hơn với unit/component tests của TDD.

## 6. So sánh TDD, ATDD và BDD

| Tiêu chí | TDD | ATDD | BDD |
| --- | --- | --- | --- |
| Trọng tâm | Thiết kế và phát triển logic qua test nhỏ | Thống nhất điều kiện nghiệm thu trước khi code | Thống nhất hành vi qua ví dụ và ngôn ngữ chung |
| Câu hỏi chính | Hàm/thành phần này phải làm gì? | Tính năng phải đáp ứng điều gì để được chấp nhận? | Hệ thống hành xử ra sao trong tình huống có ý nghĩa? |
| Người tham gia điển hình | Chủ yếu developer; tester có thể tư vấn | PO/SME, tester, developer; người dùng khi phù hợp | Nghiệp vụ, developer, tester và các bên liên quan |
| Thời điểm | Vòng lặp triển khai nhỏ, trước/sát lúc viết code | Refinement và trước khi hiện thực tính năng | Từ discovery/refinement đến phát triển và bảo trì |
| Đầu ra thường gặp | Unit tests và mã được thiết kế qua Red–Green–Refactor | Acceptance criteria, acceptance examples/tests | Mô tả hành vi, ví dụ Given–When–Then, scenario |
| Mức kiểm tra thường gặp | Unit/component | Acceptance ở API, service hoặc UI tùy mục tiêu | Hành vi từ góc nhìn nghiệp vụ, có thể ở nhiều cấp |
| Giá trị nổi bật | Feedback nhanh và thiết kế dễ kiểm tra | Giảm hiểu nhầm về điều kiện chấp nhận | Tạo ngôn ngữ chung, ví dụ dễ thảo luận |
| Giới hạn | Không xác nhận nhu cầu nếu test basis sai | Không tự bảo đảm mọi test đã tự động hóa hoặc chạy | Scenario có thể thành tài liệu nặng nếu quá chi tiết/không được duy trì |

### 6.1. Mối liên hệ giữa ba cách tiếp cận

Có thể hình dung:

```mermaid
flowchart TD
    A["Nhu cầu và quy tắc nghiệp vụ"] --> B["BDD: mô tả hành vi bằng ví dụ chung"]
    B --> C["ATDD: thống nhất acceptance criteria / acceptance tests"]
    C --> D["Developer triển khai tính năng"]
    D --> E["TDD: Red – Green – Refactor cho logic nhỏ"]
    E --> F["Integration / system / acceptance tests"]
    F --> G["Bằng chứng, phản hồi và cập nhật yêu cầu"]
    G --> B
```

Đây là một cách phối hợp thường gặp, không phải thứ tự bắt buộc hoặc ranh giới cứng:

- BDD có thể được dùng như cách viết ví dụ trong ATDD.
- ATDD có thể dùng scenario Given–When–Then, nhưng không bắt buộc phải dùng Gherkin.
- TDD có thể được thực hiện độc lập ở một thư viện nhỏ, kể cả khi dự án không áp dụng BDD.
- BDD có thể giúp làm rõ hành vi trước khi quyết định acceptance test nào cần tự động hóa.
- Một acceptance scenario có thể dẫn tới nhiều unit tests, integration tests và hoạt động kiểm thử thủ công.

**Không nên đồng nhất ATDD và BDD hoàn toàn.** Trong thực tế hai cách tiếp cận thường chồng lấn và được dùng cùng nhau. Để phân biệt ở mức nền tảng, có thể nhớ: ATDD nhấn mạnh **định nghĩa và kiểm chứng điều kiện chấp nhận**; BDD nhấn mạnh **diễn đạt hành vi bằng ví dụ và ngôn ngữ chung**.

## 7. Một quy trình kết hợp trong SDLC

Xét tính năng mượn sách. Nhóm có thể phối hợp như sau:

### 7.1. Discovery và refinement

PO/SME mô tả mục tiêu: thành viên đủ điều kiện có thể mượn sách mà không cần nhân viên can thiệp. Tester hỏi về giới hạn, tài khoản khóa, bản sách khả dụng và xử lý khi hết bản. Developer phân tích nguồn dữ liệu về lượt mượn và tồn kho.

Ở bước này:

- BDD hỗ trợ diễn đạt các tình huống có ý nghĩa.
- ATDD giúp cả nhóm thống nhất điều kiện chấp nhận.
- Các điểm chưa quyết định được ghi thành câu hỏi, không tự biến thành expected result.

### 7.2. Thiết kế acceptance tests

Nhóm thống nhất AC-LIB-01 đến AC-LIB-04. Tester và developer xác định cách kiểm tra tại API/service; PO/SME xác nhận kết quả nghiệp vụ. Các tình huống rủi ro cao như tài khoản bị khóa hoặc đạt giới hạn được ưu tiên.

### 7.3. Implement bằng TDD

Developer bắt đầu từ logic nhỏ:

1. Viết test cho thành viên còn dưới giới hạn.
2. Chạy test và xác nhận Red.
3. Viết logic tối thiểu, xác nhận Green.
4. Bổ sung test cho tài khoản bị khóa và đạt ngưỡng.
5. Refactor, chạy lại unit tests.

Khi ghép với repository và service, nhóm thêm integration test để kiểm tra số bản sách, trạng thái lượt mượn và tính nhất quán.

### 7.4. Acceptance và validation

Tester chạy acceptance tests trên build đã tích hợp. Người dùng đại diện thực hiện nhiệm vụ mượn sách trong giao diện thử nghiệm; PO/SME xác nhận quy tắc. Nếu người dùng không hiểu thông báo hoặc quy trình không phù hợp công việc, đó có thể là vấn đề usability/validation dù unit tests vẫn pass.

### 7.5. Phát hành và bảo trì

Nhóm liên kết acceptance examples, test run, defect, build và release notes. Khi chính sách giới hạn lượt mượn thay đổi, PO/SME cập nhật yêu cầu; tester cập nhật acceptance criteria và test; developer cập nhật logic và unit tests; nhóm chạy regression phù hợp.

## 8. Từ một ví dụ nghiệp vụ tới nhiều mức kiểm thử

Một acceptance scenario thường không thay thế toàn bộ test. Ví dụ AC-LIB-02 “đã đạt giới hạn thì từ chối” có thể được phân rã:

| Mức | Test minh họa | Mục đích |
| --- | --- | --- |
| **Unit (TDD)** | active_loans 2/3 → true; 3/3 → false; blocked → false | Kiểm tra logic nhỏ, biên và ưu tiên điều kiện |
| **Component/service** | Gọi service mượn sách với tài khoản đạt giới hạn | Xác minh service thực hiện quy tắc và không tạo loan |
| **Integration** | Service đọc số lượt mượn từ DB và cập nhật khi mượn thành công | Kiểm tra phối hợp và tính nhất quán dữ liệu |
| **API** | Gửi yêu cầu mượn khi tài khoản đã đạt giới hạn | Kiểm tra hợp đồng, mã lỗi và nội dung phản hồi |
| **System/E2E** | Thành viên thao tác trên giao diện | Kiểm tra luồng thực tế, thông báo và trạng thái hiển thị |
| **Acceptance/UAT** | Người dùng đại diện thử các nhiệm vụ mượn và xử lý khi bị từ chối | Xác nhận quy trình có đáp ứng công việc |

Một acceptance scenario có thể bao phủ nhiều lớp; cũng có thể cần nhiều test ở các lớp khác nhau để cung cấp bằng chứng. Tránh sao chép nguyên xi mọi scenario thành test UI vì suite sẽ chậm, dễ lỗi và khó bảo trì.

## 9. Cách viết test theo TDD mà vẫn giữ liên kết với yêu cầu

TDD thường khởi đầu từ test nhỏ, nhưng mỗi test vẫn nên có liên hệ với hành vi hoặc yêu cầu cấp cao hơn.

### 9.1. Phân rã từ acceptance criteria

Với AC-LIB-02:

> Khi tài khoản đang có số lượt mượn bằng giới hạn, yêu cầu mượn mới bị từ chối và không tạo lượt mượn mới.

Có thể tạo các unit tests:

```python
import pytest
from borrowing import can_borrow


@pytest.mark.parametrize(
    ("active_loans", "loan_limit", "blocked", "expected"),
    [
        (2, 3, False, True),
        (3, 3, False, False),
        (4, 3, False, False),
        (0, 3, True, False),
    ],
)
def test_borrow_eligibility(active_loans, loan_limit, blocked, expected):
    assert can_borrow(active_loans, loan_limit, blocked) is expected
```

Test trên xác minh hàm kiểm tra điều kiện. Nó **không** chứng minh rằng service không tạo bản ghi khi kết quả false; việc đó cần test ở cấp service/integration với hậu điều kiện dữ liệu.

### 9.2. Một test nên có mục đích rõ

Tên test tốt giúp đọc ra hành vi:

- `test_member_at_loan_limit_cannot_borrow`
- `test_blocked_member_cannot_borrow`
- `test_unavailable_copy_does_not_create_active_loan`

Tránh tên chung như `test_borrow_1` hoặc `test_case_03` nếu không có liên kết giúp hiểu mục đích. ID test có thể dùng thêm để truy vết tới acceptance criteria.

### 9.3. Không kiểm tra chi tiết nội bộ khi không cần thiết

Nếu acceptance criterion yêu cầu “không tạo lượt mượn”, test nên quan sát trạng thái công khai hoặc dữ liệu qua giao diện/contract phù hợp. Không nhất thiết assert một biến private hoặc gọi một hàm nội bộ cụ thể. Test gắn quá chặt với cấu trúc mã sẽ dễ hỏng khi refactor dù hành vi vẫn đúng.

## 10. ATDD và BDD: viết ví dụ rõ nhưng không tạo tài liệu nặng

### 10.1. Ví dụ nên tập trung vào quy tắc có giá trị

Các scenario tốt thường bao phủ:

- Đường đi thành công chính.
- Biên nghiệp vụ quan trọng.
- Tình huống từ chối hoặc ngoại lệ.
- Quyền và trạng thái ảnh hưởng tới kết quả.
- Hành vi có rủi ro cao hoặc thường gây hiểu nhầm.

Không cần viết scenario cho từng giá trị số nếu nhiều giá trị có thể kiểm tra hiệu quả ở unit test hoặc bằng bảng dữ liệu. Một scenario ở mức nghiệp vụ có thể đại diện cho một quy tắc; bộ test cấp thấp hơn xử lý chi tiết biên.

### 10.2. Gherkin nên diễn đạt hành vi, không mô tả thao tác thừa

So sánh:

**Scenario thiên về giao diện và thao tác:**

```gherkin
Scenario: Bấm nút mượn
  Given tôi mở trình duyệt
  And tôi bấm menu
  And tôi chọn trang sách
  And tôi cuộn xuống
  When tôi bấm nút màu xanh
  Then nút đổi sang màu xám
```

**Scenario mô tả hành vi nghiệp vụ:**

```gherkin
Scenario: Thành viên đủ điều kiện mượn sách còn bản
  Given tài khoản thành viên đang hoạt động
  And thành viên còn lượt mượn theo giới hạn
  And sách có bản khả dụng
  When thành viên yêu cầu mượn sách
  Then hệ thống tạo lượt mượn cho thành viên
  And cập nhật số bản khả dụng
```

Scenario thứ hai vẫn có thể được kiểm tra qua UI, nhưng ngôn ngữ không khóa vào màu nút, vị trí menu hoặc một thiết kế có thể thay đổi.

### 10.3. Example Mapping: cách làm rõ quy tắc bằng ví dụ

Nhóm có thể dùng Example Mapping để tổ chức thảo luận:

- **Rule (quy tắc):** thành viên không được vượt giới hạn lượt mượn.
- **Example (ví dụ):** đang có 2/3 lượt thì được mượn; 3/3 thì bị từ chối.
- **Question (câu hỏi):** lượt mượn quá hạn có tính vào giới hạn không? Yêu cầu giữ chỗ có tính là lượt mượn không?

Ví dụ minh họa:

<table>
  <tr>
    <th>Loại</th>
    <th>Nội dung</th>
    <th>Ý nghĩa</th>
  </tr>
  <tr>
    <td>Rule</td>
    <td>Không vượt giới hạn lượt mượn đang hoạt động</td>
    <td>Quy tắc nghiệp vụ cần được xác nhận</td>
  </tr>
  <tr>
    <td>Example</td>
    <td>2/3 được mượn; 3/3 bị từ chối</td>
    <td>Ví dụ cụ thể để thảo luận và tạo acceptance test</td>
  </tr>
  <tr>
    <td>Question</td>
    <td>Lượt quá hạn hoặc giữ chỗ có tính vào giới hạn không?</td>
    <td>Điểm chưa rõ cần người có thẩm quyền trả lời</td>
  </tr>
</table>

Example Mapping giúp nhóm thấy khi nào một quy tắc đã có đủ ví dụ và khi nào còn quá nhiều câu hỏi. Nó không thay thế việc lưu yêu cầu chính thức hoặc xác định người quyết định.

## 11. Tổ chức tự động hóa và duy trì test

TDD, ATDD và BDD có thể tạo ra nhiều loại test. Cần chọn vị trí tự động hóa dựa trên tốc độ phản hồi, độ ổn định, chi phí bảo trì và giá trị của bằng chứng.

| Loại test | Mức tự động hóa thường phù hợp | Người duy trì chính điển hình |
| --- | --- | --- |
| Unit tests của TDD | Rất phù hợp; chạy thường xuyên trong local/CI | Developer sở hữu mã |
| Service/API acceptance tests | Phù hợp khi contract và dữ liệu ổn định | Developer và tester cùng duy trì |
| BDD scenarios cấp nghiệp vụ | Tự động hóa chọn lọc khi có lợi; có thể giữ một số ví dụ ở dạng tài liệu | Nhóm liên chức năng |
| UI end-to-end | Chọn lọc cho luồng giá trị cao; tránh tạo quá nhiều test mong manh | Tester/automation engineer và developer |
| UAT / exploratory testing | Thường cần người dùng hoặc tester thực hiện có mục tiêu | PO/SME, người dùng đại diện, tester |

### 11.1. Một số nguyên tắc bảo trì

- Dùng fixture/factory để tạo trạng thái dữ liệu có thể lặp lại.
- Mỗi test tự chuẩn bị tiền điều kiện và dọn dữ liệu sau chạy khi phù hợp.
- Tránh phụ thuộc thứ tự giữa các test.
- Tách dữ liệu nhạy cảm; dùng dữ liệu giả lập hoặc đã được phép.
- Khi acceptance criteria thay đổi, cập nhật scenario, test oracle và liên kết yêu cầu.
- Gắn test run với build/commit và môi trường để biết bằng chứng áp dụng cho phiên bản nào.
- Điều tra test flaky; không chỉ chạy lại đến khi pass rồi bỏ qua.

### 11.2. Không đo thành công chỉ bằng số lượng test

Một dự án có 500 Gherkin scenarios không nhất thiết áp dụng BDD tốt hơn dự án có 30 scenario. Cần đánh giá:

- Các ví dụ có được nghiệp vụ, tester và developer cùng hiểu và duyệt?
- Scenario có phản ánh quy tắc và rủi ro quan trọng?
- Có trùng lặp hoặc mô tả chi tiết giao diện không cần thiết?
- Test có chạy ổn định và tạo bằng chứng đúng?
- Khi yêu cầu đổi, nhóm có cập nhật được test basis không?
- Người dùng có hoàn thành nhiệm vụ thực tế không?

Tương tự, 100% unit test pass không chứng minh hệ thống đã đạt acceptance hoặc validation. Mỗi cấp test trả lời một câu hỏi khác nhau.

## 12. Các sai lầm thường gặp khi áp dụng

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| **Viết test sau rồi gọi là TDD** | Mất feedback test-first và cơ hội định hình thiết kế | Thực hiện Red trước khi viết phần mã tương ứng |
| **TDD chỉ assert chi tiết implementation** | Refactor làm test hỏng dù hành vi không đổi | Kiểm tra hành vi quan sát được và contract |
| **ATDD chỉ do tester viết một mình** | Thiếu quyết định nghiệp vụ và hiểu biết về khả thi kỹ thuật | Tổ chức refinement/Three Amigos |
| **Acceptance criteria là câu chung chung** | Không có oracle rõ, mỗi người tự hiểu | Viết ví dụ có dữ liệu, điều kiện và kết quả |
| **BDD bị đồng nhất với Gherkin** | Có file feature nhưng không có cộng tác hoặc shared understanding | Thảo luận hành vi và ví dụ trước khi tự động hóa |
| **Mỗi click UI là một scenario** | Tài liệu dài, dễ hỏng khi UI đổi | Mô tả hành vi nghiệp vụ; test thao tác ở cấp phù hợp |
| **Scenario gọi trực tiếp nhiều bảng DB** | BDD bị trộn với chi tiết implementation | Ẩn chi tiết trong step definition/helper, giữ scenario dễ hiểu |
| **Tự động hóa mọi acceptance example ở UI** | Suite chậm, flaky, chi phí bảo trì cao | Chọn cấp API/service cho phần lớn quy tắc, UI cho luồng quan trọng |
| **Test xanh được xem là bằng chứng không còn lỗi** | Bỏ qua trạng thái, tích hợp và nhu cầu chưa được thử | Báo phạm vi, giới hạn, rủi ro còn lại |
| **Thay đổi yêu cầu nhưng không cập nhật test** | Test lỗi thời hoặc assertion xác nhận chính sách cũ | Quản lý phiên bản và truy vết yêu cầu-test |

## 13. Khi nào nên chọn cách tiếp cận nào?

Không cần áp dụng cùng một mức nghi thức cho mọi tính năng. Hãy chọn theo bản chất công việc:

| Bối cảnh | TDD | ATDD | BDD |
| --- | --- | --- | --- |
| Hàm tính toán, chuyển đổi dữ liệu, xử lý biên | Rất hữu ích | Dùng nếu quy tắc nghiệp vụ cần thống nhất | Có thể dùng ví dụ để giải thích quy tắc |
| Tính năng có nhiều quy tắc nghiệp vụ/ngoại lệ | Hữu ích cho logic nhỏ | Rất hữu ích để thống nhất acceptance | Rất hữu ích để diễn đạt ví dụ và ngôn ngữ chung |
| API có hợp đồng rõ và nhiều consumer | Hữu ích ở logic/contract nhỏ | Hữu ích để thống nhất hành vi API | Có thể mô tả hành vi consumer-visible |
| Nguyên mẫu UX thay đổi nhanh | Có thể dùng ở logic ổn định | Hữu ích nếu tiêu chí nhiệm vụ đã rõ | Hữu ích để thảo luận hành vi người dùng |
| Hệ thống legacy ít test | Bắt đầu từ characterization/regression tests phù hợp | Làm rõ hành vi quan trọng trước khi sửa | Dùng ví dụ để hiểu hành vi đang được kỳ vọng |
| Tính năng có rủi ro cao về tiền/quyền/dữ liệu | Hữu ích nhưng không đủ | Cần làm rõ acceptance và ngoại lệ | Hữu ích để thống nhất hành vi; cần thêm security/integration tests |

**TDD** phù hợp khi developer có thể cô lập logic và tạo feedback nhanh. **ATDD** đặc biệt hữu ích khi nhiều bên có cách hiểu khác nhau hoặc tiêu chí nghiệm thu có nhiều ngoại lệ. **BDD** hữu ích khi nhóm cần ngôn ngữ chung và ví dụ hành vi dễ trao đổi. Có thể dùng cả ba, hoặc chỉ chọn phần phù hợp với rủi ro và khả năng của nhóm.

## 14. Liên kết với các nguyên tắc kiểm thử và SDLC

TDD, ATDD và BDD không loại bỏ các nguyên tắc nền tảng:

- **Testing cho thấy sự hiện diện của defect, không chứng minh tuyệt đối không còn defect.** Test-first vẫn cần lựa chọn test có căn cứ.
- **Kiểm thử vét cạn thường không khả thi.** Acceptance examples, unit tests và scenario phải được chọn theo yêu cầu và rủi ro.
- **Kiểm thử sớm giảm chi phí thay đổi.** Làm rõ acceptance criteria trước code giúp phát hiện thiếu sót khi sửa còn rẻ.
- **Defect tập trung theo khu vực.** Dùng lịch sử lỗi để tăng test ở logic phức tạp hoặc hay thay đổi.
- **Test phụ thuộc bối cảnh.** Cùng một unit test không chứng minh được tích hợp, bảo mật, hiệu năng hay usability.
- **Regression là cần thiết.** Khi thay đổi logic, giữ lại test đã phát hiện defect và chạy lại test liên quan.
- **Validation vẫn cần thiết.** Hệ thống có thể đáp ứng mọi acceptance test nhưng acceptance criteria chưa phản ánh đúng công việc người dùng.

Trong SDLC, ba cách tiếp cận giúp kết nối discovery, refinement, thiết kế, triển khai, tích hợp, nghiệm thu và bảo trì. Chúng tạo ra feedback sớm ở nhiều mức, nhưng nhóm vẫn cần review, exploratory testing, security/performance testing và giám sát sau phát hành theo phạm vi.

## 15. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân biệt ba cách tiếp cận

Một nhóm phát triển tính năng mượn sách:

- Developer viết test cho hàm kiểm tra số lượt mượn trước khi viết hàm.
- PO, tester và developer cùng thống nhất tình huống tài khoản bị khóa phải từ chối mượn.
- Nhóm mô tả tình huống bằng Given–When–Then để mọi người cùng hiểu hành vi.

**Câu hỏi:** Mỗi hoạt động thể hiện cách tiếp cận nào?

**Đáp án gợi ý:** Hoạt động đầu là TDD; hoạt động thứ hai là ATDD; hoạt động thứ ba là BDD. Hai hoạt động sau có thể được kết hợp: ví dụ Given–When–Then có thể chính là acceptance example được cả nhóm thống nhất.

### Bài tập 2 — Thiết kế vòng lặp TDD

Hàm kiểm tra điều kiện mượn sách nhận số lượt mượn hiện tại và giới hạn. Hãy đề xuất thứ tự ba test đầu tiên và mô tả Red–Green–Refactor.

**Đáp án gợi ý:**

1. 2/3 lượt → được mượn.
2. 3/3 lượt → không được mượn.
3. 4/3 lượt → không được mượn hoặc trạng thái đầu vào được xử lý theo quy tắc đã xác định.

Viết test đầu tiên, chạy và xác nhận thất bại do hàm chưa có; viết logic tối thiểu để đạt; refactor tên/điều kiện; thêm test tiếp theo. Với trường hợp 4/3, cần làm rõ đây là trạng thái có thể xuất hiện và expected result ra sao trước khi xem exception là quy tắc chính thức.

### Bài tập 3 — Viết acceptance criteria

Yêu cầu: “Thành viên đủ điều kiện có thể mượn sách.”

**Nhiệm vụ:** Viết ít nhất ba ví dụ bao gồm thành công, đạt giới hạn và tài khoản bị khóa.

**Đáp án gợi ý:**

- Tài khoản hoạt động, còn dưới giới hạn, sách có bản khả dụng → tạo lượt mượn.
- Tài khoản hoạt động, số lượt bằng giới hạn → từ chối và không tạo lượt mượn.
- Tài khoản bị khóa, sách có bản khả dụng → từ chối và không tạo lượt mượn.

Nếu sách không còn bản, cần quyết định có hỗ trợ giữ chỗ hay không; không tự suy diễn.

### Bài tập 4 — BDD có phải chỉ là Gherkin?

Một nhóm viết 200 scenario Gherkin nhưng tester tự viết, PO chỉ ký duyệt cuối cùng, developer không tham gia thảo luận.

**Câu hỏi:** Nhóm đã thể hiện đầy đủ tinh thần BDD chưa? Vì sao?

**Đáp án gợi ý:** Chưa. Có cú pháp Gherkin nhưng thiếu cộng tác và shared understanding. BDD đòi hỏi các bên cùng làm rõ hành vi, ví dụ và từ vựng; số lượng scenario không chứng minh cách tiếp cận đã được áp dụng hiệu quả.

### Bài tập 5 — Chọn cấp test cho một acceptance scenario

Scenario: Khi thành viên đã đạt giới hạn, yêu cầu mượn sách phải bị từ chối và không tạo lượt mượn mới.

**Câu hỏi:** Cần những test nào để có bằng chứng ở các mức khác nhau?

**Đáp án gợi ý:** Unit test cho hàm kiểm tra điều kiện; service/component test cho quy trình mượn; integration test kiểm tra dữ liệu không tạo thêm loan; API test xác minh response; E2E test kiểm tra giao diện và thông báo; UAT nếu cần xác nhận quy trình với người dùng đại diện. Không nhất thiết tự động hóa tất cả ở UI.

### Bài tập 6 — Nhận diện anti-pattern TDD

Developer viết toàn bộ hàm mượn sách, sau đó viết một test duy nhất kiểm tra trường hợp thành công và gọi đó là TDD.

**Câu hỏi:** Điểm nào không phù hợp? Cần cải thiện gì?

**Đáp án gợi ý:** Test được viết sau phần mã nên không theo vòng test-first Red–Green–Refactor. Một test duy nhất cũng không bao phủ giới hạn, tài khoản khóa và dữ liệu ngoại lệ. Có thể bắt đầu từ test nhỏ cho hành vi đầu tiên, chạy Red, viết logic tối thiểu, refactor và tiếp tục theo các trường hợp đã thống nhất.

### Bài tập 7 — Xử lý bất đồng về expected result

Tester cho rằng tài khoản bị khóa nhưng vẫn còn lượt mượn phải được phép mượn. SME nói mọi tài khoản bị khóa đều bị từ chối. Developer đã viết code theo cách thứ nhất.

**Câu hỏi:** Nhóm nên làm gì?

**Đáp án gợi ý:** Tìm nguồn yêu cầu, xác nhận SME có thẩm quyền và ghi quyết định. Nếu quy tắc là từ chối, cập nhật acceptance criteria/scenario, developer sửa logic, tester bổ sung acceptance và regression test. Không dùng ý kiến cá nhân của tester hoặc hiện thực hiện tại làm expected result.

## 16. Checklist thực hành cho nhóm

- [ ] PO/SME đã mô tả mục tiêu và quy tắc nghiệp vụ quan trọng.
- [ ] Tester và developer đã cùng review yêu cầu, ví dụ, ngoại lệ và rủi ro.
- [ ] Acceptance criteria có tiền điều kiện, hành động, kết quả và oracle rõ.
- [ ] Những câu hỏi chưa được quyết định có owner và trạng thái; không tự đoán.
- [ ] Nhóm dùng BDD/Given–When–Then khi nó giúp diễn đạt hành vi rõ hơn.
- [ ] Developer viết test trước cho logic nhỏ khi áp dụng TDD và xác nhận Red đúng lý do.
- [ ] Mã được triển khai tối thiểu để Green, sau đó refactor và chạy regression.
- [ ] Acceptance tests được chọn ở cấp phù hợp; không tự động hóa mọi scenario ở UI.
- [ ] Test data, môi trường, phiên bản và phụ thuộc được kiểm soát.
- [ ] Bằng chứng test được liên kết với requirement, test ID và build.
- [ ] Có kiểm thử tích hợp, phi chức năng, exploratory hoặc validation theo rủi ro.
- [ ] Nhóm báo cáo rõ test đã chạy, giới hạn và rủi ro còn lại trước bàn giao.

---

## Ghi nhớ

**TDD** là vòng lặp phát triển mã dựa trên test-first: Red, Green, Refactor. **ATDD** là cách cả nhóm thống nhất điều kiện và ví dụ chấp nhận trước khi hiện thực tính năng. **BDD** giúp diễn đạt hành vi bằng ngôn ngữ chung và ví dụ cụ thể để nghiệp vụ, tester và developer cùng hiểu. Ba cách tiếp cận bổ trợ nhau: BDD có thể giúp tạo ví dụ, ATDD biến ví dụ thành điều kiện chấp nhận, còn TDD giúp developer triển khai logic nhỏ với feedback nhanh. Chúng không thay thế kiểm thử tích hợp, kiểm thử phi chức năng hoặc validation với người dùng. Giá trị của chúng đến từ **yêu cầu rõ, ví dụ có ý nghĩa, test oracle đáng tin cậy và sự phối hợp liên tục trong SDLC**.
