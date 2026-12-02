# Hỗ trợ dry-run khi action có thể mô phỏng an toàn

## Mục tiêu học tập

Sau bài học thuộc chương **Custom actions** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích dry-run của Scaffolder dùng để xem trước kết quả workflow mà không tạo thay đổi thật ở hệ thống đích.
2. Phân biệt kiểm tra cú pháp template, Template Editor dry-run, dry-run của từng custom action và một lần chạy Scaffolder thật.
3. Xác định action nào có thể mô phỏng an toàn, action nào cần dùng API plan/validate và action nào không nên tham gia dry-run.
4. Bật hỗ trợ dry-run bằng thuộc tính supportsDryRun và xử lý cờ ctx.isDryRun trong handler.
5. Trả về output giả lập có chủ đích để các bước tiếp theo có thể kiểm tra luồng dữ liệu.
6. Viết unit test chứng minh nhánh dry-run không gọi API tạo, sửa hoặc xóa tài nguyên.
7. Phân quyền endpoint dry-run, bảo vệ secrets, ghi audit và điều tra kết quả mô phỏng.

## 1. Vì sao custom action cần dry-run?

Trong developer portal DEVOPS_BACKSTAGE, Software Templates và Scaffolder giúp developer tự tạo repository, đăng ký Component, cấp namespace, tạo pipeline hoặc yêu cầu hạ tầng. Những action này thường tương tác với GitHub, GitLab, Kubernetes, cloud provider hoặc API nội bộ.

Trước khi cho phép workflow chạy thật, Platform Engineering cần biết:

- Form có thu thập đúng dữ liệu không?
- Placeholder trong skeleton có được render đúng không?
- Action nhận đúng input và tạo output như dự kiến không?
- Các step có truyền dữ liệu đúng cho nhau không?
- Repository, namespace hoặc cấu hình sẽ được tạo ở đâu?
- Có bước nào vô tình tác động lên production không?

**Dry-run** cho phép kiểm tra workflow và xem trước những kết quả mà action hỗ trợ mô phỏng. Ví dụ, action có thể báo rằng nó sẽ tạo namespace payments-dev cho Group Payments, nhưng không gọi API để tạo namespace thật.

Đây là khả năng opt-in ở cấp action. Backstage không thể tự suy ra một hàm tùy chỉnh có an toàn hay không. Người viết action phải chủ động thiết kế nhánh mô phỏng và chứng minh nhánh đó không gây side effect.

## 2. Phân biệt các cách kiểm tra template

Không phải mọi thao tác mang tên dry-run đều thực hiện cùng một việc.

| Cách kiểm tra | Dùng để làm gì? | Có chạy action không? | Có tạo thay đổi ở hệ thống đích? |
| --- | --- | --- | --- |
| Kiểm tra YAML/schema | Phát hiện template sai cú pháp hoặc không hợp lệ | Không | Không |
| CLI template dry-run | Kiểm tra file template cục bộ và dữ liệu đầu vào | Không thực thi workflow action | Không |
| Template Editor | Render template, xem file kết quả và log của action hỗ trợ dry-run | Có, với action đã opt-in | Không nếu action thực hiện đúng hợp đồng dry-run |
| API /v2/dry-run | Gửi inline template và nhận kết quả mô phỏng đồng bộ | Có, với action hỗ trợ dry-run | Không nếu action thực hiện đúng hợp đồng dry-run |
| Task chạy thật | Thực thi workflow theo cấu hình production | Có | Có thể có |

### 2.1. CLI chỉ kiểm tra template

Scaffolder CLI có lệnh:

~~~bash
yarn backstage-cli template dry-run ./template.yaml --value name=my-app
~~~

Có thể truyền nhiều giá trị bằng cách lặp lại tùy chọn value. Dùng dấu gạch ngang làm file đầu vào nếu muốn đọc template từ standard input:

~~~bash
cat template.yaml | yarn backstage-cli template dry-run - --value name=my-app
~~~

Trên PowerShell có thể dùng Get-Content thay cho cat:

~~~powershell
Get-Content template.yaml | yarn backstage-cli template dry-run - --value name=my-app
~~~

