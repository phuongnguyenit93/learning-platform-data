# Thử làm sai mã nguồn để nhận biết khả năng phát hiện lỗi của test

## Mục tiêu học tập

Một unit test chạy **PASS** chỉ cho biết phần mềm đáp ứng những điều kiện mà test đang kiểm tra. Điều đó chưa chứng minh test có thể phát hiện lỗi khi mã nguồn bị thay đổi. Trong chương *Bài kiểm thử đầu tiên* của module thực hành test double và Mockito cho Java, ta sẽ chủ động gây ra **một lỗi nhỏ, có kiểm soát**, quan sát test phản ứng, rồi khôi phục mã nguồn đúng.

Sau bài học, bạn sẽ biết cách:

- Thực hiện một phép **mutation thủ công** để kiểm tra sức phát hiện lỗi của test.
- Phân biệt test thất bại vì **hành vi nghiệp vụ sai** với test thất bại do lỗi biên dịch, cấu hình hoặc Mockito.
- Dùng **stub** để làm đầu vào ổn định, kết hợp `assertEquals`, `assertThrows` và `verify` đúng mục đích.
- Chọn đột biến vào **ranh giới**, **phép tính** và **đường đi xử lý** nhằm phát hiện những lỗ hổng thật của bộ test.
- Giữ test hữu ích sau refactor, tránh kiểm tra quá nhiều lời gọi nội bộ.

## 1. Ý tưởng: kiểm thử khả năng kiểm thử

Giả sử một test kiểm tra hàm tính phí giao hàng và hiện đang xanh. Ta cố ý sửa `+` thành `-` trong phép cộng phụ phí. Nếu test vẫn xanh, test có thể chưa xác nhận giá trị cuối cùng; nếu test đỏ với kết quả thực tế khác kết quả mong đợi, ta có bằng chứng test bắt được **loại lỗi vừa tạo**.

Thao tác này thường được gọi là **mutation testing** (*kiểm thử đột biến*). Mỗi thay đổi cố ý tạo ra một phiên bản mã bị sửa, gọi là **mutant**. Trong bài này, ta thực hiện thủ công một mutant tại một thời điểm:

```mermaid
flowchart TD
    A[Chạy test trên mã đúng: PASS] --> B[Chọn một quy tắc nghiệp vụ]
    B --> C[Chủ động sửa một dòng mã]
    C --> D[Chạy lại test]
    D --> E{Kết quả?}
    E -->|FAIL đúng hành vi| F[Mutant bị phát hiện]
    E -->|PASS| G[Mutant sống sót: xem lại test]
    E -->|Lỗi biên dịch/cấu hình| H[Thử lại với mutant hợp lệ]
    F --> I[Khôi phục mã đúng]
    G --> I
    H --> I
    I --> J[Chạy lại: PASS]
```

**“Mutant bị phát hiện”** (*killed*) nghĩa là test phân biệt được mã bị sửa với mã gốc. **“Mutant sống sót”** (*survived*) nghĩa là các test hiện tại vẫn PASS. Một mutant sống sót có thể chỉ ra thiếu assertion, thiếu ca biên hoặc một phép đổi không làm thay đổi hành vi quan sát được; phải phân tích trước khi kết luận test yếu.

> Chỉ thay đổi mã trong nhánh/sandbox thực hành. Với mỗi mutant, lưu một điểm khôi phục rõ ràng; **khôi phục mã production đúng và chạy lại toàn bộ test liên quan trước khi kết thúc**. Không commit lỗi được cài cố ý.

## 2. Ví dụ xuyên suốt: phí giao hàng có phụ phí vùng

Giả sử hệ thống áp dụng các quy tắc sau:

1. Tổng tiền hàng âm là đầu vào không hợp lệ, phải ném `IllegalArgumentException`.
2. Đơn hàng có tổng tiền **từ 500.000 đồng trở lên** được miễn phí giao hàng.
3. Nếu dưới ngưỡng đó, phí là **30.000 đồng cơ bản + phụ phí của vùng giao hàng**.

