# Giảm mocking quá mức và tránh kiểm tra tương tác không cần thiết

Test có quá nhiều mock thường chạy nhanh nhưng có thể tạo cảm giác an toàn giả. Nếu mọi collaborator đều bị thay bằng mock, test chỉ xác nhận rằng các hàm được gọi theo đúng kịch bản mà người viết đã dựng sẵn. Nó có thể vẫn pass khi các thành phần thật không tương thích, dữ liệu được ánh xạ sai hoặc luồng nghiệp vụ không tạo ra kết quả đúng.

Mocking là công cụ hữu ích để cô lập ranh giới, mô phỏng lỗi và kiểm soát tác vụ bên ngoài. Vấn đề xuất hiện khi test phụ thuộc quá nhiều vào cấu trúc nội bộ: kiểm tra mọi lời gọi hàm, thứ tự gọi không có ý nghĩa nghiệp vụ, số lần gọi implementation detail hoặc mock cả những thành phần đơn giản mà có thể chạy thật. Cải tổ test nên hướng đến kiểm tra kết quả và hành vi có ý nghĩa, đồng thời giữ các tương tác thật ở những ranh giới cần xác minh.

## 1. Mục tiêu của việc giảm mocking

Một test tốt cần trả lời được: khi đầu vào và điều kiện xác định, hệ thống có tạo ra hành vi mà người dùng hoặc thành phần gọi mong đợi hay không? Test cũng cần chỉ ra lỗi ở đâu, dễ bảo trì khi code được refactor và đủ nhanh để chạy thường xuyên.

Giảm mocking quá mức nhằm:

- Kiểm tra logic thực tế giữa các thành phần có liên quan.
- Phát hiện lỗi wiring, serialization, mapping, validation và cấu hình mà mock có thể che khuất.
- Giảm sự phụ thuộc vào tên hàm, thứ tự gọi và cấu trúc class nội bộ.
- Giữ test dễ đọc: arrange điều kiện, act một hành động, assert kết quả quan trọng.
- Dùng test double đúng ranh giới để kiểm soát side effect, thời gian và lỗi khó tái tạo.
- Duy trì tốc độ và isolation mà không làm mất giá trị kiểm tra tích hợp.

Không có mục tiêu xóa toàn bộ mock. Một test gọi dịch vụ thanh toán thật hoặc gửi email thật có thể gây tác động bên ngoài, tốn tiền hoặc khó tái lập. Mock tại ranh giới đó là hợp lý. Điều cần tránh là biến test đơn vị thành mô phỏng lại toàn bộ implementation của chính hệ thống.

## 2. Phân biệt stub, mock, spy và fake

Các thuật ngữ đôi khi được dùng lẫn nhau. Phân biệt theo mục đích sẽ giúp chọn công cụ đúng.

| Loại test double | Mục đích chính | Ví dụ |
|---|---|---|
| Stub | Trả về dữ liệu đã định để điều khiển nhánh xử lý | Repository trả về một user đã biết |
| Mock | Đặt kỳ vọng về lời gọi hoặc side effect cần xảy ra | Payment gateway phải nhận một lệnh charge với số tiền cụ thể |
| Spy | Theo dõi lời gọi trên một hàm hoặc đối tượng, thường vẫn giữ implementation thật | Kiểm tra callback đã được gọi khi sự kiện phát sinh |
| Fake | Implementation đơn giản nhưng hoạt động được, dùng thay thành phần thật trong test | In-memory repository thực hiện lưu và truy vấn |

Một mock thường vừa có thể trả dữ liệu vừa ghi nhận tương tác, nhưng không phải mọi test double đều cần assertion về lời gọi. Nếu mục tiêu chỉ là cung cấp đầu vào cho logic, stub thường đủ. Nếu cần kiểm tra một hành động bên ngoài có thực sự được yêu cầu, mock hoặc spy có thể phù hợp. Nếu cần kiểm tra tương tác giữa nhiều thao tác dữ liệu mà không phụ thuộc hạ tầng thật, fake có thể cho tín hiệu tốt hơn mock từng method.

### Ví dụ stub

```ts
const userRepository = {
  findById: async () => ({ id: 'u-17', active: true }),
};
```

Stub này cung cấp một user cụ thể để test nhánh xử lý. Nếu test chỉ cần biết user có hoạt động hay không, không cần kiểm tra `findById` được gọi đúng một lần trừ khi số lần truy vấn là một yêu cầu quan trọng.

