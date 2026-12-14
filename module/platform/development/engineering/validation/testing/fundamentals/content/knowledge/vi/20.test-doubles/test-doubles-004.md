# Fake: cách triển khai đơn giản phục vụ kiểm thử

> **Chương:** Thành phần thay thế  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Fake là gì?

Một dịch vụ đặt vé cần lưu thông tin ghế và lượt giữ chỗ. Khi kiểm thử logic đặt ghế, nhóm có thể khởi động database thật cho mọi test. Cách này phản ánh môi trường gần thực tế, nhưng làm test chậm hơn, phụ thuộc cấu hình database, dễ tranh chấp dữ liệu và khó dựng các trạng thái hiếm.

Một lựa chọn khác là dùng một triển khai lưu dữ liệu trong bộ nhớ, vẫn thực hiện các thao tác tìm ghế, tạo lượt giữ, kiểm tra thời hạn và ngăn giữ trùng theo một hợp đồng đơn giản. Triển khai này hoạt động thật trong phạm vi được thiết kế, nhưng không có đầy đủ đặc tính của database sản xuất.

Đó là **Fake**: một thành phần thay thế có hành vi hoạt động được, thường đơn giản hóa so với thành phần thật, dùng để hỗ trợ kiểm thử. Fake có thể lưu trạng thái, xử lý thao tác và thực hiện một phần quy tắc của hợp đồng. Ví dụ phổ biến là repository lưu trong bộ nhớ, fake message queue, fake file store hoặc fake payment ledger dành cho môi trường test.

Fake thuộc nhóm **test doubles** — các thành phần thay thế được dùng để tách test khỏi dependency thật. Mục đích là kiểm soát điều kiện kiểm thử, giảm chi phí setup và làm kết quả dễ lặp lại.

Fake không đồng nghĩa với dữ liệu giả. Dữ liệu giả là giá trị test như khách H1 hoặc ghế A12; Fake là một triển khai phần mềm thay thế mà test tương tác.

### Mục tiêu học tập

Sau bài này, người học có thể:
- Giải thích Fake và phân biệt nó với Stub, Mock, Spy và Dummy.
- Nhận diện khi nào cần một triển khai thay thế có trạng thái thay vì dependency thật.
- Thiết kế Fake dựa trên interface/contract mà ứng dụng sử dụng.
- Xây dựng Fake repository hoặc dịch vụ trong bộ nhớ có hành vi đơn giản, xác định.
- Quản lý state, setup, reset, cleanup và tính độc lập giữa test.
- Đánh giá mức độ trung thực (fidelity) và giới hạn của Fake.
- Dùng contract test và integration test để phát hiện khác biệt giữa Fake và implementation thật.
- Tránh các Fake quá đơn giản, sao chép lỗi hoặc che khuất defect của hệ thống.

## 2. Fake giải quyết vấn đề gì?

Một dependency thật có thể mang theo chi phí hoặc tác động không cần thiết cho mục tiêu test hiện tại.

| Dependency thật | Khó khăn khi dùng trực tiếp trong mọi test | Fake có thể giúp gì? |
|---|---|---|
| Database | Cần khởi động, migrate, seed và cleanup; dữ liệu có thể tranh chấp. | Lưu record trong bộ nhớ, tạo trạng thái nhanh và reset dễ. |
| Message broker | Cần broker, queue/topic, consumer và xử lý bất đồng bộ. | Mô phỏng hàng đợi có thể enqueue/dequeue và quan sát message. |
| File storage | Cần quyền, bucket, mạng và dọn file. | Lưu nội dung trong bộ nhớ hoặc thư mục tạm do test sở hữu. |
| Payment provider | Gọi dịch vụ ngoài có độ trễ, quota và side effect tài chính. | Duy trì ledger test, trạng thái thanh toán giả lập và idempotency trong phạm vi cần thiết. |
| Clock/system time | Thời gian thật khiến test chậm hoặc không ổn định. | Đồng hồ điều khiển được để tiến/lùi thời gian theo kịch bản. |

Fake thường hữu ích khi test cần tương tác với một dependency có hành vi và trạng thái, nhưng không cần mọi đặc tính hạ tầng thật.

### 2.1. Những lợi ích chính

- **Tốc độ:** không cần khởi động hệ thống ngoài cho mỗi test.
- **Tính xác định:** có thể tạo dữ liệu và trạng thái ban đầu rõ ràng.
- **Khả năng tái hiện:** dựng lại tình huống lỗi hoặc trạng thái hiếm.
- **Cô lập:** giảm ảnh hưởng từ mạng, dịch vụ ngoài và dữ liệu dùng chung.
- **Chi phí:** chạy được trong unit/component test hoặc pipeline nhẹ.
- **Quan sát:** có thể đọc trạng thái nội bộ của Fake để xác minh side effect phù hợp với test.

