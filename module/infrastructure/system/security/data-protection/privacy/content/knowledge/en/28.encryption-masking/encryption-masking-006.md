# Masking trong giao diện

## 1. Vì sao giao diện cần che giấu dữ liệu?

Một màn hình chăm sóc khách hàng có thể chỉ cần hiển thị tên và bốn chữ số cuối của số điện thoại để nhân viên nhận biết đúng hồ sơ. Nếu API trả về toàn bộ số điện thoại, rồi giao diện chỉ thay các ký tự bằng dấu sao, dữ liệu gốc vẫn có thể xuất hiện trong phản hồi mạng, trạng thái ứng dụng, công cụ gỡ lỗi hoặc bản ghi lỗi. Đó là lý do **masking trong giao diện phải được thiết kế từ đường đi của dữ liệu, không chỉ từ cách vẽ chữ trên màn hình**.

**Masking (che giấu dữ liệu khi hiển thị)** là kỹ thuật thay thế hoặc ẩn một phần giá trị thật theo ngữ cảnh sử dụng. Ví dụ, số điện thoại 0912 345 678 được trình bày thành •••• 5678. Mục đích là giảm khả năng người không cần biết nhìn thấy, chụp lại hoặc vô tình tiết lộ dữ liệu cá nhân.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, masking hỗ trợ bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu: xác định mục đích sử dụng, tối thiểu hóa dữ liệu thu thập và chia sẻ, kiểm soát quyền truy cập, thông báo minh bạch, giới hạn thời gian lưu giữ và xử lý yêu cầu của chủ thể dữ liệu. Nó là một biện pháp thuộc **Privacy by Design**, cần phối hợp với xác thực, phân quyền, mã hóa, kiểm soát nhật ký và chính sách lưu giữ.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt masking với mã hóa, ẩn phần tử giao diện và xóa dữ liệu.
- Chọn mức che giấu phù hợp với từng trường dữ liệu, vai trò và mục đích sử dụng.
- Thiết kế API chỉ trả về dữ liệu cần hiển thị; cấp quyền xem đầy đủ bằng yêu cầu riêng khi thực sự cần.
- Xử lý các điểm dễ rò rỉ như DOM, API, thông báo, clipboard, nhật ký, ảnh chụp màn hình và khả năng truy cập.
- Xây dựng tiêu chí kiểm thử cho cả quyền riêng tư lẫn trải nghiệm người dùng.

## 2. Hiểu đúng phạm vi bảo vệ

| Biện pháp | Tác dụng chính | Giới hạn cần nhớ |
| --- | --- | --- |
| **Masking khi hiển thị** | Giảm lượng thông tin người xem tiếp xúc, ví dụ •••• 5678 | Giá trị gốc vẫn tồn tại ở nơi được phép lưu và xử lý; masking đơn thuần không bảo đảm an toàn dữ liệu phía máy chủ |
| **Mã hóa (encryption)** | Bảo vệ tính bí mật của dữ liệu khi lưu hoặc truyền, với khóa phù hợp | Sau giải mã, ứng dụng vẫn có thể hiển thị hoặc ghi log dữ liệu nhạy cảm |
| **Phân quyền (authorization)** | Quyết định ai được xem trường nào, trong hoàn cảnh nào | Người đã được cấp quyền vẫn có thể vô tình làm lộ dữ liệu nếu mặc định giao diện luôn hiển thị đầy đủ |
| **Biên tập/xóa khỏi bản xuất (redaction)** | Loại bỏ thông tin khỏi tài liệu hoặc bản dữ liệu được phát hành | Cần chắc chắn bản xuất không còn lớp văn bản, metadata hay nội dung gốc có thể khôi phục |
| **Ẩn bằng CSS, dấu chấm ở ô mật khẩu** | Giảm quan sát trực tiếp tại chỗ | Dữ liệu vẫn có thể nằm trong DOM, bộ nhớ trình duyệt hoặc phản hồi API |
| **Ẩn danh hóa thực sự** | Làm cho dữ liệu không còn liên kết được với một cá nhân theo ngữ cảnh và phương pháp phù hợp | Một chuỗi đã che vài ký tự vẫn có thể nhận diện được người, vì vậy không mặc nhiên là dữ liệu đã ẩn danh |