### Ví dụ fake

```ts
type User = { id: string; name: string };

class InMemoryUserRepository {
  private users = new Map<string, User>();

  constructor(initial: User[] = []) {
    for (const user of initial) this.users.set(user.id, { ...user });
  }

  async save(user: User): Promise<void> {
    this.users.set(user.id, { ...user });
  }

  async findById(id: string): Promise<User | undefined> {
    const user = this.users.get(id);
    return user ? { ...user } : undefined;
  }
}
```

Fake repository này thực hiện hành vi lưu và đọc cơ bản. Nó có thể giúp test service qua nhiều thao tác mà không cần mock từng method. Tuy vậy, fake chỉ phù hợp nếu ngữ nghĩa của nó đủ gần với repository thật cho phần đang kiểm tra. Một fake không mô phỏng transaction, uniqueness, collation hoặc concurrency thì không thể thay thế integration test với database cho các đặc tính đó.

## 3. Dấu hiệu mocking quá mức

Hãy xem xét refactor khi có một hoặc nhiều dấu hiệu:

- Test có nhiều dòng `jest.mock`, `vi.mock`, `sinon.stub` hoặc setup mock hơn phần hành động và assertion.
- Hầu hết dependency đều bị mock, kể cả mapper, validator, formatter hoặc class thuần không có side effect.
- Test xác minh hàng loạt lời gọi nội bộ nhưng không kiểm tra kết quả nghiệp vụ.
- Chỉ cần đổi tên method, chuyển class hoặc tách helper là nhiều test thất bại dù hành vi không đổi.
- Mock trả về đúng dữ liệu đã được code production kỳ vọng, nên lỗi mapping hoặc wiring không bao giờ xuất hiện.
- Test phải mô phỏng chuỗi callback hoặc thứ tự gọi dài để phản ánh một implementation cụ thể.
- Mock object có quá nhiều method không liên quan đến kịch bản.
- Test pass nhưng lỗi chỉ xuất hiện khi chạy với database, HTTP client hoặc serializer thật.
- Mỗi test cần nhiều setup để mô phỏng trạng thái nội bộ mà người dùng không thể quan sát.

Một chỉ báo mạnh là test thất bại sau refactor nội bộ dù input/output và hành vi quan sát được không thay đổi. Khi đó, assertion có thể đang khóa chặt implementation detail. Ngược lại, nếu thay đổi làm sai side effect quan trọng hoặc hợp đồng giữa các thành phần, test tương tác thất bại có thể đang bảo vệ đúng hành vi.

## 4. Phân biệt kiểm tra trạng thái, kết quả và tương tác

Có ba kiểu assertion thường gặp:

- **State assertion:** kiểm tra trạng thái sau hành động, ví dụ bản ghi được lưu với giá trị đúng.
- **Output assertion:** kiểm tra giá trị trả về hoặc phản hồi quan sát được, ví dụ API trả `201` và resource mới.
- **Interaction assertion:** kiểm tra một lời gọi hoặc side effect, ví dụ gateway nhận yêu cầu charge đúng số tiền.

Ưu tiên kiểm tra state/output khi chúng thể hiện trực tiếp yêu cầu. Dùng interaction assertion khi chính tương tác là hành vi cần bảo vệ hoặc kết quả không thể quan sát một cách đáng tin cậy ở đầu ra khác.

| Câu hỏi của test | Assertion phù hợp |
|---|---|
| Người dùng có nhận được hồ sơ đã cập nhật không? | State/output |
| Hệ thống có gửi email xác nhận đến đúng địa chỉ không? | Có thể kiểm tra message được enqueue hoặc mail adapter nhận lệnh |
| Hàm nội bộ `normalizeName` được gọi đúng một lần không? | Thường không cần, trừ khi số lần gọi ảnh hưởng hành vi hoặc tài nguyên |
| Hệ thống có charge đúng số tiền qua payment provider không? | Interaction tại ranh giới payment, kết hợp kiểm tra kết quả nghiệp vụ |
| Cache có được invalidated khi dữ liệu thay đổi không? | Có thể kiểm tra trạng thái cache hoặc hành vi đọc sau cập nhật; kiểm tra lời gọi invalidation chỉ khi đó là hợp đồng cần bảo vệ |