Tuy vậy, các lợi ích chỉ có giá trị khi Fake mô phỏng đúng phần contract cần thiết và được kiểm soát. Một Fake sai semantics có thể làm test pass giả.

## 3. Fake thuộc nhóm test doubles

Test double là tên chung cho các đối tượng thay thế dependency trong kiểm thử. Những loại thường gặp có mục đích khác nhau.

| Loại | Vai trò chính | Ví dụ |
|---|---|---|
| **Dummy** | Được truyền vào để thỏa tham số nhưng không được sử dụng. | Một context rỗng trong lời gọi không dùng tới context đó. |
| **Stub** | Trả về câu trả lời được cấu hình sẵn để kiểm soát đầu vào của test. | Payment stub luôn trả kết quả APPROVED. |
| **Fake** | Triển khai hành vi hoạt động được nhưng đơn giản hóa. | Repository lưu trong Map, hỗ trợ thêm, tìm và cập nhật record. |
| **Mock** | Cho phép thiết lập và xác minh kỳ vọng về tương tác/lời gọi. | Xác nhận service gọi payment gateway đúng một lần với amount cụ thể. |
| **Spy** | Ghi nhận lời gọi/tham số trong khi có thể chuyển tiếp hành vi thật hoặc hành vi được bọc. | Ghi số lần gửi email trong khi dùng một sender thay thế. |

Các thuật ngữ đôi khi được dùng hơi khác giữa framework và cộng đồng. Điều quan trọng là hiểu vai trò của thành phần trong test, không chỉ dựa vào tên class hoặc thư viện.

### 3.1. Fake khác Stub như thế nào?

Stub thường trả kết quả đã định trước. Fake có thể xử lý thao tác và thay đổi state dựa trên lời gọi.

Ví dụ:
- Stub repository: khi gọi findById("O-1"), luôn trả một order cố định.
- Fake repository: khi gọi save(order), lưu order; khi gọi findById("O-1"), trả order đã lưu; khi gọi delete, xóa record tương ứng.

Nếu một object vừa lưu state vừa có một vài response được cấu hình, nó có thể mang đặc tính của cả Fake và Stub. Hãy mô tả mục đích chính và semantics cần kiểm tra.

### 3.2. Fake không nhất thiết phải mô phỏng toàn bộ hệ thống thật

Một Fake repository có thể chỉ hỗ trợ các thao tác mà application port yêu cầu trong phạm vi test. Nó không cần triển khai đầy đủ query planner, transaction isolation, index, replication hoặc backup như database thật.

Nhưng những khác biệt này phải được hiểu rõ. Nếu test phụ thuộc vào transaction hoặc concurrency của database, Fake trong bộ nhớ không thể tự chứng minh các đặc tính đó.

## 4. Khi nào nên chọn Fake?

Hãy chọn Fake khi test cần một dependency có hành vi thực thi được và trạng thái có thể điều khiển, trong khi dependency thật quá tốn kém hoặc không phù hợp với phạm vi test.

### 4.1. Các tình huống phù hợp

- Test domain/application service cần lưu và truy vấn dữ liệu.
- Test xử lý workflow có queue/message nhưng không cần broker thật.
- Test đọc/ghi file cần kiểm soát nội dung và lỗi.
- Test logic retry/idempotency trên một ledger giả lập.
- Test thời gian hết hạn, lịch hoặc timeout bằng clock có thể điều khiển.
- Test cần dựng nhiều trạng thái dữ liệu mà tạo trên hệ thống thật rất khó.
- Test chạy thường xuyên trong CI cần nhanh và độc lập.

### 4.2. Khi nào không nên chỉ dựa vào Fake?

Không nên chỉ dùng Fake nếu mục tiêu là kiểm tra:
- SQL, transaction, locking, isolation hoặc constraint của database thật.
- Tương thích schema hoặc migration.
- Network protocol, TLS, DNS, timeout hoặc retry ở tầng transport thật.
- Contract và hành vi của nhà cung cấp bên ngoài.
- Hiệu năng, throughput, giới hạn tài nguyên hoặc khả năng mở rộng của dependency thật.
- Cơ chế bảo mật, quyền truy cập hoặc cấu hình hạ tầng thật.
- Race condition phụ thuộc nhiều process/node hoặc phân tán.

Có thể dùng Fake để kiểm tra phần logic nhanh, rồi bổ sung integration/contract/performance test ở ranh giới cần bằng chứng thật.

## 5. Thiết kế Fake dựa trên interface hoặc contract

Một Fake hữu ích không nên được viết tùy tiện rồi để application phụ thuộc trực tiếp vào class test. Nên xác định một ranh giới mà cả implementation thật và Fake cùng đáp ứng.

