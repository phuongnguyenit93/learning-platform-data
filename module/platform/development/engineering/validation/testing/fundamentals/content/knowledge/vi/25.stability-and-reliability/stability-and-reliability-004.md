# Ngẫu nhiên, seed và lưu đầu vào gây lỗi

**Chương:** Độ ổn định và tin cậy  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao dữ liệu ngẫu nhiên giúp mở rộng khả năng khám phá lỗi và vì sao nó có thể làm test khó tái lập.
2. Phân biệt ngẫu nhiên giả lập (pseudo-random) với nguồn ngẫu nhiên an toàn cho mật mã.
3. Sử dụng seed để tái tạo một chuỗi dữ liệu trong cùng điều kiện.
4. Nhận diện các yếu tố ngoài seed có thể khiến một lần chạy không tái hiện failure.
5. Thiết kế property-based test và fuzz test với ràng buộc đầu vào phù hợp.
6. Thu nhỏ (shrink/minimize) đầu vào gây lỗi để tìm trường hợp đơn giản nhất có thể tái hiện.
7. Lưu seed, đầu vào thực tế, phiên bản generator và metadata môi trường.
8. Phát lại đầu vào đã lưu và chuyển failure thành regression test.
9. Quản lý corpus đầu vào, phân loại lỗi và bảo vệ dữ liệu nhạy cảm.
10. Tích hợp kiểm thử ngẫu nhiên vào CI theo chiến lược ổn định và có thể điều tra.

## 1. Vì sao kiểm thử cần dữ liệu ngẫu nhiên?

Một bộ test với vài ví dụ cố định có thể xác minh các trường hợp đã biết, nhưng không thể bao phủ mọi tổ hợp đầu vào. Ví dụ, một hàm chuẩn hóa chuỗi có thể hoạt động với email thông thường nhưng gặp lỗi khi nhận ký tự Unicode kết hợp, khoảng trắng đặc biệt, chuỗi rất dài hoặc một tổ hợp dấu ít gặp.

Dữ liệu ngẫu nhiên giúp khám phá những tổ hợp mà người viết test chưa nghĩ tới. Thay vì chỉ kiểm tra một vài ví dụ, test có thể sinh nhiều đầu vào khác nhau rồi xác minh một hoặc nhiều thuộc tính luôn phải đúng.

Ví dụ, với một giỏ hàng hợp lệ:

- Tổng tiền không được âm.
- Tổng số lượng phải bằng tổng số lượng các dòng.
- Chuẩn hóa rồi phân tích lại dữ liệu không được làm thay đổi ý nghĩa.
- Áp dụng cùng một yêu cầu thanh toán với cùng khóa idempotency không tạo giao dịch thứ hai.

Một generator có thể tạo hàng trăm hoặc hàng nghìn giỏ hàng với số dòng, giá, số lượng và loại giảm giá khác nhau. Nếu một đầu vào làm thuộc tính bị vi phạm, test cần lưu đủ thông tin để tái hiện.

Ngẫu nhiên không tự động làm test tốt hơn. Generator có thể tạo dữ liệu vô nghĩa, không hợp lệ theo schema hoặc không phản ánh quy tắc nghiệp vụ. Giá trị của phương pháp nằm ở việc sinh đầu vào có kiểm soát, kiểm tra thuộc tính rõ ràng và bảo toàn được bằng chứng khi có lỗi.

## 2. Ngẫu nhiên giả lập và seed

### 2.1. Pseudo-random number generator

Phần lớn chương trình kiểm thử dùng bộ sinh số giả ngẫu nhiên (pseudo-random number generator, PRNG). PRNG bắt đầu từ một trạng thái nội bộ và tạo ra một chuỗi giá trị có vẻ ngẫu nhiên theo thuật toán xác định.

Với cùng thuật toán, cùng phiên bản và cùng seed, PRNG thường tạo lại cùng chuỗi đầu ra. Đây là đặc điểm hữu ích cho kiểm thử: một đầu vào thất bại có thể được tái tạo thay vì phụ thuộc may rủi.

### 2.2. Seed là gì?

Seed là giá trị khởi tạo trạng thái của PRNG. Có thể hiểu seed như điểm bắt đầu của một chuỗi tạo dữ liệu.

Ví dụ minh họa:

~~~text
seed = 48291
generator = createRandomGenerator(seed)

value1 = generator.next()
value2 = generator.next()
value3 = generator.next()
~~~

Nếu chạy lại cùng generator với seed 48291 và cùng thứ tự gọi, chuỗi giá trị thường được tạo lại. Nếu thay seed, chuỗi có thể khác.

Seed không phải toàn bộ dữ liệu đầu vào. Nó chỉ giúp tái tạo chuỗi sinh dữ liệu khi thuật toán, phiên bản, thứ tự gọi và cấu hình vẫn tương thích.

### 2.3. Seed cố định và seed thay đổi