**Quy tắc cốt lõi:** masking chỉ là một lớp giảm phơi lộ. Không dùng trạng thái che trên giao diện để thay thế việc kiểm tra quyền ở máy chủ. Cũng không đồng nhất một giá trị đã che với dữ liệu vô hại: bốn chữ số cuối, tên miền email, địa điểm hoặc tổ hợp nhiều trường vẫn có thể giúp nhận diện một người.

## 3. Quyết định che trường nào, che bao nhiêu?

Trước khi chọn mẫu hiển thị, trả lời bốn câu hỏi: **Ai** đang sử dụng? **Để thực hiện việc gì**? **Mức thông tin tối thiểu** nào đủ cho thao tác? **Khi nào** được hiển thị đầy đủ và cần ghi nhận việc đó ra sao?

| Trường / ngữ cảnh | Cách hiển thị gợi ý | Khi nào cần xem đầy đủ? | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| Số điện thoại trong danh sách khách hàng | •••• 5678 | Nhân viên phụ trách xác minh liên hệ trong một yêu cầu hợp lệ | Tránh trả về số đầy đủ cho toàn bộ danh sách |
| Email trong danh sách | n•••@example.com, hoặc ẩn cả tên miền nếu không cần | Gửi thư, xác minh địa chỉ theo quy trình | Tên miền và vài ký tự đầu có thể vẫn làm lộ danh tính; không áp dụng một mẫu cho mọi trường hợp |
| Số tài khoản, thẻ thanh toán | Chỉ bốn chữ số cuối nếu nghiệp vụ cho phép | Quy trình chuyên biệt, quyền rất hạn chế | Không hiển thị mã bảo mật thẻ; tuân thủ yêu cầu áp dụng của hệ thống thanh toán |
| Mã định danh cá nhân / giấy tờ | Mã đã che hoặc trạng thái “Đã xác minh” | Tác vụ được cấp phép và có căn cứ phù hợp | Nếu chỉ cần biết đã xác minh, không cần hiển thị một phần mã |
| Ngày sinh | Năm sinh hoặc nhóm tuổi nếu đủ mục đích | Đối chiếu danh tính có kiểm soát | Kết hợp ngày sinh với dữ liệu khác có thể dẫn đến nhận diện |
| Địa chỉ | Quận/thành phố hoặc thông tin giao hàng được rút gọn | Giao hàng, hỗ trợ xử lý địa chỉ cụ thể | Không để địa chỉ chi tiết xuất hiện trong màn hình chia sẻ hoặc thông báo |
| Hồ sơ sức khỏe, dữ liệu đặc biệt nhạy cảm | Trạng thái khái quát hoặc không hiển thị | Chỉ trong quy trình chuyên môn có quyền rõ ràng | Không mặc định để lộ vài ký tự rồi cho rằng đã an toàn |

Các chuỗi trong bảng là **ví dụ thiết kế**, không phải chuẩn bắt buộc cho mọi loại dữ liệu. Mức che giấu phải được quyết định từ đánh giá mục đích, rủi ro tái nhận diện và quy định áp dụng. Không giữ lại số ký tự cố định chỉ vì giao diện “trông đẹp”; nếu nghiệp vụ không cần bốn số cuối thì nên ẩn toàn bộ.

Một chính sách hiển thị có thể mô tả bằng các điều kiện:

1. Người dùng có quyền xem **bản ghi** hay không?
2. Người dùng có cần biết **sự tồn tại hoặc trạng thái** của trường này hay không?
3. Nếu cần nhận biết, chỉ hiển thị **giá trị đã che** có đủ không?
4. Nếu phải xem đầy đủ, có **mục đích hợp lệ, quyền theo trường, thời hạn và dấu vết kiểm toán** không?

Ví dụ, nhân viên tổng đài có thể thấy số cuối của số điện thoại để phân biệt hai hồ sơ trùng tên. Người phụ trách một yêu cầu hỗ trợ cụ thể có thể được cấp khả năng xem đầy đủ trong phiên làm việc đó. Người quản trị hệ thống không mặc nhiên cần quyền xem dữ liệu khách hàng chỉ vì có quyền quản lý hạ tầng.

## 4. Thiết kế tương tác trong giao diện

### 4.1. Hiển thị mặc định ở mức tối thiểu