Ví dụ application cần thao tác lưu và tìm lượt giữ ghế. Có thể định nghĩa một port:

~~~typescript
type SeatHold = {
  id: string;
  showId: string;
  seatId: string;
  customerId: string;
  expiresAt: number;
};

interface SeatHoldRepository {
  findActive(showId: string, seatId: string, now: number): Promise<SeatHold | undefined>;
  createIfNoActiveHold(hold: SeatHold, now: number): Promise<boolean>;
  findById(id: string): Promise<SeatHold | undefined>;
}
~~~

Implementation thật có thể dùng database transaction và unique constraint. Fake có thể dùng Map trong bộ nhớ. Application service chỉ phụ thuộc interface.

### 5.1. Vì sao interface quan trọng?

- Application không cần biết dependency là database hay Fake.
- Test có thể thay implementation mà không sửa logic nghiệp vụ.
- Contract có thể được kiểm tra trên nhiều implementation.
- Fake không cần lộ chi tiết nội bộ cho application.
- Khi thay database hoặc provider, phạm vi ảnh hưởng rõ hơn.

Không nhất thiết phải tạo interface cho mọi class nhỏ. Tạo abstraction khi có ranh giới dependency có ý nghĩa, nhiều implementation hoặc nhu cầu kiểm thử/thay thế thực tế. Abstraction không có mục tiêu rõ có thể làm code phức tạp thêm.

### 5.2. Hợp đồng phải định nghĩa semantics

Interface chỉ mô tả chữ ký hàm là chưa đủ. Cần xác định:
- findActive trả về gì nếu không có record?
- Thời điểm expiresAt bằng now được xem là còn hiệu lực hay đã hết hạn?
- createIfNoActiveHold có đảm bảo không tạo hai hold còn hiệu lực cho cùng ghế không?
- Khi ID trùng, hành vi là từ chối hay cập nhật?
- Có trả bản sao hay tham chiếu tới object nội bộ?
- Lỗi được trả qua exception, result type hay response?

Fake phải tuân theo semantics đã thống nhất. Nếu mỗi implementation hiểu một kiểu, test dùng Fake sẽ không bảo đảm ứng dụng chạy giống với dependency thật.

## 6. Ví dụ: Fake repository lưu trong bộ nhớ

Một Fake repository có thể dùng Map để lưu các lượt giữ. Ví dụ sau minh họa hành vi đơn giản: tìm hold còn hiệu lực và tạo hold nếu chưa có hold còn hiệu lực cho cùng ghế.

~~~typescript
type Hold = {
  id: string;
  showId: string;
  seatId: string;
  customerId: string;
  expiresAt: number;
};

interface HoldRepository {
  findActive(showId: string, seatId: string, now: number): Promise<Hold | undefined>;
  createIfNoActiveHold(hold: Hold, now: number): Promise<boolean>;
  findById(id: string): Promise<Hold | undefined>;
}

class InMemoryFakeHoldRepository implements HoldRepository {
  private holds = new Map<string, Hold>();

  private findActiveValue(
    showId: string,
    seatId: string,
    now: number
  ): Hold | undefined {
    for (const hold of this.holds.values()) {
      const sameSeat =
        hold.showId === showId && hold.seatId === seatId;
      if (sameSeat && hold.expiresAt > now) {
        return hold;
      }
    }
    return undefined;
  }

  async findActive(
    showId: string,
    seatId: string,
    now: number
  ): Promise<Hold | undefined> {
    const hold = this.findActiveValue(showId, seatId, now);
    return hold ? { ...hold } : undefined;
  }

  async createIfNoActiveHold(hold: Hold, now: number): Promise<boolean> {
    const existing = this.findActiveValue(hold.showId, hold.seatId, now);
    if (existing) return false;
    if (this.holds.has(hold.id)) return false;

    this.holds.set(hold.id, { ...hold });
    return true;
  }

  async findById(id: string): Promise<Hold | undefined> {
    const hold = this.holds.get(id);
    return hold ? { ...hold } : undefined;
  }

  clear(): void {
    this.holds.clear();
  }
}
~~~

Đây là ví dụ đơn giản để giải thích Fake, không phải repository production hoàn chỉnh.

### 6.1. Những chi tiết đáng chú ý

- Fake lưu state trong Map nên các thao tác tạo/tìm có kết quả nhất quán trong vòng đời object.
- Phương thức trả về bản sao nông để caller không vô tình sửa object nội bộ bằng cách thay đổi property cấp đầu.
- clear cho phép reset giữa các test.
- Thời gian now được truyền vào, giúp test không phụ thuộc đồng hồ thật.
- createIfNoActiveHold thể hiện semantics ở mức đơn giản: không tạo hold mới nếu đã có hold còn hiệu lực cho cùng ghế.
- Phương thức kiểm tra và ghi không có await xen giữa, nên trong ví dụ một process, hai lời gọi không thể cùng vượt qua kiểm tra trước khi ghi.