| Cách dùng | Mục đích | Ưu điểm | Lưu ý |
|---|---|---|---|
| Seed cố định | Chạy ổn định một tập test trong CI | Dễ tái lập | Có thể khám phá ít biến thể nếu chỉ dùng một seed |
| Seed thay đổi theo lần chạy | Khám phá thêm đầu vào | Mở rộng phạm vi | Phải ghi seed để tái hiện |
| Nhiều seed định kỳ | Khám phá rộng theo lịch | Cân bằng ổn định và đa dạng | Cần lưu kết quả và giới hạn thời gian |
| Seed từ đầu vào lỗi | Phát lại failure | Hữu ích cho regression | Cần giữ cả input thực tế và metadata |

Một chiến lược thường dùng là chạy seed cố định trong pipeline nhanh, sau đó chạy thêm các seed khác trong job định kỳ hoặc job khám phá. Khi phát hiện lỗi, lưu seed và đầu vào gây lỗi để replay.

### 2.4. Không dùng seed để tạo bí mật trong production

PRNG có seed biết trước không phù hợp để tạo mật khẩu, token xác thực, nonce bảo mật hoặc khóa bí mật. Nếu kẻ khác đoán được seed hoặc trạng thái, họ có thể dự đoán đầu ra.

Production cần nguồn ngẫu nhiên an toàn cho mật mã (cryptographically secure random number generator, CSPRNG) khi tạo giá trị bảo mật. Test có thể inject nguồn ngẫu nhiên xác định để kiểm tra logic, nhưng không được thay thế cơ chế bảo mật production bằng PRNG dễ dự đoán.

## 3. Seed không bảo đảm mọi failure đều tái hiện

Cùng seed là điều kiện hữu ích nhưng chưa đủ. Một test có thể vẫn cho kết quả khác nếu môi trường hoặc thứ tự thực thi thay đổi.

Các yếu tố thường ảnh hưởng:

- Phiên bản thư viện hoặc thuật toán generator.
- Thứ tự gọi hàm random.
- Số lượng worker và cách chia luồng.
- Thứ tự chạy test.
- Clock, timezone và locale.
- Dữ liệu nền hoặc trạng thái database.
- Phiên bản ứng dụng và cấu hình feature flag.
- Hành vi bất đồng bộ, race condition và lịch chạy thread.
- Kết quả từ network hoặc dịch vụ ngoài.
- Nền tảng hệ điều hành, kiến trúc hoặc runtime.

Ví dụ, test A và test B dùng chung một generator toàn cục. Khi chạy riêng, A gọi random trước nên nhận giá trị đầu tiên. Khi chạy song song, B có thể lấy giá trị đó trước. Seed không thay đổi nhưng đầu vào của A đã khác.

### 3.1. Tạo generator riêng cho từng test

Nên tránh trạng thái PRNG toàn cục dùng chung nếu test có thể chạy song song. Cấp một generator riêng cho từng test hoặc từng worker:

~~~typescript
function runPropertyTest(seed: number) {
  const random = createSeededRandom(seed);
  const order = orderArbitrary.generate(random);
  return verifyOrderProperties(order);
}
~~~

Nếu nhiều generator cần liên hệ với nhau, có thể tạo seed con từ seed gốc và nhãn test ổn định. Cách này giảm phụ thuộc vào thứ tự gọi của các test khác.

### 3.2. Kiểm soát clock riêng

Nếu test tạo dữ liệu ngẫu nhiên có timestamp, cùng seed nhưng dùng thời gian hiện tại vẫn có thể sinh đầu vào khác. Truyền clock cố định hoặc ghi rõ thời điểm được dùng.

### 3.3. Phân biệt lỗi ngẫu nhiên với lỗi không xác định

Một test thất bại ở seed khác nhau mỗi lần có thể là:

- Lỗi do một vùng đầu vào hiếm.
- Race condition.
- Shared state bị rò giữa test.
- Dependency ngoài không ổn định.
- Test có assertion hoặc setup không xác định.

Không nên gắn nhãn flaky chỉ vì failure khó tái hiện. Trước tiên hãy lưu bằng chứng và kiểm tra các yếu tố có thể thay đổi.

## 4. Property-based testing

Property-based testing kiểm tra một thuộc tính tổng quát trên nhiều đầu vào được sinh tự động, thay vì chỉ xác minh một ví dụ cụ thể.

### 4.1. Example-based và property-based

| Cách tiếp cận | Câu hỏi |
|---|---|
| Example-based | Với đầu vào A, kết quả có đúng B không? |
| Property-based | Với mọi đầu vào hợp lệ thuộc miền đã xác định, thuộc tính P có luôn đúng không? |

Hai cách bổ trợ nhau. Ví dụ cố định giúp diễn đạt trường hợp nghiệp vụ quan trọng; property-based test mở rộng phạm vi và có thể tìm tổ hợp chưa được nghĩ tới.

### 4.2. Xác định property trước khi sinh dữ liệu

Một property tốt phải:

- Có ý nghĩa nghiệp vụ hoặc kỹ thuật rõ ràng.
- Có thể kiểm tra bằng assertion.
- Xác định miền đầu vào hợp lệ.
- Không phụ thuộc vào một ví dụ duy nhất.
- Có expected độc lập với implementation đang kiểm tra.

Ví dụ với hàm tính tổng:

~~~typescript
property("tổng giỏ hàng bằng tổng các dòng", arbitraryCart, cart => {
  const expected = cart.items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0
  );
  expect(calculateSubtotal(cart.items)).toBe(expected);
});
~~~