Không nên dùng interaction assertion chỉ vì mock framework làm việc đó dễ dàng. Hãy hỏi liệu người dùng, caller hoặc thành phần bên ngoài có thể quan sát khác biệt nếu tương tác này xảy ra sai hay không.

## 5. Ví dụ: test phụ thuộc implementation detail

Giả sử một service đổi tên hồ sơ bằng cách đọc user, chuẩn hóa tên, lưu repository và ghi audit event.

Test quá phụ thuộc tương tác có thể như sau:

```ts
it('updates a profile', async () => {
  const repository = {
    findById: jest.fn().mockResolvedValue({ id: 'u-17', name: 'Old' }),
    save: jest.fn().mockResolvedValue(undefined),
  };
  const normalizer = {
    normalize: jest.fn().mockReturnValue('Lan Nguyen'),
  };
  const audit = { record: jest.fn() };
  const service = new ProfileService(repository, normalizer, audit);

  await service.rename('u-17', '  Lan Nguyen  ');

  expect(repository.findById).toHaveBeenCalledTimes(1);
  expect(normalizer.normalize).toHaveBeenCalledWith('  Lan Nguyen  ');
  expect(repository.save).toHaveBeenCalledTimes(1);
  expect(audit.record).toHaveBeenCalledWith({
    type: 'profile.renamed',
    userId: 'u-17',
  });
});
```

Test này xác minh một chuỗi lời gọi cụ thể nhưng không xác nhận user thực sự được lưu với tên đúng. `repository.save` được gọi một lần vẫn có thể nhận object sai; fake normalizer luôn trả chuỗi đúng nên test không kiểm tra logic chuẩn hóa. Việc service đổi sang một repository method khác hoặc ghi audit qua event publisher cũng có thể làm test fail dù hành vi bên ngoài vẫn đúng.

## 6. Refactor sang kiểm tra kết quả nghiệp vụ

Nếu mục tiêu là kiểm tra logic rename, dùng fake repository có thể lưu trạng thái thật trong bộ nhớ, và dùng normalizer thật nếu nó là logic thuần.

```ts
it('stores the normalized profile name', async () => {
  const repository = new InMemoryUserRepository([
    { id: 'u-17', name: 'Old' },
  ]);
  const audit = { record: () => undefined };
  const service = new ProfileService(
    repository,
    new NameNormalizer(),
    audit,
  );

  await service.rename('u-17', '  Lan Nguyen  ');

  await expect(repository.findById('u-17')).resolves.toEqual({
    id: 'u-17',
    name: 'Lan Nguyen',
  });
});
```

Test mới kiểm tra kết quả quan trọng: tên đã được chuẩn hóa và lưu. Nó không phụ thuộc service gọi một method repository cụ thể bao nhiêu lần. Audit được thay bằng một no-op adapter vì ví dụ chỉ tập trung vào trạng thái hồ sơ; nếu audit event là yêu cầu quan trọng, hãy viết test riêng xác minh event được phát đúng hoặc tích hợp với event adapter.

Nếu `NameNormalizer` chỉ là một hàm thuần, có thể test nó riêng với các trường hợp Unicode, khoảng trắng và input không hợp lệ. Không cần mock một logic đơn giản chỉ để kiểm tra service gọi nó.

## 7. Khi nào nên kiểm tra tương tác?

Interaction assertion có giá trị khi lời gọi hoặc side effect là một phần của hợp đồng. Một số trường hợp tiêu biểu:

- Gửi lệnh charge, refund hoặc void tới payment provider.
- Phát message, event hoặc job cần được xử lý bởi hệ thống khác.
- Gửi email, SMS hoặc notification theo điều kiện nghiệp vụ.
- Ghi audit event hoặc security event bắt buộc.
- Gọi API bên ngoài với method, endpoint hoặc idempotency key đúng.
- Không gọi một dependency khi validation thất bại hoặc quyền bị từ chối.
- Giới hạn số lần gọi để tránh gửi tiền, tạo đơn hoặc gửi thông báo trùng.
- Đảm bảo side effect xảy ra sau khi dữ liệu được commit, nếu thứ tự đó là yêu cầu.

Ngay cả trong các trường hợp này, nên kiểm tra phần tương tác tối thiểu cần thiết. Không xác minh thứ tự mọi method nội bộ nếu hợp đồng chỉ yêu cầu một message được phát với payload đúng.

### Ví dụ: payment gateway là ranh giới bên ngoài