Nếu object có nested mutable properties, bản sao nông chưa đủ; cần immutable value object, deep copy có kiểm soát hoặc không để caller sửa state nội bộ.

Fake này chỉ quản lý các lượt giữ và ngăn hold còn hiệu lực trùng nhau; nó chưa xác minh ghế tồn tại, thuộc suất chiếu hay có trạng thái AVAILABLE. Nếu các quy tắc đó thuộc contract repository, cần bổ sung state ghế và test tương ứng thay vì để tên phương thức hứa hẹn rộng hơn hành vi thực tế.

### 6.2. Giới hạn của ví dụ

Trong một process đơn, đoạn code không mô phỏng được:
- Hai process cùng ghi một ghế.
- Database transaction và locking.
- Race condition phân tán.
- Persistence sau restart.
- Replica lag hoặc lỗi kết nối.

Vì vậy không dùng kết quả pass của Fake để kết luận database thật bảo đảm uniqueness khi nhiều request đồng thời. Cần integration test với database/transaction thật cho rủi ro đó.

## 7. Dùng Fake trong application service

Một application service có thể phụ thuộc vào repository interface:

~~~typescript
class HoldSeatService {
  constructor(private repository: HoldRepository) {}

  async hold(
    input: Hold,
    now: number
  ): Promise<"HELD" | "UNAVAILABLE"> {
    const created = await this.repository.createIfNoActiveHold(input, now);
    return created ? "HELD" : "UNAVAILABLE";
  }
}
~~~

Test có thể khởi tạo Fake và service:

~~~typescript
const repository = new InMemoryFakeHoldRepository();
const service = new HoldSeatService(repository);

const first = await service.hold(
  {
    id: "HOLD-1",
    showId: "SHOW-1",
    seatId: "A12",
    customerId: "CUSTOMER-1",
    expiresAt: 5000
  },
  1000
);

const second = await service.hold(
  {
    id: "HOLD-2",
    showId: "SHOW-1",
    seatId: "A12",
    customerId: "CUSTOMER-2",
    expiresAt: 6000
  },
  1000
);
~~~

Expected result:
- first là HELD.
- second là UNAVAILABLE.
- Repository chỉ có một hold còn hiệu lực cho SHOW-1/A12.

### 7.1. Test cần kiểm tra hành vi, không kiểm tra cấu trúc nội bộ

Ưu tiên kiểm tra:
- Kết quả service trả về.
- Trạng thái nghiệp vụ quan sát được qua interface.
- Số lượng record hoặc invariant mà contract công khai.

Tránh để test phụ thuộc vào tên Map hoặc cách Fake lưu dữ liệu. Nếu thay Map bằng list mà contract không đổi, test service không nên phải sửa.

## 8. Fake có thể mô phỏng trạng thái và quy tắc đơn giản

Điểm khác biệt quan trọng của Fake so với Stub là Fake có thể thay đổi state dựa trên thao tác.

Ví dụ fake payment ledger:
- Khi nhận lệnh charge hợp lệ, tạo payment record.
- Lưu trạng thái PENDING hoặc APPROVED.
- Giữ idempotency key.
- Khi nhận lại cùng key, trả kết quả giao dịch trước thay vì tạo record thứ hai.
- Cho phép test truy vấn payment theo reference.

Fake này có thể kiểm tra orchestration của application service và xử lý retry ở cấp ứng dụng.

Tuy nhiên, nếu Fake tự cài lại toàn bộ thuật toán phức tạp của payment provider, test có thể chỉ xác minh Fake hoạt động đúng theo chính code của Fake. Hãy giữ Fake đơn giản và dùng contract/integration test để xác minh ranh giới thật.

### 8.1. Ví dụ stateful fake và stub cấu hình sẵn

| Nhu cầu | Thành phần phù hợp |
|---|---|
| Luôn trả APPROVED để test nhánh thành công | Stub |
| Trả DECLINED khi test cấu hình một lần từ chối | Stub hoặc scripted fake tùy phạm vi |
| Lưu payment record, xử lý key lặp và truy vấn trạng thái | Fake |
| Xác nhận application gọi charge đúng một lần | Mock/Spy |
| Không dùng tới tham số bắt buộc trong test | Dummy |

Đừng chọn Fake chỉ vì tên nghe giống “thật”. Chọn loại test double phù hợp với câu hỏi mà test cần trả lời.

## 9. Quy tắc thiết kế Fake đáng tin cậy

Một Fake nên đơn giản, có semantics rõ và không tạo bất ngờ.