Đoạn mã là pseudocode minh họa; cú pháp cụ thể tùy thư viện property-based testing.

### 4.3. Các thuộc tính thường dùng

**Bất biến (invariant):**

- Số dư không âm nếu nghiệp vụ không cho phép âm.
- Tổng tiền không âm.
- Trạng thái đơn luôn thuộc tập trạng thái được phép.
- Quan hệ tham chiếu luôn trỏ tới đối tượng tồn tại.

**Tính thuận nghịch hoặc round-trip:**

- Serialize rồi deserialize giữ nguyên ý nghĩa dữ liệu.
- Encode rồi decode khôi phục nội dung ban đầu trong miền hỗ trợ.
- Parse rồi format không làm thay đổi giá trị theo quy tắc.

**Tính idempotent:**

- Chuẩn hóa dữ liệu hai lần cho kết quả giống một lần.
- Xử lý cùng event ID nhiều lần không lặp side effect.
- Retry cùng idempotency key không tạo giao dịch trùng.

**Tính đơn điệu hoặc quan hệ:**

- Tăng số lượng không làm giảm subtotal nếu giá không âm.
- Thêm một khoản phí không làm tổng thấp hơn trước đó.
- Giảm quyền không làm người dùng có thêm khả năng truy cập.

### 4.4. Chọn generator theo domain

Generator nên tạo dữ liệu có ý nghĩa:

- Số tiền dùng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal phù hợp.
- Ngày tháng nằm trong miền và timezone đã xác định.
- Đơn hàng có dòng hàng, sản phẩm và customer liên kết hợp lệ.
- Trạng thái được sinh theo state machine hợp lệ nếu đang kiểm tra luồng bình thường.
- Payload lỗi được tạo có chủ đích khi kiểm tra validation.

Nếu generator tạo quá nhiều dữ liệu vô nghĩa, test sẽ tốn thời gian mà ít khám phá được hành vi có giá trị.

## 5. Fuzz testing và dữ liệu bất thường

Fuzz testing cung cấp nhiều đầu vào, thường bao gồm giá trị bất thường, cấu trúc méo hoặc chuỗi dài, để tìm lỗi xử lý.

### 5.1. Fuzzing khác property-based testing như thế nào?

Hai phương pháp có thể chồng lấn:

- Property-based testing thường bắt đầu từ một property được định nghĩa và generator có cấu trúc.
- Fuzzing thường tập trung khám phá lỗi bằng cách biến đổi hoặc tạo đầu vào trên một vùng rộng, có thể gồm đầu vào không hợp lệ.

Fuzzing có thể kiểm tra parser, decoder, serializer, protocol handler và các ranh giới nhận dữ liệu không tin cậy.

### 5.2. Những đầu vào nên cân nhắc

- Chuỗi rỗng, chuỗi rất dài và chuỗi chỉ có khoảng trắng.
- Unicode, ký tự kết hợp, emoji và ký tự điều khiển.
- Số âm, số rất lớn, số sát giới hạn và giá trị đặc biệt.
- Mảng rỗng, mảng lồng sâu và phần tử trùng.
- JSON thiếu trường, thừa trường hoặc sai kiểu.
- Ngày không tồn tại, timezone không hợp lệ hoặc timestamp sát biên.
- Tệp rỗng, tệp bị cắt, header sai hoặc kích thước lớn.
- Payload lặp, đảo thứ tự hoặc chứa trường không mong đợi.

Chỉ chạy fuzz test trên môi trường được phép và giới hạn tài nguyên. Không dùng payload phá hoại trên hệ thống production hoặc dịch vụ của bên thứ ba.

### 5.3. Giới hạn tài nguyên

Fuzzer cần giới hạn:

- Thời gian chạy.
- Số lượng trường hợp.
- Kích thước đầu vào.
- Bộ nhớ.
- Độ sâu cấu trúc.
- Số lần retry hoặc tái khởi động.

Nếu không có giới hạn, một generator có thể tạo dữ liệu cực lớn hoặc vòng lặp không kết thúc, khiến job CI bị treo.

## 6. Shrinking: thu nhỏ đầu vào gây lỗi

Khi một đầu vào phức tạp làm test thất bại, việc hiểu nguyên nhân có thể khó. **Shrinking** là quá trình tìm đầu vào nhỏ hơn nhưng vẫn giữ được failure.

Ví dụ, generator tạo một giỏ hàng có 30 dòng, 7 mã giảm giá và nhiều thuộc tính. Test thất bại. Shrinker có thể lần lượt:

- Loại bỏ dòng hàng không cần thiết.
- Giảm số lượng.
- Đơn giản hóa giá trị.
- Bỏ trường tùy chọn.
- Giảm độ dài chuỗi.

Cuối cùng, failure có thể được thu nhỏ thành một giỏ hàng chỉ có hai dòng với cùng một sản phẩm nhưng hai mức giá khác nhau. Trường hợp này dễ hiểu và dễ chuyển thành regression test hơn.

### 6.1. Shrinking cần bảo toàn điều kiện gây lỗi