Lệnh này đọc và kiểm tra template, in kết quả JSON và trả exit code 1 nếu YAML không hợp lệ. Nó hữu ích trong local development hoặc CI để chặn template sai cú pháp trước khi merge. Nó không gọi các action publish/provision để tạo bản mô phỏng hệ thống đích.

### 2.2. Template Editor chạy workflow ở chế độ dry-run

Backstage có Template Editor tại đường dẫn mặc định:

~~~text
/create/edit
~~~

Template Editor có thể:

- Load một thư mục template trên máy developer.
- Xem và chỉnh form parameters để thử trải nghiệm nhập liệu.
- Thử các custom field extension đã cài.
- Chạy template ở chế độ dry-run.
- Xem file system results và log của từng action trong bảng kết quả.

Khi load một template từ Catalog rồi chỉnh form trong Template Editor, thay đổi chỉ phục vụ thử nghiệm và không tự ghi ngược vào template gốc. Sau khi kiểm tra, hãy cập nhật file template.yaml trong repository nguồn bằng pull request như quy trình bình thường.

### 2.3. API dry-run

Scaffolder backend cung cấp endpoint đồng bộ:

~~~text
POST /api/scaffolder/v2/dry-run
~~~

Đường dẫn đầy đủ phụ thuộc backend.baseUrl và plugin base path của ứng dụng. Endpoint nhận inline template, values, secrets và directory contents; kết quả trả về log, trạng thái step, file được tạo và output.

Khác với tạo task thật, endpoint này phục vụ việc mô phỏng một template ngay trong request. Nó phù hợp cho Template Editor hoặc công cụ kiểm thử tích hợp muốn xem kết quả trước khi tạo task production.

### 2.4. Dry-run không phải unit test

Dry-run kiểm tra sự phối hợp của template và action trong môi trường Backstage đang chạy. Unit test vẫn cần để xác minh nhánh logic của action, input validation, output và việc không gọi API ghi dữ liệu.

Một dry-run thành công không chứng minh mọi hệ thống đích đều sẵn sàng, credential production hợp lệ hoặc deployment sẽ thành công. Hãy dùng đúng loại kiểm thử cho từng câu hỏi.

## 3. Hợp đồng dry-run của một custom action

Một custom action được tạo bằng createTemplateAction. Để cho phép Scaffolder gọi handler trong dry-run, thêm:

~~~ts
supportsDryRun: true
~~~

Bên trong handler, kiểm tra:

~~~ts
if (ctx.isDryRun) {
  // Trả kết quả mô phỏng và kết thúc trước side effect.
  return;
}
~~~

Hai phần này có vai trò khác nhau:

- supportsDryRun khai báo action có cung cấp hành vi mô phỏng an toàn.
- ctx.isDryRun cho handler biết lần gọi hiện tại đang ở chế độ dry-run.

Action chỉ nên khai báo supportsDryRun khi handler thực sự phân biệt hai chế độ và nhánh mô phỏng không thực hiện thay đổi bên ngoài. Việc thêm thuộc tính này mà không xử lý ctx.isDryRun có thể khiến action chạy logic thật trong lúc người dùng tưởng họ đang preview.

Action không opt-in không cung cấp hợp đồng mô phỏng. Không dựa vào dry-run để giả định một action bất kỳ đã được vô hiệu hóa side effect. Hãy kiểm tra trạng thái step trong kết quả và thiết kế template sao cho action không hỗ trợ được xử lý rõ ràng.

### 3.1. Quy tắc đặt nhánh dry-run ở đầu handler

Với action có khả năng tạo hoặc sửa tài nguyên, hãy xử lý dry-run trước đoạn gọi API ghi dữ liệu:

~~~ts
async handler(ctx) {
  validateInput(ctx.input);

  if (ctx.isDryRun) {
    ctx.logger.info('Dry run: request validated; no resource was created');
    return;
  }

  await client.createResource(ctx.input);
}
~~~

Có thể thực hiện kiểm tra thuần hoặc truy vấn read-only trước nhánh này nếu điều đó an toàn và cần thiết. Tuy nhiên, không được gọi create/update/delete, gửi email, mở PR, publish repository hoặc deploy trước khi kiểm tra cờ dry-run.

### 3.2. Không mô phỏng bằng cách tạo thật rồi xóa