Ở trang danh sách, bảng tìm kiếm, kết quả xuất nhanh, bảng quản trị và hộp thông báo, ưu tiên giá trị đã che hoặc trạng thái tổng quát. Với dữ liệu rất nhạy cảm, ưu tiên “Có thông tin”, “Đã xác minh” hoặc không hiển thị gì nếu điều đó đủ cho thao tác.

Không đưa giá trị thật vào thuộc tính HTML ẩn, phần tử ngoài màn hình, tooltip, nhãn truy cập, thuộc tính data-* hay nội dung được che bằng CSS. Một phần tử hiển thị •••• 5678 nhưng có thuộc tính chứa số thật vẫn là một cách phơi lộ dữ liệu.

### 4.2. “Xem” phải là hành động có kiểm soát

Nếu thực sự cần xem dữ liệu đầy đủ:

- Nút **Xem số đầy đủ** chỉ xuất hiện hoặc khả dụng khi máy chủ xác nhận vai trò có quyền yêu cầu. Việc hiện nút không thay thế kiểm tra quyền của API.
- Khi nhấn, ứng dụng gửi một yêu cầu riêng tới máy chủ; máy chủ kiểm tra quyền, phạm vi bản ghi, mục đích sử dụng và điều kiện nghiệp vụ tại thời điểm đó.
- Khi được chấp thuận, giá trị có thể hiện trong thời gian ngắn, ví dụ 15 giây theo chính sách; có nút **Ẩn ngay** và tự ẩn khi rời bản ghi hoặc hết phiên.
- Ghi nhận sự kiện truy cập theo mức tối thiểu cần thiết: ai, khi nào, đối tượng nào, hành động và mã mục đích. **Không ghi giá trị gốc** vào nhật ký kiểm toán.
- Quy trình từ chối phải rõ ràng, không vô tình trả về dữ liệu thật trong thông báo lỗi.

Tự ẩn sau vài giây chỉ giảm rủi ro người khác nhìn thấy về sau. Nó không thể thu hồi ảnh chụp, dữ liệu đã sao chép, tiện ích mở rộng trình duyệt hoặc dữ liệu đã truy cập trước đó. Vì vậy, chức năng xem đầy đủ chỉ nên tồn tại khi có nhu cầu nghiệp vụ thực tế.

### 4.3. Tính nhất quán, minh bạch và khả năng truy cập

Người dùng cần phân biệt được “không có dữ liệu”, “không có quyền” và “dữ liệu đang được che”, nhưng không được nhận thêm thông tin vượt quyền. Dùng nhãn rõ ràng như **Số điện thoại (đã che)**, thay vì chỉ một chuỗi dấu sao gây khó hiểu.

Với người dùng trình đọc màn hình, nhãn nên thông báo “Số điện thoại đã che, kết thúc bằng năm sáu bảy tám” nếu việc đọc bốn số cuối là cần thiết. Đừng đặt nguyên số thật vào aria-label để “giúp đọc dễ hơn”. Nút Xem/Ẩn phải dùng phần tử button có thể thao tác bằng bàn phím và thông báo trạng thái phù hợp, tránh thay đổi bất ngờ làm người dùng mất ngữ cảnh.

Các thông báo giải thích việc xử lý dữ liệu nên giúp chủ thể dữ liệu hiểu dữ liệu nào được dùng, vì mục đích gì, được chia sẻ cho ai, thời hạn lưu giữ và cách thực hiện quyền của mình theo chính sách áp dụng. Masking trong UI là một biện pháp bảo vệ hỗ trợ các nguyên tắc đó, chứ không thay thế thông báo quyền riêng tư.

## 5. Kiến trúc đề xuất: che từ API, mở theo yêu cầu

~~~mermaid
flowchart TD
    A[Người dùng mở danh sách] --> B[API kiểm tra quyền xem bản ghi]
    B --> C[Trả trường đã che hoặc trạng thái tối thiểu]
    C --> D[UI hiển thị mặc định ở dạng che]
    D --> E{Có yêu cầu xem đầy đủ?}
    E -->|Không| F[Giữ nguyên dữ liệu đã che]
    E -->|Có| G[Endpoint riêng kiểm tra lại quyền và mục đích]
    G -->|Từ chối| H[Thông báo không được phép]
    G -->|Cho phép| I[Ghi sự kiện kiểm toán không chứa giá trị gốc]
    I --> J[Trả dữ liệu cần thiết với no-store]
    J --> K[UI hiển thị tạm thời rồi tự ẩn]