Một candidate nhỏ hơn chỉ có ích nếu vẫn tái hiện failure. Shrinker cần đánh giá lại property sau mỗi biến đổi.

Không phải mọi generator đều có shrinking tốt. Với dữ liệu có quan hệ phức tạp, shrinker phải giữ được cấu trúc tối thiểu hợp lệ hoặc biết cách tạo một đầu vào lỗi có chủ đích.

### 6.2. Phân biệt shrinking với sửa dữ liệu thủ công

Shrinking là quá trình có hệ thống, thường được framework hỗ trợ. Người kiểm thử có thể tiếp tục đơn giản hóa bằng tay sau đó, nhưng cần xác minh mỗi thay đổi vẫn tái hiện đúng lỗi.

### 6.3. Lưu cả đầu vào gốc và đầu vào đã thu nhỏ

Nên giữ:

- Seed và cấu hình tạo đầu vào ban đầu.
- Input đầy đủ đã gây lỗi.
- Input tối giản sau shrinking.
- Phiên bản generator và framework.
- Kết quả assertion và log liên quan.

Seed giúp tái tạo quá trình sinh; input tối giản giúp tái hiện nhanh và dễ đọc. Hai loại bằng chứng bổ sung cho nhau.

## 7. Lưu đầu vào gây lỗi

Khi test phát hiện failure, điều quan trọng là không để mất bằng chứng sau khi job kết thúc.

### 7.1. Ghi những gì?

Một failure record nên có:

| Trường | Mục đích |
|---|---|
| Test/property ID | Biết thuộc tính nào thất bại |
| Seed | Tái tạo chuỗi ngẫu nhiên |
| Input gốc | Đầu vào thực tế đã gây lỗi |
| Input đã shrink | Trường hợp nhỏ nhất tìm được |
| Generator name/version | Biết thuật toán tạo dữ liệu |
| Framework version | Tái tạo hành vi sinh và shrink |
| Application build/commit | Biết code nào được kiểm tra |
| Runtime/platform | Biết môi trường thực thi |
| Locale/timezone/clock | Tái tạo quy tắc định dạng và thời gian |
| Config/feature flags | Tái tạo điều kiện ứng dụng |
| Execution mode | Worker, concurrency và thứ tự chạy |
| Failure message/stack | Hiểu điểm thất bại |
| Timestamp và run ID | Liên kết với CI/job |

Không phải test nào cũng cần mọi trường. Hãy lưu metadata đủ để giải thích những yếu tố có thể ảnh hưởng kết quả.

### 7.2. Ví dụ failure record

~~~json
{
  "testId": "cart-subtotal-property",
  "seed": 48291,
  "generator": {
    "name": "cart-arbitrary",
    "version": "2.3.1"
  },
  "frameworkVersion": "1.8.0",
  "applicationCommit": "a1b2c3d",
  "runtime": "node-test",
  "locale": "vi-VN",
  "timezone": "UTC",
  "input": {
    "items": [
      { "unitPrice": 1200, "quantity": 2 },
      { "unitPrice": 500, "quantity": 1 }
    ]
  },
  "shrunkInput": {
    "items": [
      { "unitPrice": 1, "quantity": 1 },
      { "unitPrice": 1, "quantity": 1 }
    ]
  },
  "failure": "Expected subtotal to equal the sum of line totals",
  "runId": "ci-run-001"
}
~~~

Các giá trị chỉ minh họa. Không đưa token, mật khẩu, dữ liệu cá nhân hoặc secret thật vào failure record.

### 7.3. Lưu input thực tế thay vì chỉ lưu seed

Nếu generator thay đổi phiên bản hoặc thứ tự gọi random khác đi, cùng seed có thể không tái tạo đúng input cũ. Vì vậy, với failure quan trọng, hãy lưu trực tiếp input đã gây lỗi ở dạng có thể phát lại.

### 7.4. Chọn định dạng lưu

Tùy loại dữ liệu:

- JSON/YAML cho cấu trúc đơn giản.
- File nhị phân cho parser hoặc binary protocol.
- Fixture có version cho dữ liệu nghiệp vụ.
- Artifact có checksum cho file lớn.
- Corpus directory cho fuzzing.

Định dạng cần giữ kiểu dữ liệu, encoding, thứ tự nếu có ý nghĩa và khả năng đọc lại bằng test harness.

## 8. Phát lại failure và tạo regression test

Một failure chỉ có giá trị lâu dài khi nhóm có thể tái hiện, sửa và xác minh rằng lỗi không quay lại.

### 8.1. Quy trình replay

1. Lấy failure record và input đã lưu.
2. Checkout đúng build/commit hoặc xác định phiên bản tương thích.
3. Cài đúng phiên bản generator/framework nếu cần tái tạo quá trình sinh.
4. Khôi phục cấu hình, locale, timezone và clock liên quan.
5. Chạy test ở chế độ replay với input cố định.
6. Xác minh failure còn tái hiện.
7. Sau khi sửa, chạy lại để xác minh PASS.

### 8.2. Hai chế độ replay

**Replay theo seed:** chạy generator với seed đã ghi. Hữu ích khi cần tái hiện toàn bộ chuỗi khám phá.