```ts
it('requests one charge for the order total', async () => {
  const paymentGateway = {
    charge: jest.fn().mockResolvedValue({ id: 'ch-91', status: 'accepted' }),
  };
  const service = new CheckoutService(paymentGateway);

  const result = await service.pay({
    orderId: 'order-42',
    amount: 259000,
    currency: 'VND',
  });

  expect(paymentGateway.charge).toHaveBeenCalledWith({
    orderId: 'order-42',
    amount: 259000,
    currency: 'VND',
  });
  expect(result.status).toBe('payment_pending');
});
```

Payment gateway được mock vì test không nên tạo giao dịch thật. Lời gọi charge là side effect cần kiểm tra. Kết quả service cũng được xác minh để tránh trường hợp request được gửi đúng nhưng trạng thái nghiệp vụ trả về sai.

Nên có test bổ sung cho gateway adapter thật với HTTP mock server hoặc contract test để xác minh URL, header, serialization, status mapping và idempotency key. Mock ở service unit test không thể chứng minh HTTP request thực tế tương thích với provider.

## 8. Mock tại ranh giới, giữ logic nội bộ chạy thật

Một quy tắc thực tế là mock những gì nằm ngoài quyền kiểm soát của test hoặc có side effect khó tái lập; giữ các thành phần logic thuần và cộng tác nội bộ chạy thật khi chi phí hợp lý.

Thường phù hợp để mock hoặc fake:

- HTTP client tới dịch vụ bên thứ ba.
- Email/SMS/payment provider.
- Clock khi logic phụ thuộc thời gian.
- Random source khi cần tái lập dữ liệu.
- Queue publisher hoặc object storage tại ranh giới.
- Một dependency chậm hoặc không ổn định khi test đang tập trung vào logic caller.

Thường nên giữ thật trong unit/component test nếu nhẹ và xác định:

- Validator, mapper, formatter và thuật toán thuần.
- Domain object, value object và quy tắc nghiệp vụ.
- Logic điều phối nội bộ không có side effect.
- Serialization nội bộ nếu cần kiểm tra format thực.
- Fake repository có hành vi đủ phù hợp với phần test.

Với database, lựa chọn phụ thuộc mục tiêu. In-memory fake nhanh nhưng không kiểm tra SQL, constraint, transaction hoặc isolation. Test tích hợp với database thật hoặc container dùng riêng phù hợp khi các đặc tính đó quan trọng. Không giả định một fake đơn giản có thể thay thế mọi loại integration test.

## 9. Dùng fake repository thay vì mock từng method

Khi service thao tác qua nhiều bước đọc/ghi, mock từng method có thể buộc test mô phỏng chính xác thứ tự và giá trị trả về. Fake repository cho phép test tương tác với trạng thái dữ liệu theo cách tự nhiên hơn.

Ví dụ:

```ts
class InMemoryOrderRepository {
  private orders = new Map<string, Order>();

  constructor(initial: Order[] = []) {
    for (const order of initial) this.orders.set(order.id, structuredClone(order));
  }

  async findById(id: string): Promise<Order | undefined> {
    const order = this.orders.get(id);
    return order ? structuredClone(order) : undefined;
  }

  async save(order: Order): Promise<void> {
    this.orders.set(order.id, structuredClone(order));
  }
}
```

Fake này có hành vi lưu/đọc và sao chép object để test không vô tình sửa trạng thái bên trong qua reference. Nó không đảm bảo giống database về transaction, constraint, query, collation hoặc concurrency. Hãy giữ một tập integration test để xác nhận implementation repository thật đáp ứng cùng contract.

Nếu nhiều fake được dùng trong nhiều test suite, có thể tạo contract test dùng chung để chạy trên fake và implementation thật. Như vậy, sự khác biệt giữa hai implementation được phát hiện sớm hơn.

## 10. Tránh mock quá sâu qua nhiều tầng

Mock quá sâu xảy ra khi test một service nhưng thay thế cả repository, mapper, domain service, event bus và helper nội bộ. Test sau đó chỉ kiểm tra một kịch bản đã được định sẵn; nó không xác minh các thành phần kết hợp đúng.

Một cách cải thiện:

1. Xác định hành vi public mà test cần bảo vệ.
2. Giữ thật các thành phần thuần và rẻ.
3. Chọn một hoặc vài ranh giới có side effect để thay bằng fake/mock.
4. Kiểm tra kết quả qua public API hoặc state của fake.
5. Viết integration/contract test riêng cho ranh giới quan trọng.