~~~

**Hợp đồng dữ liệu của API danh sách** có thể như sau:

~~~json
{
  "id": "customer-42",
  "displayName": "Nguyễn A",
  "maskedPhone": "•••• 5678",
  "canRequestPhoneReveal": true
}
~~~

Không kèm thêm trường phone, rawPhone hoặc profileFull trong phản hồi chỉ để giao diện tự che. Cờ canRequestPhoneReveal là một gợi ý cho UI, không phải bằng chứng đã được cấp quyền: endpoint mở dữ liệu **luôn** kiểm tra lại.

Endpoint xem đầy đủ nên tách khỏi endpoint danh sách. Ví dụ một yêu cầu POST tới đường dẫn /api/customers/:id/reveal-phone kèm mã mục đích công việc trong phần thân. Máy chủ phải kiểm soát xác thực, phân quyền theo bản ghi và trường, giới hạn tần suất, chống giả mạo yêu cầu khi dùng cookie phiên, thiết lập Cache-Control: no-store và xử lý ghi log an toàn. Không chuyển mục đích hoặc dữ liệu nhạy cảm vào URL nếu chúng có thể bị thu thập bởi access log và hệ thống theo dõi.

### 5.1. Ví dụ TypeScript ở máy chủ

Đoạn mã minh họa ranh giới trách nhiệm; customerRepository, policy và auditLog là các dịch vụ phải được triển khai tương ứng trong hệ thống thực tế.

~~~ts
type Customer = { id: string; phone: string; displayName: string };
type Actor = { id: string };

function maskPhone(rawPhone: string): string {
  const digits = rawPhone.replace(/\D/g, "");
  if (digits.length <= 4) return "••••";
  return "•••• " + digits.slice(-4);
}

async function getCustomerPreview(actor: Actor, id: string) {
  const customer: Customer | null = await customerRepository.findById(id);
  if (!customer || !(await policy.canReadCustomer(actor, customer))) {
    throw new NotFoundError();
  }

  return {
    id: customer.id,
    displayName: customer.displayName,
    maskedPhone: maskPhone(customer.phone),
    canRequestPhoneReveal: await policy.canRequestPhoneReveal(actor, customer)
  };
}

async function revealCustomerPhone(
  actor: Actor,
  id: string,
  purposeCode: string
) {
  const customer: Customer | null = await customerRepository.findById(id);
  if (!customer) throw new NotFoundError();
  if (
    !purposeCode ||
    !(await policy.canRevealPhone(actor, customer, purposeCode))
  ) {
    throw new ForbiddenError();
  }

  await auditLog.write({
    action: "customer.phone.reveal",
    actorId: actor.id,
    subjectId: customer.id,
    purposeCode
    // Không ghi số điện thoại thật.
  });

  // Controller trả response với Cache-Control: no-store,
  // chỉ trả dữ liệu thật sau khi toàn bộ kiểm tra đã thành công.
  return { phone: customer.phone };
}
~~~

Một vài chi tiết thiết kế quan trọng:

- Hàm maskPhone dùng định dạng cố định và bốn chữ số cuối để minh họa. Với số quá ngắn, nó che toàn bộ; quy tắc thực tế cần xét dữ liệu quốc tế, số máy nhánh, trường hợp không hợp lệ và nguy cơ trùng lặp.
- Phân quyền xem bản ghi và quyền mở một **trường** là hai quyết định khác nhau. Kiểm tra tại API là nguồn quyết định cuối cùng.
- Mọi đường trả dữ liệu khác như GraphQL, xuất CSV, in PDF, push notification, báo cáo và bộ nhớ đệm đều cần tuân thủ cùng chính sách tối thiểu hóa.
- Với quyền vừa bị thu hồi hoặc phiên hết hạn, yêu cầu xem mới phải bị chặn; màn hình đang mở cũng cần xử lý ẩn lại khi có tín hiệu phù hợp.

### 5.2. Ví dụ React: hiển thị tạm thời