**Replay theo input:** nạp trực tiếp input đã lưu, không cần sinh lại. Hữu ích khi generator hoặc thuật toán random đã thay đổi.

Nên hỗ trợ cả hai nếu công cụ và định dạng dữ liệu cho phép.

### 8.3. Chuyển failure thành regression case

Khi tìm ra nguyên nhân:

- Tạo test cố định cho input tối giản.
- Đặt tên mô tả điều kiện và expected.
- Giữ seed hoặc corpus entry nếu nó còn có giá trị khám phá.
- Liên kết với defect hoặc issue đã xác nhận.
- Bảo đảm test chạy ổn định trong pipeline phù hợp.

Không nên chỉ giữ một seed trong danh sách random dài mà không có assertion hoặc ghi chú về lỗi đã phát hiện.

### 8.4. Không bỏ qua failure chỉ vì lần chạy sau PASS

Nếu một seed thất bại một lần rồi PASS ở lần sau, hãy giữ failure record và điều tra. Có thể đó là race condition, shared state, dependency ngoài hoặc một yếu tố thời gian. Chạy lại PASS không xóa bằng chứng failure trước đó.

## 9. Corpus cho fuzz testing

Corpus là tập các đầu vào được lưu để dùng lại trong quá trình fuzzing. Một corpus tốt chứa các trường hợp đại diện, đầu vào từng gây lỗi và các cấu trúc giúp khám phá nhánh xử lý mới.

### 9.1. Thành phần corpus

- Seed input nhỏ và hợp lệ.
- Input biên.
- Input không hợp lệ có chủ đích.
- Input đã gây crash hoặc vi phạm property.
- Input đã được tối giản.
- Metadata và nhãn phân loại.

### 9.2. Quản lý corpus

- Loại bỏ bản sao trùng khi có thể.
- Giữ input gây lỗi đã xác nhận.
- Ghi nguồn và phiên bản.
- Giới hạn kích thước và số lượng.
- Chia nhóm theo parser, endpoint hoặc property.
- Không chứa dữ liệu thật nhạy cảm.
- Review trước khi đưa corpus vào repository hoặc artifact dùng chung.

### 9.3. Mutation-based và generation-based fuzzing

- **Mutation-based:** bắt đầu từ input có sẵn rồi thay đổi byte, trường hoặc cấu trúc.
- **Generation-based:** sinh input mới theo grammar, schema hoặc model.

Mutation hữu ích khi có nhiều input mẫu và parser phức tạp. Generation hữu ích khi cần dữ liệu có cấu trúc và quan hệ nghiệp vụ. Có thể kết hợp hai cách.

### 9.4. Corpus không phải bộ test đầy đủ

Corpus phản ánh những gì đã lưu và những gì fuzzer đã tìm thấy. Nó không chứng minh toàn bộ miền đầu vào đã được bao phủ. Cần kết hợp với phân tích requirement, test case có chủ đích và các chỉ số coverage phù hợp.

## 10. Kiểm thử ngẫu nhiên trong môi trường song song

Test có thể chạy nhiều worker để tăng tốc, nhưng việc dùng random và trạng thái chung cần được kiểm soát.

### 10.1. Tách seed theo worker

Mỗi worker nên có seed hoặc random stream riêng, có thể tạo từ seed gốc và worker ID ổn định. Khi một worker thất bại, báo cáo cần ghi cả seed gốc, seed worker và input thực tế.

### 10.2. Không phụ thuộc thứ tự chạy

Test A không nên thay đổi generator toàn cục khiến test B nhận đầu vào khác. Tránh:

- Global random state.
- Shared mutable fixture.
- Database record dùng chung.
- Cleanup xóa dữ liệu của worker khác.
- Test phụ thuộc test trước đã chạy.

### 10.3. Concurrency là một chiều kiểm thử riêng

Nếu mục tiêu là tìm race condition, cần thiết kế concurrency có chủ đích:

- Xác định số worker và điểm đồng bộ.
- Dùng barrier/latch để tạo tranh chấp có kiểm soát.
- Ghi lại lịch sự kiện hoặc thứ tự quan sát.
- Lưu input, seed và execution trace.
- Có timeout và giới hạn tài nguyên.

Chỉ tăng số lượng random request không bảo đảm tạo ra điều kiện tranh chấp cần thiết.

## 11. Kiểm soát generator và chất lượng dữ liệu

Một generator tốt tạo dữ liệu đa dạng nhưng vẫn có ý nghĩa trong miền đang kiểm tra.

### 11.1. Ràng buộc miền dữ liệu

Ví dụ với đơn hàng:

- Quantity là số nguyên dương.
- Unit price không âm.
- Currency thuộc tập hỗ trợ.
- Customer ID tham chiếu customer tồn tại.
- Tổng tiền phù hợp với các dòng.
- Trạng thái và timestamp tuân theo quy tắc chuyển trạng thái.

Nếu muốn kiểm tra validation, hãy tạo input vi phạm từng ràng buộc một cách có chủ đích. Không để dữ liệu vô tình vi phạm nhiều quy tắc khiến expected không rõ.

### 11.2. Phân bố và trọng số