Một phụ thuộc bên ngoài (bảng giá vùng, service tính phụ phí hoặc repository) cung cấp phụ phí. Unit test sẽ dùng Mockito để stub phụ thuộc này, nhờ vậy ta chỉ kiểm tra logic của `ShippingFeeService`.

**Mã Java 17+ cần kiểm thử:**

```java
interface ZoneSurcharge {
    int forZone(String zone);
}

final class ShippingFeeService {
    private static final int FREE_SHIPPING_THRESHOLD = 500_000;
    private static final int BASE_FEE = 30_000;

    private final ZoneSurcharge surcharges;

    ShippingFeeService(ZoneSurcharge surcharges) {
        this.surcharges = surcharges;
    }

    int calculate(int subtotal, String zone) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        if (subtotal >= FREE_SHIPPING_THRESHOLD) {
            return 0;
        }
        return BASE_FEE + surcharges.forZone(zone);
    }
}
```

Ở đây, `ZoneSurcharge` là ranh giới được inject qua constructor. Ta **mock phụ thuộc** để điều khiển giá trị nó trả về, còn `ShippingFeeService` là **đối tượng thật đang được kiểm thử** (*system under test*, viết tắt **SUT**).

### Viết ba test có mục tiêu rõ ràng

**JUnit 5 + Mockito:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ShippingFeeServiceTest {
    @Test
    void addsSurchargeBelowFreeShippingThreshold() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        when(surcharges.forZone("REMOTE")).thenReturn(10_000);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        int actualFee = service.calculate(499_999, "REMOTE");

        assertEquals(40_000, actualFee);
    }

    @Test
    void waivesFeeExactlyAtThreshold() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        int actualFee = service.calculate(500_000, "REMOTE");

        assertEquals(0, actualFee);
    }

    @Test
    void rejectsNegativeSubtotal() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.calculate(-1, "REMOTE")
        );
    }
}
```

Ba test lần lượt bảo vệ **phép cộng**, **ranh giới miễn phí** và **kiểm tra đầu vào**. Với mã đúng, chúng phải PASS. `when(...).thenReturn(...)` cố định phụ phí ở 10.000 đồng; không có phụ thuộc mạng, database hay thời gian khiến kết quả thay đổi. Hãy chạy các test này bằng cấu hình JUnit 5/Mockito hiện có của dự án trước khi sửa mã.

## 3. Thử sai lần một: đổi dấu phép tính

Trong `ShippingFeeService.calculate(...)`, đổi **đúng một dòng**:

```diff
- return BASE_FEE + surcharges.forZone(zone);
+ return BASE_FEE - surcharges.forZone(zone);
```

Với `subtotal = 499_999` và phụ phí đã stub là `10_000`, giá trị mong đợi vẫn là **40.000** nhưng mã đã bị sửa trả về **20.000**. Test `addsSurchargeBelowFreeShippingThreshold()` phải FAIL với lỗi assertion tương tự:

```text
expected: <40000> but was: <20000>
```

Đây là một lần phát hiện mutant có ý nghĩa: mã vẫn biên dịch, test vẫn thực thi đúng đường đi, dữ liệu stub vẫn được dùng, nhưng **kết quả nghiệp vụ đã sai**.

Sau khi quan sát FAIL, **đổi lại dấu `+`** và chạy lại test để xác nhận PASS. Không kết hợp phép đổi này với các mutant khác; khi nhiều dòng cùng sai, khó biết test đang phát hiện thay đổi nào.

## 4. Thử sai lần hai: sửa toán tử ở giá trị biên

Đổi điều kiện miễn phí từ `>=` thành `>`:

```diff
- if (subtotal >= FREE_SHIPPING_THRESHOLD) {
+ if (subtotal > FREE_SHIPPING_THRESHOLD) {
      return 0;
  }
```

Ý nghĩa nghiệp vụ đã thay đổi: đơn đúng **500.000 đồng** sẽ không còn được miễn phí. `waivesFeeExactlyAtThreshold()` phải FAIL, thông thường hiển thị:

```text
expected: <0> but was: <30000>
```

Vì test ở ngưỡng không cấu hình stub phụ phí, mock Mockito trả về giá trị mặc định `0` cho phương thức trả về `int`; mã lỗi đi vào nhánh tính phí và trả `30_000 + 0`. Điều này **không** làm test yếu, bởi test đang bảo vệ kết quả `0` ở ngưỡng, nhưng giúp ta hiểu chính xác giá trị FAIL hiển thị.

Test chỉ dùng `subtotal = 600_000` có thể **không phát hiện** mutant `>=` → `>`, vì cả hai phiên bản vẫn trả `0`. Vì vậy các quy tắc có mốc `>=`, `>`, `<=`, `<` cần test cả **ngay trước**, **đúng tại** và khi cần **ngay sau** mốc:

| Tổng tiền | Kết quả theo yêu cầu | Điều cần bảo vệ |
|---:|---:|---|
| `499_999` | Phí cơ bản + phụ phí | Chưa đạt ngưỡng |
| `500_000` | `0` | Đúng tại ngưỡng đã miễn phí |
| `500_001` | `0` | Đã vượt ngưỡng |

Khôi phục `>=` rồi xác nhận test PASS.

## 5. Thử sai lần ba: bỏ qua một giá trị từ mock

Đổi nhánh tính phí như sau:

```diff
- return BASE_FEE + surcharges.forZone(zone);
+ return BASE_FEE;
```

Test đầu tiên phải FAIL vì kết quả mới là `30_000` thay vì `40_000`. Đây là lỗi **bỏ qua một phụ thuộc**: SUT không còn dùng phụ phí vùng. Đột biến này khác với lỗi đổi dấu ở mục 3, nhưng cùng được bảo vệ bởi assertion trên kết quả trả về.

Một test tốt không nhất thiết cần một test case riêng cho *mỗi* mutant. Một assertion đúng hợp đồng có thể phát hiện nhiều dạng sai lệch. Hãy khôi phục dòng gốc và chạy lại.

## 6. Thử sai lần bốn: làm mất điều kiện bảo vệ đầu vào

Trong `calculate(...)`, tạm thời bỏ đoạn kiểm tra tổng tiền âm:

```diff
- if (subtotal < 0) {
-     throw new IllegalArgumentException("subtotal must be non-negative");
- }
```

Khi đó `calculate(-1, "REMOTE")` có thể trả `30_000` (do mock chưa được stub trả `0`) thay vì ném ngoại lệ. Test `rejectsNegativeSubtotal()` phải FAIL vì **không có `IllegalArgumentException` được ném**.

Mutant này kiểm tra một kiểu lỗi khác: **thiếu kiểm tra đầu vào**, chứ không chỉ sai giá trị trả về. Nếu bạn chỉ có hai test giá trị phí, chúng có thể vẫn PASS dù validation đã bị xóa. Sau khi quan sát, khôi phục guard gốc.

### Bảng quan sát dự kiến

| Mutant thay thế | Test cần phát hiện | Tín hiệu mong đợi |
|---|---|---|
| `BASE_FEE + surcharge` → `BASE_FEE - surcharge` | `addsSurchargeBelowFreeShippingThreshold` | `40_000` khác `20_000` |
| `subtotal >= threshold` → `subtotal > threshold` | `waivesFeeExactlyAtThreshold` | `0` khác `30_000` |
| Bỏ cộng phụ phí | `addsSurchargeBelowFreeShippingThreshold` | `40_000` khác `30_000` |
| Bỏ chặn `subtotal < 0` | `rejectsNegativeSubtotal` | Thiếu ngoại lệ mong đợi |

Các con số trên là **kết quả dự kiến khi chạy những ví dụ đã cho**, không phải bản ghi một lần chạy test thực tế. Nếu FAIL khác dự kiến, hãy kiểm tra mã đang dùng, dữ liệu stub và mutant đang được áp dụng.

## 7. Một test xanh nhưng không phát hiện lỗi

Xét test chỉ xác nhận phụ thuộc đã được gọi:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import org.junit.jupiter.api.Test;

class WeakShippingFeeTest {
    @Test
    void onlyChecksDependencyCall() {
        ZoneSurcharge surcharges = mock(ZoneSurcharge.class);
        when(surcharges.forZone("REMOTE")).thenReturn(10_000);
        ShippingFeeService service = new ShippingFeeService(surcharges);

        service.calculate(499_999, "REMOTE");

        verify(surcharges).forZone("REMOTE");
    }
}
```

Khi đổi `+` thành `-`, lời gọi `surcharges.forZone("REMOTE")` **vẫn diễn ra**. `verify(...)` vẫn PASS, mặc dù phí bị tính sai 20.000 đồng. Test xác nhận **tương tác**, nhưng chưa xác nhận **kết quả kinh doanh**.

Cách cải thiện trực tiếp là giữ giá trị trả về và assert nó:

```java
int actualFee = service.calculate(499_999, "REMOTE");
assertEquals(40_000, actualFee);
```

`verify(...)` vẫn có giá trị nếu hợp đồng nghiệp vụ yêu cầu tương tác cụ thể, ví dụ **không được gọi cổng thanh toán** khi đơn hàng không hợp lệ, hoặc **không gửi thông báo hai lần**. Tuy nhiên, với bài toán chỉ quan tâm phí giao hàng cuối cùng, assertion giá trị có độ bền tốt hơn khi refactor. Không nên thêm `verifyNoMoreInteractions(...)` lên mọi mock chỉ để tăng số lượng kiểm tra.

### Vì sao stub đúng vẫn chưa đủ?

`when(surcharges.forZone("REMOTE")).thenReturn(10_000)` là bước **sắp đặt đầu vào**, không phải assertion. Mockito không tự bảo đảm giá trị 10.000 đã được cộng đúng vào kết quả. Một test có thể cấu hình nhiều stub và kết thúc PASS dù không kiểm tra điều gì.

Những dấu hiệu cần xem lại:

- Test chỉ gọi phương thức và không có `assert...` hoặc `verify(...)` mang ý nghĩa.
- Test có `assertNotNull(result)` nhưng yêu cầu thật sự là tính **đúng số tiền**.
- Test chỉ xác minh số lần gọi hàm helper nội bộ; đổi phép tính vẫn không làm test đỏ.
- Test stub bằng matcher quá rộng, chẳng hạn `anyString()`, nên không phát hiện SUT truyền sai mã vùng dù mã vùng là một phần hợp đồng.
- Test dùng `try/catch` rồi nuốt ngoại lệ, làm lỗi nghiệp vụ bị che khuất.

Mỗi test nên trả lời một câu hỏi có thể kiểm chứng: **“Nếu yêu cầu này bị vi phạm, assertion nào sẽ thất bại?”**

## 8. Đọc đúng một lần FAIL

Một lần chạy test đỏ có thể xuất phát từ nhiều nguyên nhân. Đối với bài thực hành mutation, mục tiêu là nhìn thấy **sự khác biệt nghiệp vụ do mutant tạo ra**:

| Tín hiệu | Có chứng minh test phát hiện mutant không? | Hướng xử lý |
|---|---|---|
| `AssertionFailedError`: expected `40000`, actual `20000` | **Có**, nếu đây là thay đổi chủ đích và test chạy đúng đường đi | Ghi lại mutant và test phát hiện |
| `assertThrows` báo không có ngoại lệ | **Có**, nếu vừa chủ ý bỏ guard và test đang kiểm tra guard | Ghi lại sai lệch rồi khôi phục guard |
| `Compilation failure`, `Syntax error` | **Chưa**: mã không chạy để kiểm tra hành vi | Sửa mutant thành phiên bản biên dịch được |
| Mockito báo `UnnecessaryStubbingException` | **Chưa đủ**: đây là tín hiệu cấu hình stub/strictness | Xem test và stub nào dư thừa |
| `NullPointerException` từ dữ liệu test bị thiếu | **Chưa chắc**: có thể do setup sai | Kiểm tra fixture và đường đi trước khi kết luận |
| Test vẫn PASS | Mutant **sống sót**, cần phân tích | Thêm ca phù hợp hoặc xác minh thay đổi có ý nghĩa |

Một mutant được phát hiện hữu ích nhất khi có thể nói rõ: *“Sửa dòng nào, yêu cầu nào bị vi phạm, assertion nào chỉ ra sự vi phạm.”* Đừng chủ đích tạo lỗi biên dịch để thu được màu đỏ; như vậy chưa cho biết test có phát hiện sai lệch hành vi hay không.

## 9. Khi mutant sống sót: làm gì tiếp theo?

Nếu test không đỏ, hãy làm theo thứ tự:

1. **Đảm bảo mutant thật sự được chạy.** IDE hoặc build có thể đang dùng kết quả cũ; xác nhận đúng nguồn và đúng test được thực thi.
2. **Xác định điều kiện kích hoạt.** Một thay đổi ở ngưỡng `500_000` sẽ không bị lộ bởi các test chỉ dùng `600_000`.
3. **Đọc assertion hiện tại.** Nó có kiểm tra chính kết quả cần bảo vệ hay chỉ kiểm tra một tương tác phụ?
4. **Bổ sung một test nêu yêu cầu rõ ràng.** Ví dụ thêm trường hợp tại đúng ngưỡng miễn phí thay vì thêm assertion vô nghĩa.
5. **Đảm bảo test mới đỏ trên mutant và xanh trên mã đúng.** Nếu chỉ xanh ở cả hai, nó chưa bảo vệ sự khác biệt cần xét.

Không phải mọi mutant sống sót đều là lỗi test. Ví dụ, thay `subtotal >= 500_000` bằng `subtotal > 499_999` **không đổi hành vi** nếu `subtotal` luôn là số nguyên: hai điều kiện tương đương với mọi đầu vào hợp lệ. Một mutant như vậy gọi là **mutant tương đương**; không thể bắt test phân biệt hai hành vi giống hệt nhau. Cũng có thay đổi nằm trong code không được sử dụng hoặc thuộc trường hợp ngoài hợp đồng hiện tại. Hãy đối chiếu yêu cầu trước khi thêm test.

## 10. Bài thực hành ngắn để tự làm

Thực hiện theo vòng nhỏ sau, **mỗi lần chỉ dùng một mutant**:

| Bước | Hành động | Kết quả cần ghi nhận |
|---:|---|---|
| 1 | Chạy bộ ba test trên mã đúng | Cả ba PASS |
| 2 | Đổi `+` thành `-` | Test tính phụ phí FAIL; ghi expected/actual |
| 3 | Hoàn nguyên phép tính | Cả ba PASS trở lại |
| 4 | Đổi `>=` thành `>` | Test tại ngưỡng FAIL |
| 5 | Hoàn nguyên điều kiện | Cả ba PASS trở lại |
| 6 | Bỏ cộng phụ phí | Test tính phụ phí FAIL |
| 7 | Hoàn nguyên rồi bỏ guard số âm | Test ngoại lệ FAIL |
| 8 | Hoàn nguyên tất cả và chạy lại | Cả ba PASS; mã production đúng |

Ghi kết quả mỗi lượt theo mẫu ngắn: **mutant → test chạy → PASS/FAIL → lỗi được phát hiện vì đâu → đã khôi phục hay chưa**. Có thể chụp màn hình/ghi chú để so sánh, nhưng không giữ mã nguồn đã làm sai.

### Câu hỏi tự kiểm tra

**Câu 1.** Nếu test chỉ có `verify(surcharges).forZone("REMOTE")`, mutant đổi dấu `+` thành `-` có bị phát hiện không?

**Trả lời:** Không, vì lời gọi vẫn xảy ra. Cần assertion trên phí cuối cùng để phát hiện phép tính sai.

**Câu 2.** Nếu đổi `>=` thành `>` mà test `subtotal = 600_000` vẫn PASS, nên làm gì?

**Trả lời:** Thêm test tại ranh giới `500_000`, nơi hai phiên bản cho kết quả khác nhau, và kiểm tra test đỏ trên mutant.

**Câu 3.** Có nên coi một lỗi biên dịch do mutant là bằng chứng test mạnh?

**Trả lời:** Không. Cần một thay đổi vẫn biên dịch, chạy được và làm test thất bại vì hành vi sai.

**Câu 4.** Có nên giữ lại dòng đã làm sai trong nhánh production để minh họa?

**Trả lời:** Không. Khôi phục mã đúng, chạy lại test PASS và chỉ lưu tài liệu/ghi chú về lần thử.

## 11. Từ mutation thủ công đến công cụ tự động

Khi bộ test lớn hơn, công cụ **mutation testing** có thể tự sinh nhiều mutant, chạy test và báo những thay đổi nào bị phát hiện. Trong hệ sinh thái Java, **PIT (Pitest)** là một ví dụ phổ biến; công cụ này không thay thế JUnit/Mockito mà chạy bộ test hiện có trên các phiên bản mã đã sửa.

Khái niệm cần hiểu khi đọc báo cáo:

- **Killed:** có test thất bại khi mutant được áp dụng.
- **Survived:** test vẫn PASS trên mutant; cần xem liệu thiếu ca kiểm tra hay mutant không làm thay đổi hành vi.
- **No coverage:** không có test phù hợp đi qua phần mã bị sửa theo phép đo của công cụ.
- **Equivalent mutant:** thay đổi biểu thức nhưng không đổi hành vi có thể quan sát; không phải lúc nào công cụ cũng tự loại được.

**Mutation score** thường được biểu diễn dưới dạng tỷ lệ mutant bị phát hiện trên tập mutant được đánh giá theo quy tắc của từng công cụ. Điểm số cao là một tín hiệu bổ sung, **không phải bảo đảm** rằng bộ test phát hiện mọi lỗi. Test tốt còn cần yêu cầu nghiệp vụ chính xác, dữ liệu biên có ý nghĩa, khả năng tái hiện và tốc độ thực thi phù hợp.

Trong giai đoạn viết **bài kiểm thử đầu tiên**, việc tự đổi một phép toán rồi nhìn thấy `assertEquals(...)` đỏ có giá trị lớn: nó cho thấy test bảo vệ điều gì trước khi tìm cách tối ưu một chỉ số tổng hợp.

### Ghi nhớ

- **PASS trên mã đúng** là điều kiện khởi đầu; **FAIL trước một lỗi chủ đích** cho thấy test có khả năng phát hiện *loại lỗi đó*.
- Mutation thủ công gồm: chọn một thay đổi hợp lệ → chạy test → giải thích PASS/FAIL → **khôi phục mã đúng** → chạy lại PASS.
- Dùng **Mockito stub** để cố định phản hồi của phụ thuộc; dùng **assertion kết quả** để bảo vệ nghiệp vụ. `verify` chỉ nên dùng khi tương tác tự nó là yêu cầu.
- Test tại **giá trị biên** có thể bắt được lỗi đổi `>=` thành `>` mà những test ở xa biên bỏ sót.
- Phân biệt lỗi hành vi với lỗi biên dịch hoặc lỗi cấu hình test; không xem mọi màu đỏ là mutant được phát hiện.
- Mutant sống sót là điểm cần điều tra, đôi khi do **mutant tương đương**, chứ không tự động chứng minh test vô dụng.