### 9.1. Giữ đúng contract quan trọng

- Cùng tên/ý nghĩa thao tác ở interface.
- Cùng quy tắc về input và output.
- Cùng cách biểu diễn “không tìm thấy”.
- Cùng semantics về uniqueness, idempotency hoặc trạng thái nếu thuộc contract.
- Cùng cách phân loại lỗi ở mức caller cần quan tâm.
- Cùng quy tắc thời gian/biên nếu ảnh hưởng kết quả.

Không nhất thiết mô phỏng mọi error code nội bộ của database/provider. Hãy mô phỏng phần contract mà application thực sự dựa vào.

### 9.2. Đơn giản hóa có chủ đích

Fake có thể:
- Dùng Map thay database.
- Dùng list thay message broker.
- Dùng bộ nhớ thay object storage.
- Dùng clock điều khiển thay thời gian hệ thống.
- Dùng ledger nội bộ thay provider thanh toán.

Fake không nên:
- Bỏ qua validation quan trọng trong contract.
- Trả success cho mọi input.
- Nuốt mọi exception rồi trả kết quả mặc định.
- Tạo side effect không được khai báo.
- Dùng random không kiểm soát.
- Phụ thuộc thứ tự chạy test trước.

### 9.3. Fail fast khi thao tác không được hỗ trợ

Nếu Fake chỉ hỗ trợ một phần interface, thao tác ngoài phạm vi nên báo lỗi rõ ràng hoặc được đánh dấu rõ là chưa hỗ trợ. Không âm thầm trả empty list hoặc success giả vì điều đó có thể khiến test pass sai.

Nếu Fake triển khai đầy đủ interface nhưng một tính năng không phù hợp trong môi trường Fake, contract phải định nghĩa hành vi hợp lệ, ví dụ trả lỗi capability-not-supported có chủ đích.

## 10. Quản lý state, setup và reset

Fake thường giữ state trong bộ nhớ. Nếu không reset đúng, test sau có thể nhận dữ liệu từ test trước.

### 10.1. Mỗi test nên có lifecycle rõ

1. Tạo Fake mới hoặc reset instance.
2. Seed dữ liệu ban đầu cần thiết.
3. Thực thi hành vi.
4. Xác minh kết quả.
5. Thu evidence nếu cần.
6. Cleanup tài nguyên.

Ví dụ:

~~~typescript
describe("HoldSeatService", () => {
  let repository: InMemoryFakeHoldRepository;
  let service: HoldSeatService;

  beforeEach(() => {
    repository = new InMemoryFakeHoldRepository();
    service = new HoldSeatService(repository);
  });

  it("does not create a second active hold for the same seat", async () => {
    // Arrange, Act, Assert
  });
});
~~~

Tạo Fake mới cho mỗi test thường đơn giản và an toàn. Nếu chi phí tạo lớn hoặc suite có setup chung, reset phải xóa toàn bộ state liên quan.

### 10.2. Tránh state rò rỉ

- Không dùng một Fake singleton mutable cho toàn bộ test suite nếu không có lý do.
- Không để test phụ thuộc thứ tự.
- Reset cả dữ liệu và bộ đếm ID/event nếu chúng ảnh hưởng expected result.
- Không chia sẻ cùng instance giữa test chạy song song.
- Xác minh setup sau khi seed.
- Dọn state trong teardown/finally khi Fake giữ tài nguyên ngoài bộ nhớ.

### 10.3. Seed dữ liệu rõ ràng

Có thể cung cấp hàm seed hoặc factory:
- seedSeat(...)
- seedHold(...)
- seedPayment(...)
- setAccountStatus(...)

Tên hàm nên thể hiện mục đích setup. Tránh một hàm seed tổng quát có nhiều tham số tùy chọn và default ẩn, vì test sẽ khó hiểu trạng thái ban đầu.

## 11. Fake và tính xác định của test

Fake thường giúp test xác định hơn, nhưng bản thân Fake vẫn có thể tạo nondeterminism.

Nguồn rủi ro:
- Dùng thời gian hệ thống thay vì clock được điều khiển.
- Dùng random ID không có seed.
- Dựa vào thứ tự iteration không được bảo đảm.
- Chia sẻ state giữa test song song.
- Dùng callback bất đồng bộ không được chờ.
- Không reset counter hoặc queue.
- Giả lập retry bằng sleep tùy ý.

Biện pháp:
- Truyền clock hoặc timestamp vào hành vi cần kiểm tra.
- Dùng ID cố định hoặc factory có seed.
- Chờ condition/event thay vì sleep cố định.
- Tạo Fake riêng cho mỗi test.
- Xác định thứ tự message và quy tắc duplicate.
- Ghi lại cấu hình Fake cùng execution khi cần điều tra.