Generator có thể chọn giá trị đồng đều hoặc theo trọng số. Nếu mọi trạng thái đều có xác suất như nhau nhưng trong nghiệp vụ một số trạng thái rất hiếm, test có thể dành quá nhiều thời gian cho những trường hợp ít rủi ro.

Có thể kết hợp:

- Bộ ví dụ cố định cho nhánh trọng yếu.
- Generator phân bố theo tần suất hoặc rủi ro.
- Tăng trọng số cho giá trị biên.
- Tạo riêng các trạng thái hiếm.

### 11.3. Đảm bảo generator không bỏ qua nhánh

Theo dõi thống kê đầu vào đã sinh:

- Bao nhiêu trường hợp null/rỗng.
- Bao nhiêu giá trị ở mỗi phân vùng.
- Bao nhiêu trạng thái.
- Bao nhiêu quan hệ lặp.
- Bao nhiêu giá trị sát biên.

Thống kê giúp biết generator có thực sự tạo các trường hợp dự kiến hay không. Đừng chỉ dựa vào số lượng iteration.

## 12. Tái lập failure khi generator hoặc ứng dụng thay đổi

Seed có thể gắn với thuật toán cụ thể. Khi nâng cấp thư viện, chuỗi random hoặc cách shrink có thể thay đổi.

### 12.1. Ghi phiên bản

Ghi phiên bản:

- Test framework.
- Property-based/fuzz library.
- Generator và schema.
- Runtime và hệ điều hành khi có ảnh hưởng.
- Application build.

### 12.2. Giữ input làm bằng chứng độc lập

Với lỗi quan trọng, input đã lưu nên có thể phát lại mà không cần generator cũ. Có thể viết một replay harness đọc fixture trực tiếp.

### 12.3. Migration corpus

Khi schema thay đổi:

- Xác định input cũ còn hợp lệ không.
- Viết converter có version nếu cần.
- Giữ bản gốc khi nó là bằng chứng defect.
- Không âm thầm sửa input làm mất điều kiện gây lỗi.
- Chạy replay trước và sau migration để xác minh.

### 12.4. Phân biệt regression với exploratory seed

Seed dùng để khám phá có thể thay đổi theo lịch. Input đã xác nhận defect nên trở thành fixture/regression ổn định. Hai nhóm cần được quản lý riêng để tránh job CI nhanh bị phụ thuộc vào quá trình khám phá dài.

## 13. Bảo mật và quyền riêng tư của failure record

Input gây lỗi có thể chứa dữ liệu nhạy cảm, nhất là khi failure được phát hiện trong môi trường tích hợp hoặc từ dữ liệu người dùng.

### 13.1. Không lưu bí mật trong artifact

Không lưu:

- Password, access token hoặc refresh token.
- API key, private key hoặc secret.
- Số thẻ, mã xác thực thanh toán.
- Thông tin cá nhân không cần thiết.
- Cookie hoặc session identifier thật.

### 13.2. Dùng dữ liệu tổng hợp

Khi có thể, tái tạo failure bằng dữ liệu tổng hợp. Nếu cần giữ cấu trúc của input thật, đánh giá quyền sử dụng, giảm thiểu trường dữ liệu, mask đúng cách và kiểm tra khả năng tái nhận diện theo chính sách.

### 13.3. Kiểm soát truy cập và lưu giữ

- Chỉ nhóm cần điều tra được truy cập artifact.
- Đặt thời hạn lưu.
- Ghi nguồn và mục đích.
- Xóa hoặc thay thế artifact khi hết nhu cầu.
- Không đính kèm toàn bộ input vào issue công khai.

### 13.4. Seed không phải secret nhưng vẫn có thể tiết lộ

Seed PRNG thông thường không phải credential. Tuy nhiên, nếu dữ liệu sinh ra từ seed có thể tái tạo thông tin nhạy cảm hoặc chuỗi token thử, cần quản lý cả seed và generator như một phần của artifact. Không dùng seed kiểm thử để tái tạo token bảo mật production.

## 14. Tích hợp vào CI và quy trình phát triển

Một chiến lược thực tế nên tách test ổn định nhanh khỏi job khám phá mở rộng.

### 14.1. Pipeline gợi ý

~~~mermaid
flowchart TD
    A["Commit"] --> B["Unit và example-based tests"]
    B --> C["Property tests với seed cố định"]
    C --> D["Replay corpus lỗi đã lưu"]
    D --> E["Kết quả CI nhanh"]
    E --> F["Job định kỳ: nhiều seed và fuzz budget"]
    F --> G["Thu nhỏ và lưu failure artifact"]
    G --> H["Tạo regression case sau khi xác nhận"]
~~~

### 14.2. Quy tắc xử lý failure

Khi job phát hiện failure:

1. Dừng hoặc giới hạn generator theo budget.
2. Lưu seed, input gốc, input đã shrink và metadata.
3. Giữ log/trace liên quan.
4. Phân loại crash, assertion failure, timeout hay lỗi môi trường.
5. Tạo replay command hoặc artifact.
6. Không xóa failure chỉ vì retry sau đó PASS.

### 14.3. Quản lý thời gian chạy