Không nên gọi API tạo tài nguyên rồi xóa ngay sau đó để tạo cảm giác dry-run. Cách làm này vẫn tạo side effect: webhook có thể kích hoạt, audit event được phát, người dùng khác có thể nhìn thấy tài nguyên, chi phí có thể phát sinh hoặc cleanup có thể thất bại.

Nếu hệ thống đích có API plan, validate, preview hoặc dry-run riêng, hãy gọi API đó. Nếu không có, hãy tạo kết quả mô phỏng cục bộ từ input và quy tắc đã biết, rồi ghi rõ phần nào chưa được kiểm chứng với hệ thống đích.

## 4. Phân loại action theo mức độ an toàn

Trước khi bật supportsDryRun, hãy phân loại những thao tác mà action thực hiện.

| Loại action | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Thuần, không side effect | Chuẩn hóa tên, tính URL, render nội dung | Có thể hỗ trợ dry-run trực tiếp |
| Chỉ đọc | Đọc Catalog entity, kiểm tra project hoặc namespace tồn tại | Có thể hỗ trợ nếu truy vấn không gây thay đổi và quyền đọc phù hợp |
| Có API preview/plan | Terraform plan, Kubernetes server-side dry-run, API validate | Dùng preview API của hệ thống đích và mô tả giới hạn |
| Ghi tài nguyên | Tạo repository, namespace, cloud resource | Chỉ hỗ trợ nếu nhánh dry-run không gọi API ghi và trả output giả lập |
| Xóa hoặc thay đổi trạng thái | Xóa repo, rotate credential, cập nhật production | Mặc định không bật nếu không có preview an toàn được hệ thống đích hỗ trợ |
| Gửi thông báo | Email, chat message, webhook event | Không gửi thật trong dry-run; dùng log mô phỏng |
| Tác động không thể đảo ngược | Phát hành package, thanh toán, cấp quyền production | Không hỗ trợ nếu không có cơ chế preview chính thức |

Một action có thể vừa đọc vừa ghi. Ví dụ ensureNamespace có thể đọc namespace hiện tại rồi tạo nếu chưa tồn tại. Trong dry-run, action có thể thực hiện bước đọc để báo namespace đã có hay chưa, nhưng phải bỏ qua lệnh tạo.

### 4.1. Đặt ranh giới giữa preview và validation

Hai kết quả cần phân biệt:

- **Validated:** input hợp lệ theo schema và quy tắc cục bộ.
- **Would change:** nếu chạy thật, action dự kiến sẽ tạo hoặc cập nhật tài nguyên nào.

Nếu action không truy cập hệ thống đích, đừng ghi rằng tài nguyên chắc chắn chưa tồn tại hoặc chắc chắn sẽ tạo thành công. Hãy diễn đạt kết quả là dự kiến dựa trên dữ liệu đầu vào.

## 5. Ví dụ custom action mô phỏng tạo namespace

Giả sử Platform team có API tạo namespace cho các môi trường developer. Action thật gọi client.ensureExists; nhánh dry-run chỉ ghi log và trả output dự kiến.

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type NamespaceClient = {
  ensureExists(input: {
    name: string;
    owner: string;
  }): Promise<{ name: string }>;
};