Fake nên làm rõ nguyên nhân test pass/fail, không tạo một lớp biến động mới.

## 12. Fake có thể mô phỏng lỗi và tình huống hiếm

Một lợi ích của Fake là dựng được tình huống khó kích hoạt bằng dependency thật.

Ví dụ:
- Repository trả về không tìm thấy record.
- Message queue nhận message nhưng consumer chưa xử lý.
- Payment ledger từ chối giao dịch.
- File store báo hết dung lượng theo kịch bản.
- Clock được đẩy qua thời điểm hết hạn.
- Dependency trả timeout hoặc lỗi tạm thời.
- Một thao tác thành công nhưng lần kế tiếp thất bại.

Fake có thể có phương thức cấu hình rõ như failNextSave() hoặc setUnavailable(true). Tuy nhiên, khi chỉ cần một response cố định, Stub có thể đơn giản hơn.

### 12.1. Mô phỏng failure phải nhất quán

Nếu Fake báo lỗi lưu dữ liệu:
- Record có được lưu một phần không?
- Retry có tạo duplicate không?
- State trước lỗi có được giữ không?
- Lỗi có được truyền lên caller đúng contract không?
- Có side effect đã xảy ra trước khi lỗi không?

Không chỉ ném exception tùy ý. Mô phỏng đúng điểm failure và trạng thái sau failure theo contract cần kiểm tra.

## 13. Contract test: bảo đảm Fake không đi quá xa khỏi implementation thật

Fake và implementation thật có thể cùng implement một interface nhưng vẫn khác hành vi. Contract test giúp kiểm tra các semantics chung.

### 13.1. Cách tổ chức

Tạo một bộ test mô tả contract của repository:
- Lưu record rồi tìm lại được.
- ID trùng được xử lý theo quy tắc.
- findActive áp dụng đúng mốc hết hạn.
- Không tạo hai hold còn hiệu lực cho cùng ghế.
- Trả về không tìm thấy theo semantics đã định.
- Không cho caller sửa state nội bộ ngoài ý muốn.

Chạy cùng contract suite trên:
1. InMemoryFakeHoldRepository.
2. DatabaseHoldRepository thật trong integration environment.

### 13.2. Điều contract test chứng minh và không chứng minh

Contract test có thể chứng minh các implementation cho kết quả tương đương ở những hành vi đã mô tả và dữ liệu đã thử.

Nó không tự chứng minh:
- Database chịu tải lớn.
- Transaction isolation đúng trong mọi race.
- Failover/replication hoạt động.
- Network timeout được xử lý đúng.
- Migration production an toàn.

Những thuộc tính này cần test chuyên biệt ở môi trường tương ứng.

### 13.3. Không viết contract chỉ để khớp Fake

Contract phải xuất phát từ requirement, API/interface và semantics được phê duyệt. Nếu viết expected result theo hành vi hiện có của Fake rồi bắt implementation thật phải theo, nhóm có thể hợp thức hóa một giả định sai.

## 14. Tránh common-mode defect giữa Fake và code được kiểm tra

Một rủi ro là Fake và production implementation cùng dùng một thuật toán sai, khiến test pass vì cả hai cùng mắc lỗi.

Ví dụ service production và Fake repository đều tính thời điểm hết hạn theo giờ local, trong khi requirement yêu cầu server UTC. Contract test dùng cùng helper nên không phát hiện lỗi.

Cách giảm rủi ro:
- Xác định expected result từ requirement độc lập.
- Dùng ví dụ tính tay hoặc test vector đã được review.
- Không copy nguyên implementation production vào Fake.
- Kiểm tra invariant qua kết quả quan sát được.
- Chạy contract test trên implementation thật.
- Bổ sung integration test cho đặc tính phụ thuộc công nghệ.
- Review các khác biệt có chủ đích giữa Fake và dependency thật.

Fake nên mô hình hóa contract tối thiểu, không tái tạo nguyên code path cần kiểm tra.

## 15. Fake cho file, queue và clock

### 15.1. Fake file store

Một Fake file store có thể lưu tên file và nội dung trong Map:
- write(path, content)
- read(path)
- exists(path)
- delete(path)

Nó phù hợp để kiểm tra application xử lý file và quy tắc đặt tên/đường dẫn. Nhưng nó không chứng minh quyền filesystem, dung lượng đĩa, locking, symlink hoặc semantics của hệ điều hành thật.

### 15.2. Fake message queue

Một Fake queue có thể:
- enqueue message.
- lấy message theo thứ tự.
- ack/nack.
- ghi nhận message ID và delivery count.
- giả lập duplicate hoặc delay theo kịch bản.

Nó hữu ích cho logic xử lý event, nhưng không thay thế kiểm thử broker thật về persistence, ordering, partition, consumer group hoặc network failure.