Không cần mock một class chỉ vì nó được inject qua constructor. Dependency injection giúp thay thế dependency, nhưng không bắt buộc test phải thay tất cả dependency bằng mock.

## 11. Tránh kiểm tra thứ tự lời gọi không có ý nghĩa

Assertion về thứ tự có thể làm test mong manh. Nếu hai hoạt động độc lập và thứ tự không ảnh hưởng kết quả, test không nên bắt buộc chúng xảy ra theo một trình tự cụ thể.

Ví dụ assertion mong manh:

```ts
expect(mockFn.mock.invocationCallOrder[0])
  .toBeLessThan(mockFn.mock.invocationCallOrder[1]);
```

Chỉ giữ assertion thứ tự khi thứ tự là yêu cầu: ghi dữ liệu trước khi phát event, xác thực quyền trước khi gọi payment provider, hoặc commit trước khi phát message nếu hệ thống đảm bảo điều đó. Trong trường hợp đó, nên kiểm tra tại ranh giới quan sát được và bổ sung integration test cho transaction/outbox nếu cần.

Nếu chỉ quan tâm cả hai hành động đều xảy ra, kiểm tra từng lời gọi độc lập hoặc kiểm tra trạng thái cuối. Không khóa test vào thứ tự triển khai nội bộ mà không có lý do nghiệp vụ.

## 12. Tránh kiểm tra số lần gọi nếu không phải yêu cầu

`toHaveBeenCalledTimes(1)` có thể phát hiện request trùng hoặc side effect lặp, nhưng cũng có thể làm test mong manh khi implementation thêm cache, retry nội bộ hoặc tách bước xử lý.

Giữ assertion số lần gọi khi:

- Gọi hai lần có thể tạo hai giao dịch, hai đơn hàng hoặc hai thông báo.
- API có quota hoặc chi phí và số lần gọi là yêu cầu.
- Hệ thống phải bảo đảm idempotency hoặc không phát event trùng.
- Việc truy vấn lặp gây vấn đề hiệu năng đã được xác định.

Không nhất thiết giữ khi:

- Số lần gọi helper thuần không thể quan sát bên ngoài.
- Cache có thể làm số lần truy vấn thay đổi nhưng kết quả nghiệp vụ không đổi.
- Refactor gộp hoặc tách hàm nhưng không thay đổi contract.

Khi kiểm tra số lần gọi, hãy đặt assertion ở ranh giới có ý nghĩa và mô tả lý do trong test. Ví dụ “không charge hai lần cho cùng idempotency key” có giá trị hơn “method `loadConfig` phải được gọi đúng một lần”.

## 13. Dùng spy một cách có chủ đích

Spy hữu ích khi muốn theo dõi một hành vi nhưng vẫn chạy implementation thật. Tuy nhiên, spy có thể trở thành mock nếu thay implementation hoặc ép giá trị trả về. Trước khi dùng, xác định test cần quan sát lời gọi hay thay đổi hành vi.

Ví dụ theo dõi telemetry:

```ts
const publishSpy = jest.spyOn(eventBus, 'publish');

await service.renameProfile('u-17', 'Lan');

expect(publishSpy).toHaveBeenCalledWith(
  expect.objectContaining({ type: 'profile.renamed' }),
);

publishSpy.mockRestore();
```

Nếu `publish` gửi message thật tới broker, spy có thể vẫn gây side effect. Trong trường hợp đó, inject một fake event bus hoặc adapter test thay thế sẽ an toàn hơn. Luôn restore spy sau test bằng `mockRestore()` hoặc cơ chế teardown của framework để không ảnh hưởng test tiếp theo.

## 14. Kiểm soát mock trong Jest

Mock state có thể rò rỉ giữa test nếu không được reset đúng cách. Phân biệt các thao tác:

- `jest.clearAllMocks()` xóa lịch sử gọi và kết quả nhưng giữ implementation mock.
- `jest.resetAllMocks()` xóa lịch sử và reset implementation mock về trạng thái mặc định.
- `jest.restoreAllMocks()` khôi phục implementation gốc cho spy được tạo bằng `jest.spyOn` và các property được thay thế theo API hỗ trợ.