export const createNamespaceAction = (client: NamespaceClient) =>
  createTemplateAction({
    id: 'acme:namespace:ensureExists',
    description: 'Ensures a developer namespace exists',
    supportsDryRun: true,
    schema: {
      input: {
        name: z =>
          z
            .string()
            .min(1)
            .regex(/^[a-z0-9-]+$/),
        owner: z => z.string().min(1),
      },
      output: {
        namespace: z => z.string(),
        preview: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const { name, owner } = ctx.input;

      if (ctx.isDryRun) {
        ctx.logger.info(
          'DRY RUN: would ensure namespace ' + name + ' for ' + owner,
        );
        ctx.output('namespace', name);
        ctx.output('preview', true);
        return;
      }

      const namespace = await client.ensureExists({ name, owner });
      ctx.output('namespace', namespace.name);
      ctx.output('preview', false);
    },
  });
~~~

Phần quan trọng là lệnh client.ensureExists chỉ nằm sau nhánh dry-run. Trong chế độ mô phỏng, action trả tên namespace dự kiến và đánh dấu preview=true. Trong lần chạy thật, action gọi API và trả tên do hệ thống đích xác nhận với preview=false.

Output giả lập hữu ích khi step sau cần kiểm tra biểu thức hoặc hiển thị summary. Nhưng các step tiếp theo cũng phải hỗ trợ dry-run. Không truyền namespace giả vào một action deploy thật hoặc một API ghi dữ liệu khác.

### 5.1. Dùng output mô phỏng một cách nhất quán

Nếu action trả output trong cả hai chế độ, hãy giữ cùng kiểu dữ liệu để template có thể tham chiếu:

| Output | Dry-run | Chạy thật |
| --- | --- | --- |
| namespace | Tên dự kiến từ input | Tên namespace do API trả về |
| preview | true | false |

Không trả ID giả có vẻ giống ID production nếu downstream có thể nhầm nó với resource thật. Nếu cần trả ID giả để test biểu thức, hãy đánh dấu preview=true và chỉ dùng ID đó trong các bước cũng có hỗ trợ dry-run.

## 6. Dùng action dry-run trong Template

Template có thể gọi custom action như action thông thường. Không cần thêm một parameter dryRun riêng nếu mục đích là dùng cơ chế dry-run của Scaffolder:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: developer-namespace
  title: Tạo namespace developer
spec:
  owner: group:default/platform
  type: infrastructure
  parameters:
    - title: Thông tin namespace
      required:
        - name
        - owner
      properties:
        name:
          title: Namespace
          type: string
        owner:
          title: Owner Group
          type: string
  steps:
    - id: ensureNamespace
      name: Kiểm tra hoặc tạo namespace
      action: acme:namespace:ensureExists
      input:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
  output:
    text:
      - title: Kết quả namespace
        content: |
          Namespace: ${{ steps.ensureNamespace.output.namespace }}
          Preview: ${{ steps.ensureNamespace.output.preview }}
~~~

Khi mở Template Editor và chạy dry-run, action trả output mô phỏng. Khi developer bấm Create trong luồng chạy thật, action gọi API và thực hiện thao tác.

### 6.1. Không tự tạo parameter dryRun để thay thế cơ chế chuẩn

Một số template cũ có parameter boolean tên dryRun rồi dùng if để bỏ qua publish step. Cách này là logic riêng của template; nó không thay thế ctx.isDryRun và supportsDryRun.

Parameter dryRun có thể vẫn hữu ích cho nghiệp vụ, chẳng hạn người dùng chọn chỉ tạo plan thay vì deploy. Nhưng không dùng nó như biện pháp bảo vệ chung vì người dùng có thể truyền giá trị khác, template có thể quên điều kiện ở một step hoặc custom action vẫn thực hiện side effect.

Nếu cần lựa chọn plan/apply ở production, hãy định nghĩa permission, approval và hành vi của hai chế độ rõ ràng. Dry-run của Scaffolder vẫn là một cơ chế preview riêng.

## 7. Một ví dụ có sẵn từ Backstage

GitLab Scaffolder module có action gitlab:group:ensureExists hỗ trợ dry-run. Trong nhánh ctx.isDryRun, action không gọi API tạo group mà trả groupId giả lập là 42 rồi kết thúc.

Ví dụ này cho thấy output mô phỏng có thể giúp template tiếp tục kiểm tra biểu thức phụ thuộc step output. Giá trị 42 chỉ là dữ liệu preview; không được xem là ID group thật hoặc dùng để gọi một action ghi dữ liệu trong hệ thống đích.

Một số built-in actions khác có thể có hỗ trợ dry-run riêng, số khác thì không. Hãy kiểm tra action documentation, source/schema và danh sách action đã cài của phiên bản Backstage đang chạy. Không suy luận mọi action cùng module đều hỗ trợ chỉ vì một action trong module có hỗ trợ.

## 8. Kiểm thử nhánh dry-run của action

Unit test phải chứng minh action không gọi phương thức ghi dữ liệu khi ctx.isDryRun=true. Đồng thời cần xác minh output mô phỏng và nhánh chạy thật.

Ví dụ kiểm thử:

~~~ts
it('does not create a namespace during dry run', async () => {
  const client = {
    ensureExists: jest.fn(),
  };
  const action = createNamespaceAction(client);
  const output = jest.fn();

  const ctx = {
    ...mockContext,
    isDryRun: true,
    input: {
      name: 'payments-dev',
      owner: 'group:default/payments',
    },
    output,
  };

  await action.handler(ctx);

  expect(client.ensureExists).not.toHaveBeenCalled();
  expect(output).toHaveBeenCalledWith('namespace', 'payments-dev');
  expect(output).toHaveBeenCalledWith('preview', true);
});
~~~

Bổ sung test cho lần chạy thật:

~~~ts
it('creates the namespace outside dry run', async () => {
  const client = {
    ensureExists: jest.fn().mockResolvedValue({ name: 'payments-dev' }),
  };
  const action = createNamespaceAction(client);
  const output = jest.fn();

  const ctx = {
    ...mockContext,
    isDryRun: false,
    input: {
      name: 'payments-dev',
      owner: 'group:default/payments',
    },
    output,
  };

  await action.handler(ctx);

  expect(client.ensureExists).toHaveBeenCalledWith({
    name: 'payments-dev',
    owner: 'group:default/payments',
  });
  expect(output).toHaveBeenCalledWith('preview', false);
});
~~~

### 8.1. Các trường hợp nên kiểm thử

- Input không hợp lệ bị từ chối trước khi gọi client.
- Dry-run không gọi bất kỳ hàm create/update/delete nào.
- Dry-run trả output có cùng schema với lần chạy thật.
- Output giả lập được đánh dấu preview.
- Lần chạy thật gọi client đúng một lần với input đã validate.
- Client lỗi thì action phát lỗi phù hợp, không giả báo thành công.
- Log không chứa token, mật khẩu hoặc secret.
- Action hỗ trợ dry-run có test riêng cho cả nhánh true và false.

Nếu action có nhiều API call, hãy mock tất cả client method có thể ghi dữ liệu và xác minh không method nào được gọi trong dry-run. Chỉ kiểm tra một hàm create chính có thể bỏ sót side effect phụ như gửi event hoặc cấp credential.

## 9. Kiểm thử Template Editor và toàn workflow

Sau unit test, hãy chạy Template Editor để kiểm tra các action kết hợp với nhau.

### Bước 1 — Load template directory

Mở /create/edit, chọn Load Template Directory và trỏ tới thư mục chứa template.yaml cùng skeleton. Kiểm tra template được parse và form hiển thị đúng.

### Bước 2 — Nhập dữ liệu thử

Dùng giá trị sandbox, ví dụ:

~~~yaml
name: payments-dev
owner: group:default/payments
region: ap-southeast-1
~~~

Không dùng credential production hoặc secret thật chỉ để kiểm tra form. Nếu action cần secret cho một truy vấn read-only, hãy dùng credential thử nghiệm có phạm vi nhỏ.

### Bước 3 — Chạy dry-run

Bấm Create trong Template Editor. Kiểm tra bảng Dry-run result:

- File được render có đúng tên và nội dung không?
- Các step được chạy, bỏ qua hoặc báo lỗi có đúng không?
- Log có mô tả dự kiến và không làm lộ dữ liệu nhạy cảm không?
- Output mô phỏng có đúng kiểu và giá trị không?
- Có action nào bất ngờ gọi hệ thống đích không?

### Bước 4 — Kiểm tra downstream step

Nếu step A trả output giả lập cho step B, xác minh B cũng đang ở nhánh dry-run và không dùng giá trị giả để tạo resource thật. Thử cả trường hợp A trả lỗi hoặc không có output để đảm bảo workflow dừng theo cách dễ hiểu.

### Bước 5 — Chạy thật trong môi trường sandbox

Sau khi dry-run đạt, chạy task thật với namespace, repository hoặc project thử nghiệm. Kiểm tra side effect thực tế trên hệ thống đích, rồi so sánh với kết quả preview. Đây là bước xác minh hành vi thực; dry-run không thay thế nó.

## 10. Phân quyền cho dry-run

Dry-run vẫn là một hoạt động của Scaffolder và cần được kiểm soát. Đặc biệt, inline template dry-run cho phép client gửi template và values trực tiếp tới backend.

Permission Framework cung cấp:

| Permission | Vai trò |
| --- | --- |
| templateDryRunPermission | Kiểm soát ai được gửi inline template dry-run |
| taskCreatePermission | Cần cho request dry-run trực tiếp tới endpoint |
| actionExecutePermission | Vẫn kiểm tra từng action được thực thi trong dry-run |

Permission templateDryRunPermission áp dụng cho endpoint /v2/dry-run và action backend scaffolder:dry-run-template. Backend action gọi cùng endpoint với credentials của caller. Không cấp quyền dry-run rộng hơn quyền chạy action nếu action có thể đọc dữ liệu nhạy cảm hoặc thực hiện truy vấn có chi phí.

Ví dụ policy giới hạn inline dry-run cho một người dùng:

~~~ts
import { templateDryRunPermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';

if (isPermission(request.permission, templateDryRunPermission)) {
  return {
    result: user?.info.userEntityRef === 'user:default/alice'
      ? AuthorizeResult.ALLOW
      : AuthorizeResult.DENY,
  };
}
~~~

Đây là nhánh minh họa bên trong PermissionPolicy.handle; cần giữ các nhánh xử lý permission khác của policy hiện tại. Thay user:default/alice bằng quy tắc Group hoặc service identity phù hợp với tổ chức.

### 10.1. Kiểm soát step và action nhạy cảm

Scaffolder còn có thể phân quyền đọc parameters, steps và thực thi action. Điều này quan trọng vì dry-run không nên trở thành cách xem thông tin nội bộ hoặc gọi action mà người dùng không được phép sử dụng.

- Dùng actionExecutePermission để giới hạn action.
- Dùng templateParameterReadPermission để ẩn parameter nhạy cảm.
- Dùng templateStepReadPermission để kiểm soát step.
- Giới hạn ai có thể gửi inline template dry-run.
- Giới hạn quyền truy cập Template entity và nguồn Catalog chứa template.

Dry-run không bỏ qua permission check của action.

## 11. Secrets, logs và audit

Dry-run vẫn có thể xử lý input nhạy cảm nếu template hoặc client gửi chúng. Không log toàn bộ ctx.input để tiện debug.

Một số điểm cần lưu ý:

- Default environment secrets không được đưa vào action input trong luồng dry-run hiện hành.
- Task secrets được gửi tường minh vẫn có thể được truyền vào action; không giả định tất cả secrets đều bị loại bỏ.
- Không gọi ctx.output với token, password, private key hoặc secret.
- Log chỉ nên chứa tên resource, owner ref, trạng thái validation và thông tin preview không nhạy cảm.
- Dùng credential sandbox/read-only nếu cần gọi API kiểm tra.
- Không ghi secret vào file preview, task output hoặc audit payload.

Scaffolder phát audit event cho dry-run. Các event liên quan được đánh dấu meta.isDryLog=true; event execute ghi nhận việc bắt đầu/kết thúc task thật không phát sinh trong dry-run. Điều này giúp phân biệt preview với thao tác thực khi điều tra audit trail.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Action không chạy trong dry-run | Action không khai báo supportsDryRun | Kiểm tra action definition và trạng thái step |
| ctx.isDryRun không true | Action chưa opt-in hoặc đang chạy task thật | Kiểm tra supportsDryRun và loại endpoint được gọi |
| Dry-run vẫn tạo resource | Nhánh kiểm tra nằm sau API write hoặc một side effect phụ không được chặn | Đưa guard lên đầu handler và mock toàn bộ write methods |
| Output step sau bị thiếu | Nhánh dry-run return mà không gọi ctx.output | Trả output giả lập đúng schema |
| Step sau dùng ID giả để tạo resource thật | Downstream action không có nhánh dry-run hoặc phụ thuộc output chưa đánh dấu preview | Propagate trạng thái preview và bảo vệ từng action |
| Template Editor không load local directory | Trình duyệt không hỗ trợ File System Access API hoặc quyền truy cập file bị từ chối | Dùng trình duyệt tương thích và cấp quyền thư mục |
| CLI dry-run thành công nhưng Template Editor thất bại | CLI chỉ validate file; action/schema/runtime có thể lỗi | Chạy Template Editor và xem log action |
| API trả 403 | Thiếu templateDryRunPermission, taskCreatePermission hoặc actionExecutePermission | Kiểm tra policy và identity caller |
| Action không thấy secret trong dry-run | Environment secrets bị loại khỏi input hoặc task secret chưa được gửi | Dùng dữ liệu giả, kiểm tra secret schema và request |
| Log lộ thông tin nhạy cảm | Handler ghi toàn bộ input hoặc response từ hệ thống đích | Mask/redact dữ liệu và chỉ log field an toàn |
| Preview báo thành công nhưng chạy thật thất bại | Preview không kiểm chứng quyền, quota hoặc trạng thái thật của hệ thống đích | Chạy sandbox test và kiểm tra API/credential thực tế |

### 12.1. Dry-run không trả output

Nếu nhánh ctx.isDryRun return ngay mà không gọi ctx.output, biểu thức step sau tham chiếu output đó sẽ nhận giá trị rỗng hoặc undefined. Hãy quyết định output nào có thể mô phỏng hợp lý và trả cùng kiểu với output thật.

Nếu không thể tạo output giả có ý nghĩa, hãy để workflow kết thúc ở bước đó hoặc thiết kế step tiếp theo có điều kiện. Không tạo ID giả ngẫu nhiên chỉ để tránh lỗi template.

### 12.2. Dry-run thành công nhưng có side effect

Kiểm tra mọi đoạn code chạy trước guard:

- Khởi tạo client có tự ghi dữ liệu hoặc đăng ký resource không?
- Hàm helper có tạo directory, lock hoặc file ngoài workspace không?
- Có gửi event/notification trước khi kiểm tra cờ không?
- Có gọi một custom action khác không hỗ trợ dry-run không?
- Có callback hoặc background job được khởi chạy không?

Một action an toàn phải kiểm soát toàn bộ call graph, không chỉ một dòng gọi API chính.

## 13. Ví dụ ứng dụng trong DEVOPS_BACKSTAGE

Platform team cung cấp workflow tạo dịch vụ Spring Boot:

1. Validate tên service và Group owner.
2. Render skeleton và catalog-info.yaml.
3. Kiểm tra namespace Kubernetes dự kiến.
4. Tạo repository trên GitHub Enterprise.
5. Tạo namespace và cấu hình quota.
6. Đăng ký Component vào Software Catalog.

Khi dry-run:

- Bước validate thực hiện kiểm tra dữ liệu cục bộ.
- fetch:template render file vào workspace tạm.
- Action kiểm tra namespace có thể thực hiện truy vấn read-only và trả trạng thái preview.
- Action publish repository không được tạo repository thật; nếu không có preview mode an toàn thì action không được đánh dấu supportsDryRun.
- Action tạo namespace chỉ trả output dự kiến, không gọi API ghi.
- catalog:register không nên tạo Catalog location thật trong preview; cần dùng hành vi mô phỏng phù hợp hoặc không thực hiện bước đó.

Khi chạy thật trong sandbox:

- Publish repository thử nghiệm.
- Tạo namespace thử nghiệm.
- Đăng ký Component.
- Đối chiếu các tài nguyên thực tế với output preview.

Tách preview và execution theo từng action giúp Platform team biết bước nào đã được mô phỏng, bước nào chưa được kiểm chứng và bước nào sẽ tạo side effect khi chạy thật.

## 14. Checklist triển khai dry-run production

- [ ] Xác định mục đích dry-run và loại kết quả cần xem trước.
- [ ] Phân biệt CLI validation, Template Editor dry-run, API dry-run và task chạy thật.
- [ ] Kiểm tra phiên bản Backstage hỗ trợ các API dry-run đang dùng.
- [ ] Chỉ khai báo supportsDryRun cho action có nhánh mô phỏng an toàn.
- [ ] Kiểm tra ctx.isDryRun ở đầu handler trước mọi side effect.
- [ ] Chỉ gọi API read-only hoặc API plan/validate khi phù hợp.
- [ ] Không tạo rồi xóa resource để giả lập.
- [ ] Trả output giả lập có cùng schema và có dấu preview rõ ràng.
- [ ] Bảo đảm downstream action cũng xử lý dry-run.
- [ ] Unit test xác minh mọi write method không được gọi.
- [ ] Test nhánh chạy thật riêng biệt.
- [ ] Test Template Editor với input hợp lệ và không hợp lệ.
- [ ] Kiểm tra permission dry-run và action execution.
- [ ] Không log hoặc output secret.
- [ ] Kiểm tra audit event có meta.isDryLog.
- [ ] Chạy integration test trong sandbox trước khi bật workflow cho developer.
- [ ] Ghi rõ phần nào đã preview và phần nào vẫn cần kiểm tra ở hệ thống đích.

## 15. Bài tập thực hành

Team Platform muốn xây dựng custom action acme:namespace:ensureExists để tạo namespace developer trong Kubernetes. Action nhận name và owner, gọi Namespace API để tạo namespace nếu chưa tồn tại, sau đó trả namespaceName và namespaceId.

Hãy thực hiện:

1. Khai báo input/output schema của action.
2. Xác định phần validation nào có thể chạy trong dry-run.
3. Thêm supportsDryRun và nhánh ctx.isDryRun.
4. Trong dry-run, trả namespaceName dự kiến, preview=true và không gọi API tạo.
5. Trong lần chạy thật, gọi client và trả ID thật với preview=false.
6. Viết unit test xác minh client.createNamespace không được gọi khi dry-run.
7. Viết test cho lần chạy thật và trường hợp API trả lỗi.
8. Tạo Template gọi action và hiển thị output preview.
9. Kiểm tra permission để chỉ Group Platform được gửi inline dry-run nếu tổ chức yêu cầu.
10. Chạy Template Editor, kiểm tra log và file kết quả; sau đó chạy task thật trong namespace sandbox.

**Gợi ý đối chiếu:**

- Action ID nên dùng namespace theo tổ chức và camelCase, ví dụ acme:namespace:ensureExists.
- Nhánh dry-run không được gọi client.createNamespace.
- Output giả lập phải có cùng kiểu dữ liệu với output thật và đánh dấu preview.
- Không đưa namespaceId giả vào action deploy thật.
- Unit test phải kiểm tra không có side effect, không chỉ kiểm tra log.
- Template Editor là nơi xem kết quả mô phỏng; CLI template dry-run chỉ kiểm tra file template.
- Endpoint dry-run vẫn áp dụng permission cho dry-run và từng action.

## 16. Ghi nhớ

- Dry-run cho phép xem trước kết quả workflow, nhưng chỉ an toàn khi từng action triển khai nhánh mô phỏng đúng.
- CLI template dry-run kiểm tra template file; Template Editor và API /v2/dry-run thực hiện workflow ở chế độ dry-run.
- Custom action cần khai báo supportsDryRun=true và kiểm tra ctx.isDryRun trong handler.
- Đặt guard trước API write, publish, deploy, notification hoặc bất kỳ side effect nào.
- Có thể trả output giả lập để kiểm tra step tiếp theo, nhưng phải đánh dấu preview và không dùng ID giả như resource thật.
- Nếu không có cách mô phỏng an toàn, không bật supportsDryRun cho action đó.
- Dry-run không thay thế unit test, integration test hoặc lần chạy sandbox.
- templateDryRunPermission, taskCreatePermission và actionExecutePermission vẫn có vai trò trong kiểm soát truy cập.
- Không ghi secret vào log/output; task secrets có thể vẫn được truyền cho action.
- Theo dõi audit event dry-run riêng và ghi rõ giới hạn của kết quả preview.

## Tài liệu tham khảo

1. [Backstage — Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/) — supportsDryRun, ctx.isDryRun và kiểm thử action.
2. [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — Template Editor, load local directory, dry-run result, file output và action logs.
3. [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/) — templateDryRunPermission, taskCreatePermission và actionExecutePermission.
4. [Backstage — Scaffolder CLI Module](https://backstage.io/docs/tooling/cli/module-scaffolder/) — template dry-run để validate template file.
5. [Backstage — Scaffolder DryRun API](https://backstage.io/docs/features/software-templates/api/dry-run/) — endpoint POST /v2/dry-run và cấu trúc kết quả.
6. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — createTemplateAction, schema, handler và action context.
7. [Backstage — Audit Events](https://backstage.io/docs/features/software-templates/audit-events/) — audit event cho dry-run và task execution.
8. [Backstage — GitLab Scaffolder Module](https://backstage.io/api/next/modules/_backstage_plugin-scaffolder-backend-module-gitlab.html) — action gitlab:group:ensureExists và ví dụ dry-run trong module.
9. [Backstage — Scaffolder Workflow Runner Tests](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/tasks/NunjucksWorkflowRunner.test.ts) — kiểm tra ctx.isDryRun, output và cách xử lý secrets trong dry-run.