- Đặt số iteration cho pipeline nhanh.
- Đặt time budget riêng cho fuzz job.
- Giới hạn kích thước input.
- Chạy job dài theo lịch hoặc trên nhánh phù hợp.
- Giữ corpus đã xác nhận trong regression suite.
- Theo dõi thời gian và tỷ lệ failure theo phiên bản.

### 14.4. Báo cáo đủ thông tin

Một dòng “property test failed” không đủ. Báo cáo cần chỉ ra test ID, seed, input hoặc artifact path, số lần thử, shrink result, commit, runtime và lệnh replay.

## 15. Ví dụ thực hành: tìm lỗi trong tính tổng giỏ hàng

### 15.1. Property cần kiểm tra

Với mọi giỏ hàng hợp lệ, subtotal phải bằng tổng của từng đơn giá nhân số lượng:

~~~text
subtotal(cart) = sum(item.unitPrice * item.quantity)
~~~

### 15.2. Generator

Sinh:

- Từ 1 đến 20 dòng hàng.
- Giá nguyên không âm trong miền được hỗ trợ.
- Số lượng từ 1 đến 50.
- ID sản phẩm có thể trùng nếu nghiệp vụ cho phép nhiều dòng cùng sản phẩm.
- Currency thống nhất trong một giỏ.

### 15.3. Failure giả định

Test tìm được giỏ hàng có hai dòng cùng sản phẩm. Hàm tính tổng vô tình ghi đè dòng trước theo product ID thay vì cộng cả hai dòng.

### 15.4. Shrinking

Từ giỏ 12 dòng, shrinker loại dần các dòng không cần thiết. Failure còn lại:

~~~json
{
  "items": [
    { "productId": "p1", "unitPrice": 10, "quantity": 1 },
    { "productId": "p1", "unitPrice": 10, "quantity": 1 }
  ]
}
~~~

Expected subtotal là 20, nhưng implementation trả 10.

### 15.5. Lưu và replay

Lưu:

- Seed đã tạo giỏ ban đầu.
- Input tối giản ở trên.
- Test ID và phiên bản generator.
- Commit gây lỗi.
- Assertion expected/actual.

Sau khi sửa, thêm regression test cố định cho hai dòng cùng sản phẩm. Có thể giữ property test để tiếp tục sinh nhiều trường hợp khác.

## 16. Anti-patterns khi dùng random và seed

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng random nhưng không ghi seed | Không tái hiện được failure | Ghi seed và input |
| Chỉ lưu seed | Generator đổi làm input khác | Lưu cả input thực tế |
| Dùng global random state | Test phụ thuộc thứ tự và concurrency | Generator riêng theo test/worker |
| Chỉ chạy một seed mãi mãi | Ít khám phá biến thể | Thêm job nhiều seed có kiểm soát |
| Random không có ràng buộc | Dữ liệu vô nghĩa, failure khó phân loại | Sinh theo schema/domain |
| Không có shrinking | Input lỗi quá phức tạp | Dùng shrinker hoặc tối giản có kiểm soát |
| Bỏ qua failure nếu lần sau PASS | Mất bằng chứng flaky/race | Lưu record và điều tra |
| Không ghi phiên bản generator | Không biết khác biệt do thuật toán | Ghi version và cấu hình |
| Dùng PRNG dễ đoán cho token thật | Rủi ro bảo mật | Dùng CSPRNG trong production |
| Lưu input có dữ liệu thật | Rò rỉ thông tin qua artifact | Dùng dữ liệu tổng hợp/masking và kiểm soát truy cập |
| Fuzz không giới hạn | Job treo hoặc cạn tài nguyên | Đặt time, memory và size budget |
| Chỉ giữ corpus mà không review | Corpus phình và trùng lặp | Gắn nhãn, loại trùng và giới hạn |

## 17. Checklist cho test ngẫu nhiên có thể tái lập

### Thiết kế

- [ ] Property hoặc mục tiêu fuzz được viết rõ.
- [ ] Generator phản ánh schema và domain rule.
- [ ] Đã xác định miền hợp lệ và miền lỗi.
- [ ] Có giới hạn iteration, thời gian, kích thước và bộ nhớ.
- [ ] Có chiến lược seed và random stream riêng.

### Khi chạy

- [ ] Ghi seed và test/property ID.
- [ ] Ghi phiên bản generator/framework và application build.
- [ ] Kiểm soát clock, locale, timezone và cấu hình liên quan.
- [ ] Test không chia sẻ random state ngoài ý muốn.
- [ ] Failure được thu nhỏ khi công cụ hỗ trợ.

### Khi có lỗi

- [ ] Lưu input gốc và input đã shrink.
- [ ] Lưu failure message, stack, log/trace và run ID.
- [ ] Có lệnh hoặc harness để replay.
- [ ] Phân biệt assertion failure, crash, timeout và lỗi môi trường.
- [ ] Không bỏ qua failure chỉ vì retry PASS.

### Sau khi xác nhận

- [ ] Tạo regression test ổn định.
- [ ] Lưu corpus entry có nhãn và phiên bản.
- [ ] Không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Có người phụ trách và liên kết defect khi phù hợp.
- [ ] Đặt chính sách lưu giữ và truy cập artifact.

## 18. Bài tập vận dụng

### Bài tập 1 — Thiết kế property