Chọn thao tác theo nhu cầu. Nếu dùng `clearMocks: true` trong cấu hình, implementation của mock vẫn còn. Nếu mỗi test cần implementation khác nhau, reset hoặc cấu hình mock riêng trong từng test. Không giả định `clearAllMocks` tự khôi phục hàm thật.

Ví dụ:

```ts
afterEach(() => {
  jest.restoreAllMocks();
  jest.clearAllMocks();
});
```

Đoạn trên chỉ là mẫu. `restoreAllMocks` xử lý spy/replaced properties được Jest quản lý; mock module được tạo bằng `jest.mock()` không tự trở lại module thật chỉ vì gọi `restoreAllMocks`. Với module mock, cần quản lý `jest.resetModules()`, `jest.unmock()` hoặc cấu hình riêng tùy kiến trúc và phiên bản Jest. Không gọi reset module bừa bãi vì có thể tạo nhiều instance singleton và thay đổi hành vi test.

## 15. Tách unit test, integration test và contract test

Giảm mocking trong unit test không có nghĩa biến mọi test thành integration test. Hãy phân bổ kiểm tra theo tầng:

| Tầng | Thành phần chạy thật | Thành phần thường thay thế | Điều cần xác minh |
|---|---|---|---|
| Unit | Logic thuần, domain service, validator | Clock, random, gateway ngoài | Quy tắc nghiệp vụ và nhánh xử lý |
| Component/service | Nhiều collaborator nội bộ, fake repository | Dịch vụ ngoài, broker thật | Hành vi của service qua public API và state |
| Integration | Database, HTTP server, queue hoặc adapter cần kiểm tra | Chỉ dependency ngoài phạm vi hoặc sandbox | Wiring, schema, transaction, serialization, contract |
| Contract | Consumer/provider contract hoặc schema | Provider có thể được đại diện bằng contract verifier | Tương thích giữa hai phía |
| End-to-end | Luồng người dùng và các thành phần tích hợp trọng yếu | Một số hệ thống ngoài được sandbox | Hành vi xuyên hệ thống theo kịch bản thực |

Mỗi tầng nên có phạm vi rõ. Unit test không cần khởi động toàn bộ hệ thống; integration test không nên mock chính adapter đang cần kiểm tra; end-to-end test không cần xác minh từng method nội bộ.

## 16. Ví dụ: kiểm tra API adapter thay vì mock HTTP client ở mọi tầng

Ở unit test service, có thể mock interface của gateway để kiểm soát phản hồi. Nhưng cần có test riêng cho adapter để xác minh request thật được serialize và ánh xạ đúng.

Ví dụ test adapter với mock server:

```ts
it('sends the expected payment request', async () => {
  const server = createTestHttpServer((request) => {
    expect(request.method).toBe('POST');
    expect(request.url).toBe('/charges');
    expect(request.headers['idempotency-key']).toBe('order-42');
    return { status: 202, body: { id: 'ch-91', state: 'accepted' } };
  });

  const gateway = new HttpPaymentGateway(server.baseUrl);
  const result = await gateway.charge({
    orderId: 'order-42',
    amount: 259000,
    currency: 'VND',
  });

  expect(result).toEqual({ id: 'ch-91', status: 'accepted' });
});
```

`createTestHttpServer` là helper giả định cho ví dụ, không phải API có sẵn của Node hoặc Jest. Có thể thay bằng MSW, Nock, WireMock hoặc HTTP server test của dự án. Điểm chính là adapter thực hiện request/serialization thật qua một server kiểm soát được, thay vì mock method `httpClient.post` và chỉ xác minh nó được gọi.

## 17. Refactor test hiện có theo từng bước

Không cần viết lại toàn bộ suite cùng lúc. Chọn một test có setup mock lớn hoặc thường xuyên fail khi refactor và tiến hành:

1. Đọc test và mô tả hành vi mà nó thực sự cần bảo vệ.
2. Liệt kê mock, stub, spy và fake; ghi rõ mục đích của từng cái.
3. Đánh dấu mock nào chỉ cung cấp dữ liệu, mock nào mô phỏng side effect và mock nào khóa implementation detail.
4. Xác định output/state có thể kiểm tra trực tiếp.
5. Giữ mock ở ranh giới ngoài; thay mock nội bộ bằng implementation thật hoặc fake phù hợp.
6. Viết assertion trên kết quả nghiệp vụ.
7. Giữ interaction assertion cho side effect có ý nghĩa, loại bỏ assertion gọi hàm không cần thiết.
8. Chạy test trước và sau refactor; xác nhận cùng hành vi được bảo vệ.
9. Chạy integration/contract test liên quan để phát hiện khoảng trống do mock cũ che khuất.
10. Theo dõi độ ổn định, thời gian chạy và khả năng bảo trì sau khi merge.