Ở phía giao diện, thành phần dưới đây bắt đầu từ maskedPhone do máy chủ trả về; chỉ lấy số đầy đủ khi người dùng chủ động nhấn Xem. Ví dụ dùng thời hạn hiển thị 15 giây, không lưu vào localStorage hay sessionStorage.

~~~tsx
import { useEffect, useRef, useState } from "react";

type Props = {
  customerId: string;
  maskedPhone: string;
  canRequestPhoneReveal: boolean;
  purposeCode: string;
};

export function PhoneDisplay(props: Props) {
  const [revealed, setRevealed] = useState<{
    customerId: string;
    phone: string;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const request = useRef<AbortController | null>(null);
  const visiblePhone =
    props.canRequestPhoneReveal && revealed?.customerId === props.customerId
      ? revealed.phone
      : null;

  function hide() {
    request.current?.abort();
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    setRevealed(null);
    setLoading(false);
  }

  useEffect(() => {
    setRevealed(null);
    setError("");
    return () => {
      request.current?.abort();
      if (timer.current) clearTimeout(timer.current);
    };
  }, [props.customerId]);

  async function show() {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setError("");
    setLoading(true);

    try {
      const response = await fetch(
        "/api/customers/" + encodeURIComponent(props.customerId) + "/reveal-phone",
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ purposeCode: props.purposeCode }),
          cache: "no-store",
          signal: controller.signal
        }
      );
      if (!response.ok) throw new Error("Không thể xem dữ liệu");
      const body: { phone: string } = await response.json();
      if (controller.signal.aborted) return;
      setRevealed({ customerId: props.customerId, phone: body.phone });
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => setRevealed(null), 15000);
    } catch {
      if (!controller.signal.aborted) setError("Không thể xem số điện thoại.");
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  return (
    <div>
      <span aria-live="polite">
        Số điện thoại: {visiblePhone ?? props.maskedPhone}
      </span>
      {visiblePhone !== null ? (
        <button type="button" onClick={hide}>Ẩn ngay</button>
      ) : (
        <button
          type="button"
          onClick={show}
          disabled={!props.canRequestPhoneReveal || loading}
        >
          {loading ? "Đang kiểm tra…" : "Xem số đầy đủ"}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
~~~

**Lưu ý triển khai:** ứng dụng thực tế cần tích hợp cơ chế CSRF tương thích với cách xác thực của hệ thống, kiểm thử việc chuyển bản ghi/đổi người dùng/hết phiên trong lúc yêu cầu đang chạy, và tránh để component giữ dữ liệu đầy đủ lâu hơn chính sách. Khi nút Xem bị từ chối, UI không nên tiết lộ chi tiết tài khoản hay vai trò ngoài mức được phép.

## 6. Các bề mặt rò rỉ thường bị bỏ sót

| Bề mặt | Tình huống lỗi | Biện pháp thiết kế |
| --- | --- | --- |
| API / Network | Danh sách trả số đầy đủ rồi React che bằng dấu sao | Server chỉ trả giá trị đã che; yêu cầu riêng cho dữ liệu đầy đủ |
| DOM, thuộc tính HTML, state | Dữ liệu thật nằm trong input ẩn, data attribute, store toàn cục | Không đưa dữ liệu thật xuống trình duyệt trước thời điểm cần; hạn chế thời gian lưu trong state |
| Log, analytics, công cụ theo dõi lỗi | Ghi request/response, biến state, giá trị form hoặc sự kiện mở dữ liệu | Lọc trường nhạy cảm; ghi mã trường và mã mục đích thay vì giá trị |
| Thông báo, email, push | Gửi kèm số điện thoại/địa chỉ đầy đủ tới thiết bị khóa màn hình | Thông báo tối thiểu, không sao chép nguyên văn dữ liệu nhạy cảm |
| Clipboard, xuất file, in | Nút Sao chép/Xuất tải lấy giá trị gốc dù trên màn hình đã che | Mặc định xuất giá trị đã che; yêu cầu quyền riêng cho bản xuất đầy đủ |
| Cache, lịch sử và lưu cục bộ | Phản hồi đầy đủ bị lưu trong browser cache, service worker hoặc storage | Thiết lập no-store, kiểm soát cache tầng trung gian, không lưu bí mật dài hạn tại trình duyệt |
| Ảnh chụp và chia sẻ màn hình | Thông tin thật xuất hiện khi họp hoặc trình chiếu | Che mặc định, tự ẩn, chế độ chia sẻ màn hình khi phù hợp, hướng dẫn thao tác an toàn |
| Tìm kiếm và bộ lọc | Kết quả hoặc autocomplete làm lộ các trường người dùng chưa được quyền xem | Áp quyền trước khi tra cứu và trả kết quả, tránh gợi ý tiết lộ từng ký tự |
| Giao diện di động / responsive | Cột bị ẩn trên desktop nhưng lộ ở modal/tooltip mobile | Kiểm thử cùng chính sách trên mọi breakpoint, trạng thái và thiết bị |

**Không coi masking là phòng vệ trước người đã kiểm soát thiết bị đầu cuối**. Nếu người xem có quyền truy cập giá trị đầy đủ, họ có thể ghi chép hoặc chụp lại nó. Mục tiêu khả thi là giảm cơ hội truy cập không cần thiết, giảm lộ lọt vô ý và hỗ trợ truy vết các lần xem dữ liệu có kiểm soát.

## 7. Thiết kế Privacy by Design cho toàn bộ vòng đời

Masking là quyết định ở bước **sử dụng và trình bày**, nhưng hiệu quả phụ thuộc những quyết định trước và sau bước này.

1. **Xác định mục đích trước khi thu thập.** Không thu thập ngày sinh đầy đủ nếu chỉ cần xác nhận người dùng đủ tuổi; không thu thập mã giấy tờ chỉ để hiển thị trạng thái “đã xác minh”.
2. **Tối thiểu hóa truy vấn và API.** Trả trường đã che hoặc trạng thái cần thiết. Tránh tải trước toàn bộ hồ sơ chỉ vì giao diện có thể có nút Xem.
3. **Bảo vệ lưu trữ và truyền tải.** Áp dụng mã hóa, quyền truy cập, quản lý khóa và chính sách dữ liệu phù hợp. Masking trên màn hình không bảo vệ dữ liệu trong cơ sở dữ liệu.
4. **Kiểm soát chia sẻ.** Xác định rõ các vai trò, nhà cung cấp dịch vụ, tích hợp và bản xuất được phép nhận mức dữ liệu nào. Bản sao phục vụ kiểm thử/báo cáo cần quy tắc che, giả lập hoặc biên tập phù hợp.
5. **Giới hạn lưu giữ và xử lý yêu cầu.** Khi hết mục đích lưu giữ hoặc có yêu cầu thực hiện quyền hợp lệ, cần xử lý tại hệ thống nguồn, bản sao, bản xuất và quy trình liên quan theo chính sách; thay số bằng dấu sao trên UI không đồng nghĩa dữ liệu đã được xóa.
6. **Đánh giá tác động quyền riêng tư khi rủi ro cao.** Xem xét khả năng tái nhận diện từ các trường còn lộ, số lượng người có thể sử dụng nút Xem, đường dữ liệu qua dịch vụ bên thứ ba và hậu quả khi ảnh chụp hoặc bản xuất bị lộ.

Một thiết kế tốt nên có tài liệu quyết định hiển thị: tên trường, mục đích, người được xem, mẫu che, trường hợp mở đầy đủ, thời gian hiển thị, kênh xuất, chính sách log, thời hạn lưu và người chịu trách nhiệm phê duyệt thay đổi.

## 8. Tình huống thực hành

**Bối cảnh:** trang hỗ trợ khách hàng hiển thị 50 kết quả tìm kiếm. Mỗi hàng gồm tên, email, điện thoại và trạng thái yêu cầu. Nhân viên chỉ cần xác định đúng khách hàng trước khi mở một phiếu hỗ trợ.

**Thiết kế ban đầu:**

- Endpoint tìm kiếm trả về cả email và số điện thoại đầy đủ cho 50 hồ sơ.
- React che một phần các chuỗi, nhưng dữ liệu đầy đủ vẫn có trong tab Network và store.
- Khi xuất CSV, hệ thống xuất mọi trường gốc.
- Mỗi lần mở trang có log chứa toàn bộ response để tiện gỡ lỗi.

**Thiết kế cải tiến:**

1. Endpoint danh sách chỉ trả các định danh nghiệp vụ cần thiết, email/số điện thoại đã che và trạng thái yêu cầu; truy vấn phải tôn trọng quyền xem bản ghi.
2. Nút Xem số đầy đủ chỉ dành cho người được giao phiếu phù hợp; API riêng kiểm tra quyền và mục đích tại thời điểm yêu cầu.
3. Dữ liệu hiển thị đầy đủ tự ẩn và không đi vào analytics, storage hoặc log. Thông báo lỗi không in dữ liệu gốc.
4. Xuất CSV mặc định dùng giá trị đã che; tác vụ xuất đầy đủ có quyền riêng, phạm vi rõ và kiểm toán.
5. Kiểm tra lại mẫu che: nếu email ở công ty nhỏ có thể chỉ ra cá nhân thì giảm số ký tự lộ hoặc ẩn toàn bộ.

**Câu hỏi tự suy ngẫm:** nếu hai khách hàng cùng có bốn số cuối điện thoại 5678, liệu UI còn đủ thông tin để phân biệt mà không phải mở cả hai số đầy đủ? Có thể thêm mã hồ sơ không nhạy cảm, thời điểm tạo yêu cầu hoặc trạng thái xử lý thay vì làm lộ thêm dữ liệu cá nhân.

## 9. Checklist kiểm thử trước khi phát hành

| Nhóm kiểm thử | Điều kiện đạt |
| --- | --- |
| Mặc định | Người chỉ có quyền xem danh sách không nhận được giá trị đầy đủ trong JSON, HTML, DOM, state khởi tạo hoặc bản xuất |
| Phân quyền | Gọi trực tiếp endpoint xem đầy đủ khi không có quyền hoặc sai đối tượng bị từ chối tại server, kể cả tự sửa id và purposeCode |
| Mục đích | Yêu cầu xem không có mục đích hợp lệ bị từ chối; những điều kiện nghiệp vụ cần thiết được kiểm tra ở server |
| Thời gian | Sau khi ẩn, chuyển hồ sơ, hết phiên hoặc hết thời hạn, UI không còn hiển thị giá trị đã mở |
| Nhật ký | Log HTTP, analytics, lỗi, audit, console và hệ thống giám sát không ghi dữ liệu gốc |
| Kênh phụ | CSV, PDF, in, thông báo, tooltip, mobile và trợ năng tuân thủ cùng nguyên tắc hiển thị |
| Định dạng | Chuỗi rỗng, quá ngắn, có dấu phân cách, số quốc tế, ký tự Unicode và dữ liệu sai định dạng không làm lộ thêm thông tin |
| Tái nhận diện | Kiểm tra khả năng kết hợp phần còn lộ với các cột khác để suy ra danh tính |
| Minh bạch | Nhãn và hướng dẫn giúp người dùng hiểu trường đang được che và vì sao cần thao tác xem đầy đủ |

Một kiểm thử quan trọng là dùng tài khoản chỉ có quyền xem danh sách, mở Developer Tools, xem phản hồi Network và thử gọi endpoint xem đầy đủ trực tiếp. Nếu dữ liệu thật đã nằm trong phản hồi danh sách, việc các ký tự trên màn hình trông như đã được che không đủ để kết luận thiết kế an toàn.

## 10. Ghi nhớ

- **Che ở nguồn trả dữ liệu:** ưu tiên API cung cấp giá trị đã che theo mục đích và quyền; đừng chỉ dùng CSS hoặc xử lý chuỗi sau khi dữ liệu thật đã xuống browser.
- **Mở dữ liệu có chủ đích:** yêu cầu riêng, kiểm tra quyền phía server, hiển thị ngắn hạn và kiểm toán không chứa giá trị nhạy cảm.
- **Masking không tương đương mã hóa, ẩn danh hóa hay xóa:** từng biện pháp giải quyết một rủi ro khác nhau và cần phối hợp.
- **Tính đến toàn bộ vòng đời:** thu thập tối thiểu, sử dụng minh bạch, chia sẻ có kiểm soát, lưu giữ có giới hạn và xử lý quyền của chủ thể dữ liệu.
- **Đánh giá cả trải nghiệm và rủi ro:** che quá ít gây lộ dữ liệu, che quá nhiều có thể khiến người dùng tìm đường vòng; thiết kế đúng giúp hoàn thành công việc với lượng dữ liệu cá nhân ít nhất.