### 15.3. Fake clock

Một clock fake có thể trả về thời gian do test điều khiển:
- now() trả thời điểm hiện tại giả lập.
- advanceBy(duration) tiến thời gian.
- set(time) đặt mốc cụ thể.

Dùng để kiểm tra expiry, retry window, lịch và timeout mà không phải đợi thời gian thực. Tuy nhiên, cần kiểm tra integration với scheduler/runtime thật nếu hệ thống phụ thuộc timer hoặc đồng hồ phân tán.

## 16. So sánh Fake với dependency thật và chọn test level

| Cấp độ | Fake thường dùng thế nào? | Bằng chứng bổ sung cần cân nhắc |
|---|---|---|
| Unit | Fake repository/service để kiểm tra logic phối hợp. | Unit test của domain thuần. |
| Component | Fake các dependency ngoài component. | Test component với cấu hình thật cần thiết. |
| Integration | Fake dependency ngoài phạm vi; dùng dependency thật ở ranh giới đang kiểm tra. | Contract test, DB/provider integration. |
| System | Có thể dùng sandbox/fake cho hệ thống ngoài khó truy cập. | E2E với dependency đại diện hoặc thật theo mục tiêu. |
| Acceptance | Có thể dùng fake trong môi trường demo được kiểm soát. | UAT/operational test trên workflow và tích hợp phù hợp. |

Không có quy tắc rằng unit test phải dùng Fake hoặc integration test không được dùng Fake. Điều quan trọng là test đang chứng minh điều gì và dependency nào nằm trong phạm vi.

## 17. Những anti-pattern khi xây dựng Fake

| Anti-pattern | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Fake luôn trả success | Không mô phỏng điều kiện từ chối và lỗi. | Implement semantics cần thiết và có kịch bản failure rõ. |
| Fake trả default khi không hỗ trợ | Che giấu test đang gọi sai contract. | Fail fast hoặc báo capability rõ. |
| Fake chứa quá nhiều logic | Dễ trở thành một hệ thống thứ hai, có defect riêng. | Giữ phạm vi nhỏ, tập trung contract được dùng. |
| Fake copy nguyên production code | Có thể chia sẻ cùng lỗi. | Mô hình hóa contract độc lập và test vector riêng. |
| Fake không reset | Test phụ thuộc thứ tự. | Instance riêng hoặc reset đầy đủ. |
| Fake bỏ qua validation | Test pass dù input sai. | Giữ validation thuộc contract. |
| Fake mô phỏng concurrency bằng thao tác tuần tự | Tạo cảm giác đã test race. | Dùng integration/concurrency test phù hợp. |
| Fake dùng trong performance test thay dependency thật | Kết quả không đại diện hệ thống thực. | Dùng hạ tầng/benchmark phù hợp mục tiêu. |
| Fake không được kiểm tra contract | Hành vi lệch dần khỏi adapter thật. | Chạy shared contract suite. |
| Fake được coi là production-ready | Thiếu durability, security và vận hành. | Giữ Fake trong phạm vi test; không triển khai nhầm. |

## 18. Quy trình xây dựng và bảo trì Fake

Một quy trình thực tế:

1. **Xác định test question:** test cần tách khỏi dependency nào và vì sao?
2. **Xác định contract:** liệt kê thao tác, semantics, lỗi và invariant quan trọng.
3. **Chọn phạm vi đơn giản hóa:** xác định phần nào cần mô phỏng, phần nào không thuộc mục tiêu.
4. **Implement Fake:** dùng cấu trúc đơn giản, state rõ, reset được.
5. **Viết contract tests:** xác minh Fake tuân theo contract đã định.
6. **Dùng trong test:** kiểm tra logic application và workflow cần thiết.
7. **Bổ sung integration tests:** kiểm tra các đặc tính chỉ dependency thật mới chứng minh được.
8. **Review fidelity:** cập nhật khi contract thay đổi; không mở rộng Fake không cần thiết.
9. **Quản lý lifecycle:** đảm bảo Fake chỉ được dùng trong test/dev context và không bị wire nhầm vào production.

### 18.1. Metadata nên ghi

- Tên Fake và interface được implement.
- Mục tiêu test sử dụng.
- Các hành vi được mô phỏng.
- Những hành vi không được hỗ trợ.
- Cách seed/reset.
- Contract suite đã chạy.
- Khác biệt đã biết so với implementation thật.
- Owner và nơi bảo trì.

## 19. Bài tập thực hành

### Tình huống

Application service đặt vé cần:
- Tìm ghế.
- Tạo lượt giữ.
- Gửi lệnh thanh toán.
- Nhận trạng thái thanh toán.
- Phát hành vé sau khi thanh toán thành công.