Nếu refactor test làm lộ lỗi sản phẩm thật, không sửa assertion để test xanh. Tạo defect hoặc cập nhật implementation theo hành vi mong đợi. Nếu test mới không thể kiểm tra một thuộc tính vì fake quá đơn giản, bổ sung integration test thay vì làm fake ngày càng phức tạp và sai lệch.

## 18. Tiêu chí chọn mock hay implementation thật

Trước khi mock một dependency, đặt các câu hỏi:

1. Dependency có side effect bên ngoài như thanh toán, email, network hoặc ghi dữ liệu dùng chung không?
2. Dependency có chậm, không ổn định hoặc khó tái lập trong test này không?
3. Test có đang kiểm tra chính dependency/adapter đó không? Nếu có, mock nó sẽ làm mất mục tiêu.
4. Có thể dùng fake nhỏ với semantics đủ phù hợp không?
5. Nếu implementation thật chạy, chi phí thời gian và setup có hợp lý không?
6. Mock có buộc test biết quá nhiều về thứ tự hoặc số lần gọi nội bộ không?
7. Có tầng test khác kiểm tra hợp đồng thật giữa các thành phần không?

Quyết định nên dựa trên ranh giới và mục tiêu test, không theo quy tắc tuyệt đối như “mock mọi dependency” hoặc “không bao giờ mock”.

## 19. Những sai lầm cần tránh

- Mock mọi class được inject chỉ vì constructor có dependency.
- Mock mapper/validator thuần rồi khẳng định mapping/validation hoạt động đúng.
- Chỉ kiểm tra `toHaveBeenCalled()` mà không kiểm tra kết quả nghiệp vụ.
- Kiểm tra thứ tự lời gọi dù thứ tự không ảnh hưởng contract.
- Kiểm tra số lần gọi helper nội bộ mà không có yêu cầu hiệu năng hoặc side effect.
- Dùng fake repository để thay integration test về transaction hoặc constraint.
- Spy lên method gây side effect thật mà quên thay thế hoặc cleanup.
- Dùng `clearAllMocks` với kỳ vọng implementation mock sẽ được khôi phục.
- Mock adapter HTTP trong chính test cần xác minh serialization và request contract.
- Xóa mọi interaction assertion kể cả những tương tác quan trọng như charge, audit hoặc publish event.
- Refactor test và implementation cùng lúc mà không có baseline, khiến khó biết thay đổi nào làm test pass.

## 20. Checklist review test

- [ ] Test mô tả một hành vi hoặc hợp đồng rõ ràng.
- [ ] Mock có mục đích cụ thể và được đặt tại ranh giới phù hợp.
- [ ] Logic thuần và collaborator nội bộ nhẹ được chạy thật khi hợp lý.
- [ ] Assertion ưu tiên output/state có ý nghĩa.
- [ ] Interaction assertion chỉ giữ cho side effect hoặc contract cần bảo vệ.
- [ ] Không kiểm tra thứ tự hoặc số lần gọi implementation detail nếu không cần.
- [ ] Fake có semantics đủ phù hợp và không thay thế nhầm integration test.
- [ ] Spy/mock được restore/reset đúng phạm vi, không rò rỉ sang test khác.
- [ ] Có integration/contract test cho adapter và dependency quan trọng.
- [ ] Test vẫn phát hiện được lỗi mapping, wiring, serialization và validation liên quan.
- [ ] Test dễ đọc, setup gọn và thông báo failure chỉ rõ điều kiện sai.
- [ ] Thời gian chạy và độ ổn định không suy giảm sau refactor.

Giảm mocking quá mức và tránh kiểm tra tương tác không cần thiết giúp test bền vững trước refactor mà vẫn bảo vệ những side effect thực sự quan trọng. Khi dùng stub để điều khiển đầu vào, fake để mô phỏng trạng thái, mock tại ranh giới bên ngoài và assertion trên hành vi quan sát được, bộ kiểm thử sẽ phản ánh tốt hơn cách hệ thống hoạt động thay vì chỉ phản ánh cách code hiện tại được viết.