**Tình huống:** Một hàm chuẩn hóa mã sản phẩm loại bỏ khoảng trắng ở hai đầu và chuyển chữ cái thành chữ hoa.

Hãy đề xuất hai property có thể kiểm tra bằng dữ liệu ngẫu nhiên.

**Gợi ý đáp án:**

- Kết quả không chứa khoảng trắng ở đầu/cuối.
- Áp dụng chuẩn hóa hai lần cho kết quả giống một lần (idempotent).
- Với đầu vào chỉ khác chữ hoa/chữ thường và khoảng trắng ngoài, kết quả chuẩn hóa phải giống nhau.

Xác định rõ miền ký tự được hỗ trợ trước khi viết generator.

### Bài tập 2 — Failure không tái hiện

**Tình huống:** Property test thất bại trong CI nhưng chạy lại trên máy cá nhân với cùng seed lại PASS.

Hãy liệt kê metadata cần so sánh.

**Gợi ý đáp án:**

- Phiên bản framework/generator và runtime.
- Commit/build.
- Thứ tự gọi random và seed theo worker.
- Số worker và concurrency.
- Clock, timezone, locale.
- Dữ liệu nền và cấu hình.
- Input thực tế đã gây lỗi.
- Trace hoặc lịch sự kiện nếu có race.

### Bài tập 3 — Chọn thứ cần lưu

**Tình huống:** Fuzzer tìm lỗi parser với một file nhị phân 4 MB. Shrinker tạo được file 37 byte vẫn crash.

Nên lưu những gì?

**Gợi ý đáp án:**

- File gốc 4 MB và file tối giản 37 byte.
- Checksum, kích thước và định dạng.
- Seed, fuzzer version, parser build.
- Crash signature, stack/trace và lệnh replay.
- Nhãn corpus và thời điểm phát hiện.
- Kiểm tra file không chứa dữ liệu nhạy cảm trước khi chia sẻ.

### Bài tập 4 — Chuyển failure thành regression

**Tình huống:** Property test phát hiện gửi cùng webhook hai lần tạo hai refund.

Hãy mô tả regression test cần tạo.

**Gợi ý đáp án:**

- Fixture có một payment đã capture và event refund với event ID xác định.
- Gửi cùng webhook hai lần.
- Expected chỉ có một refund và một chuyển trạng thái hợp lệ.
- Assertion số side effect, trạng thái cuối và audit/event.
- Lưu input/seed gốc nếu nó giúp tái tạo chuỗi khám phá; test regression dùng fixture cố định.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Seed có tác dụng gì?  
**Đáp án:** Khởi tạo PRNG để tạo lại chuỗi dữ liệu trong cùng thuật toán, phiên bản, cấu hình và thứ tự gọi.

**Câu 2.** Vì sao chỉ lưu seed có thể chưa đủ?  
**Đáp án:** Generator hoặc thứ tự gọi có thể thay đổi; cần lưu input thực tế và metadata để replay chính xác.

**Câu 3.** Property-based testing kiểm tra điều gì?  
**Đáp án:** Một thuộc tính tổng quát trên nhiều đầu vào được sinh theo miền và ràng buộc đã xác định.

**Câu 4.** Shrinking là gì?  
**Đáp án:** Quá trình thu nhỏ đầu vào thất bại nhưng vẫn giữ được failure để dễ hiểu và tái hiện.

**Câu 5.** Fuzz testing có thể dùng dữ liệu không hợp lệ không?  
**Đáp án:** Có. Nó thường khám phá parser và ranh giới dữ liệu bằng đầu vào bất thường hoặc sai cấu trúc, trong giới hạn an toàn.

**Câu 6.** Vì sao không nên dùng PRNG dễ đoán để tạo token production?  
**Đáp án:** Kẻ khác có thể dự đoán đầu ra nếu biết hoặc suy ra seed/trạng thái; cần CSPRNG cho giá trị bảo mật.

**Câu 7.** Sau khi xác nhận failure, nên làm gì?  
**Đáp án:** Lưu bằng chứng, tạo replay, sửa nguyên nhân và thêm regression test ổn định.

## Ghi nhớ

Ngẫu nhiên giúp mở rộng phạm vi đầu vào và tìm những tổ hợp chưa được nghĩ tới. Seed cho phép tái tạo chuỗi sinh dữ liệu, nhưng chỉ đáng tin khi đi cùng phiên bản generator, thứ tự gọi, cấu hình, môi trường và trạng thái liên quan. Property-based testing kiểm tra thuộc tính trên nhiều đầu vào; fuzzing khám phá cách hệ thống phản ứng với dữ liệu đa dạng hoặc bất thường.

Khi có failure, hãy lưu input thực tế, seed, input đã shrink, phiên bản công cụ, build và metadata cần thiết. Phát lại bằng seed hoặc input cố định, xác minh nguyên nhân rồi chuyển trường hợp đã xác nhận thành regression test. Quản lý corpus và artifact có giới hạn, không để lộ dữ liệu nhạy cảm và không dùng PRNG dễ đoán cho bí mật production. Một test ngẫu nhiên chỉ thực sự hữu ích khi failure có thể được giải thích, tái hiện và ngăn tái diễn.