Nhóm muốn test nhanh service mà không khởi động database và không gọi payment provider thật.

**Yêu cầu:**
1. Đề xuất interface/port cho repository và payment gateway.
2. Xác định phần nào nên dùng Fake, Stub, Mock hoặc Spy.
3. Thiết kế một Fake repository lưu hold trong bộ nhớ.
4. Thiết kế một Fake payment ledger có idempotency key.
5. Nêu setup/reset để mỗi test độc lập.
6. Viết ít nhất ba contract test dùng chung cho Fake và implementation thật.
7. Nêu các rủi ro cần integration test với database/provider thật.

### Gợi ý lời giải

Một lựa chọn:
- Fake repository cho thao tác tạo/tìm hold và truy vấn trạng thái.
- Fake payment ledger nếu cần kiểm tra nhiều bước, trạng thái và idempotency.
- Stub nếu chỉ cần ép provider trả APPROVED hoặc DECLINED.
- Mock/Spy nếu câu hỏi là application có gọi gateway đúng một lần, đúng amount/reference không.

Contract tests có thể gồm:
- Tạo hold rồi truy vấn lại thấy đúng record.
- Hold hết hạn không còn được trả về như active theo mốc thời gian.
- Không tạo hai hold còn hiệu lực cho cùng ghế.
- Payment cùng idempotency key không tạo giao dịch logic thứ hai.

Integration tests cần bổ sung:
- Unique constraint/transaction dưới concurrency.
- Persistence và migration.
- Timeout/retry qua network.
- Contract provider và callback.
- Security, credential và side effect thật trong sandbox.

## 20. Mẫu mô tả Fake và checklist

### 20.1. Mẫu Fake specification

~~~text
FAKE NAME:
INTERFACE / PORT:
PURPOSE:
TESTS USING THIS FAKE:

SUPPORTED BEHAVIOR:
- Operations:
- State transitions:
- Validation:
- Error scenarios:
- Idempotency / uniqueness:

SIMPLIFICATIONS:
- Behavior intentionally not modeled:
- Technology characteristics not represented:

STATE MANAGEMENT:
- Seed/setup:
- Reset/cleanup:
- Isolation per test/run:

CONTRACT VALIDATION:
- Shared contract tests:
- Last verified version:
- Known differences from real implementation:

OWNERSHIP:
- Maintainer:
- Test environment only:
~~~

### 20.2. Checklist

**Lựa chọn**
- [ ] Test cần hành vi có state hay chỉ cần response cố định?
- [ ] Dependency thật có chi phí/side effect không phù hợp với test?
- [ ] Fake có đúng ranh giới và mục tiêu không?

**Thiết kế**
- [ ] Fake implement cùng interface/contract?
- [ ] Semantics input, output, state và error rõ?
- [ ] Phạm vi đơn giản hóa được ghi?
- [ ] Không copy nguyên thuật toán production?
- [ ] Thao tác ngoài phạm vi fail rõ ràng?

**Sử dụng**
- [ ] Setup/seed/reset độc lập?
- [ ] Không chia sẻ mutable state giữa test song song?
- [ ] Expected result có oracle độc lập?
- [ ] Test không phụ thuộc cấu trúc nội bộ Fake?

**Bằng chứng và giới hạn**
- [ ] Shared contract tests đã chạy?
- [ ] Integration test thật có cho transaction, concurrency, network và provider?
- [ ] Khác biệt với dependency thật được ghi?
- [ ] Fake không thể bị cấu hình nhầm trong production?
- [ ] Owner và lifecycle được xác định?

## 21. Ghi nhớ

**Fake là một triển khai thay thế có thể hoạt động, nhưng được đơn giản hóa để phục vụ kiểm thử.** Fake thường giữ state và thực hiện một phần semantics của dependency, chẳng hạn repository trong bộ nhớ hoặc payment ledger test. Nó khác Stub chỉ trả kết quả định trước, Mock kiểm tra kỳ vọng tương tác và Spy ghi nhận lời gọi.

Hãy thiết kế Fake theo interface/contract, giữ phạm vi nhỏ, quản lý state và reset rõ ràng, làm cho kết quả xác định và ghi lại các giới hạn. Dùng shared contract tests để giảm nguy cơ Fake lệch khỏi implementation thật, rồi bổ sung integration/performance/security test ở những ranh giới mà Fake không thể đại diện.

Một test pass với Fake chứng minh application xử lý đúng trong mô hình thay thế đã kiểm tra; nó không tự chứng minh database, network, provider hoặc hạ tầng thật hoạt động đúng. Trước khi chọn Fake, hãy hỏi: **“Tôi cần kiểm tra hành vi nào, phần nào có thể đơn giản hóa, contract nào phải giữ nguyên và bằng chứng nào vẫn cần từ dependency thật?”**
