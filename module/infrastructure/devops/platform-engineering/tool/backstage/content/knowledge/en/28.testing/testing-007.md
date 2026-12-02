# Dùng Template Editor và kiểm tra mức hỗ trợ dry-run của từng action

## 1. Mục tiêu bài học

Trong DEVOPS_BACKSTAGE, Software Templates giúp developer tạo service, repository, cấu trúc mã nguồn, metadata sở hữu và tài liệu theo một quy trình tự phục vụ. Một template có thể chạy nhiều Scaffolder action: đọc dữ liệu Catalog, render skeleton, ghi file, tạo repository, mở pull request, đăng ký entity hoặc gọi hệ thống DevOps.

Trước khi đưa template vào sử dụng, cần kiểm tra form, biểu thức Nunjucks, dữ liệu đầu ra và thứ tự các action. Backstage cung cấp **Template Editor** cùng chế độ **dry-run** để thực hiện bước kiểm tra này trong một workspace tạm thời. Dry-run giúp xem file được render, log và output của các action có hỗ trợ.

Điểm quan trọng của bài học là xác định đúng mức hỗ trợ dry-run của từng action. Một template có thể chứa action đọc dữ liệu, action chỉ ghi file vào workspace, action mô phỏng thao tác ghi và action thực sự thay đổi hệ thống bên ngoài. Không thể coi tất cả các action đều được mô phỏng tự động.

Sau bài học, người học có thể:

1. Mở Template Editor và nạp template từ một thư mục local.
2. Chỉnh sửa template, kiểm tra parameter form và xem kết quả render.
3. Giải thích luồng dry-run của Scaffolder.
4. Phân biệt cờ supportsDryRun với nhánh xử lý ctx.isDryRun.
5. Kiểm tra từng action trong template và lập inventory hỗ trợ dry-run.
6. Viết custom action có nhánh dry-run an toàn và output mô phỏng phù hợp.
7. Viết unit test chứng minh action không tạo side effect trong dry-run.
8. Nhận biết giới hạn của dry-run và xác định khi nào cần integration test trong sandbox.

## 2. Template Editor trong Backstage

Template Editor là công cụ phát triển template nằm trong Scaffolder frontend. Nó cho phép nạp template từ một thư mục local, chỉnh sửa YAML, xem trước form, chạy dry-run và kiểm tra kết quả.

### 2.1. Mở Template Editor

Trong Backstage app:

1. Mở trang **Create** của Scaffolder.
2. Mở menu ngữ cảnh ở góc trên bên phải.
3. Chọn **Template Editor**.
4. Chọn chức năng nạp template từ thư mục local.
5. Trỏ tới thư mục chứa file template descriptor, thường là template.yaml.
6. Chỉnh sửa YAML hoặc các file skeleton trong editor.
7. Nhập parameter values và chạy dry-run.
8. Mở phần kết quả để xem log, file được tạo và output.

Template Editor cần browser hỗ trợ **File System Access API** để đọc thư mục local. Nếu browser không hỗ trợ API này, chức năng chọn thư mục có thể không xuất hiện hoặc không hoạt động. Khi đó có thể dùng browser tương thích, hoặc gọi dry-run API từ một công cụ phát triển có quyền truy cập backend.

### 2.2. Các vùng làm việc

Giao diện có thể thay đổi theo phiên bản plugin, nhưng quy trình thường gồm:

| Vùng | Mục đích |
| --- | --- |
| Template source | Nạp và chỉnh sửa template descriptor cùng nội dung liên quan |
| Form preview | Hiển thị các parameter page như developer sẽ thấy khi chạy template |
| Dry-run results | Hiển thị log, file trong workspace tạm và output của template |

### 2.3. Phân biệt Template Editor với trang chạy template

Trang Create thông thường hiển thị template đã được đăng ký trong Catalog. Khi developer chạy template, Scaffolder tạo task và lưu trạng thái thực thi để theo dõi.

Template Editor phục vụ quá trình phát triển. Nó nhận một template inline, parameter values và nội dung thư mục, rồi gọi dry-run endpoint đồng bộ. Kết quả được trả ngay trong response; đây không phải một task production được lưu vào task history.

| Hoạt động | Create page thông thường | Template Editor |
| --- | --- | --- |
| Nguồn template | Template entity trong Catalog | Template từ thư mục local/inline |
| Mục đích | Tạo phần mềm | Phát triển và thử template |
| Thực thi | Tạo Scaffolder task | Gọi dry-run |
| Trạng thái task | Có task ID và task events | Trả kết quả trực tiếp |
| File đầu ra | Được publish theo các action | File trong workspace tạm được trả về |
| Side effect bên ngoài | Có thể xảy ra theo action | Chỉ an toàn nếu action triển khai nhánh dry-run đúng |

### 2.4. Chỉnh sửa trong editor không tự cập nhật template trong Git

Template Editor giúp thử nghiệm nội dung local. Kết quả chỉnh sửa phải được lưu lại vào thư mục nguồn và commit theo quy trình quản lý template của tổ chức. Không giả định rằng chạy dry-run sẽ tự ghi thay đổi vào Catalog hoặc repository chứa template.

Một quy trình phù hợp là:

1. Chỉnh sửa template trong thư mục làm việc.
2. Chạy dry-run và kiểm tra output.
3. Lưu file YAML và skeleton đã chỉnh sửa.
4. Chạy test của custom actions.
5. Commit thay đổi vào repository quản lý templates.
6. Để Catalog ingest phiên bản template mới.

## 3. Dry-run thực hiện những gì?

Dry-run là một lần chạy mô phỏng của Scaffolder. Backend nhận template, values, secrets và directory contents, dựng workspace tạm, sau đó chạy workflow ở chế độ dry-run. Các action được đánh dấu hỗ trợ dry-run được gọi với context có cờ isDryRun.

### 3.1. Luồng xử lý

~~~mermaid
flowchart TD
    A["Template Editor nạp thư mục local"] --> B["Đọc template descriptor và skeleton"]
    B --> C["Developer nhập parameter values"]
    C --> D["POST /api/scaffolder/v2/dry-run"]
    D --> E["Backend xác thực template và values"]
    E --> F["Tạo workspace tạm"]
    F --> G["Chạy các bước trong workflow"]
    G --> H{"Action hỗ trợ dry-run?"}
    H -->|Có| I["Gọi handler với isDryRun = true"]
    H -->|Không| J["Bỏ qua action và ghi log"]
    I --> K["Thu thập file, log và output"]
    J --> K
    K --> L["Trả kết quả cho Template Editor"]
    L --> M["Developer kiểm tra và sửa template"]
~~~

Dry-run sử dụng workflow runner của Scaffolder với context dry-run. Nó không tạo một task bình thường và không hoàn tất quy trình publish như một lần chạy thật.

### 3.2. Endpoint và dữ liệu gửi lên

Template Editor sử dụng endpoint:

~~~http
POST /api/scaffolder/v2/dry-run
Content-Type: application/json
~~~

Request có các thành phần chính:

| Field | Ý nghĩa |
| --- | --- |
| template | Template descriptor inline, gồm parameters, steps và output |
| values | Giá trị người dùng nhập vào parameter form |
| secrets | Secret được cung cấp cho lần dry-run nếu template yêu cầu |
| directoryContents | Danh sách file trong template directory, thường được encode Base64 |

Một phần request minh họa:

~~~json
{
  "template": {
    "apiVersion": "scaffolder.backstage.io/v1beta3",
    "kind": "Template",
    "metadata": {
      "name": "create-payment-service"
    },
    "spec": {
      "parameters": [],
      "steps": []
    }
  },
  "values": {
    "name": "payment-service"
  },
  "secrets": {},
  "directoryContents": [
    {
      "path": "skeleton/README.md",
      "base64Content": "IyBQYXltZW50IFNlcnZpY2U="
    }
  ]
}
~~~

Ví dụ trên chỉ minh họa cấu trúc. Template Editor tự tạo request theo nội dung đang mở; không cần tự encode file khi dùng giao diện.

### 3.3. Response

Response dry-run thường chứa:

- log: các thông báo theo thứ tự thực thi.
- directoryContents: các file sau khi workflow xử lý, gồm đường dẫn và nội dung đã serialize.
- output: các output mà template khai báo hoặc các action đã tạo.

Kết quả này cho phép kiểm tra:

- Nunjucks expression đã render đúng chưa.
- File có được tạo ở đúng thư mục không.
- Nội dung file có giá trị rỗng hoặc sai không.
- Output của action có đúng kiểu dữ liệu không.
- Action nào đã chạy, action nào bị bỏ qua.

### 3.4. Dry-run không phải môi trường sandbox tự động cho mọi side effect

Dry-run không tự biến mọi HTTP request, database write, repository publish hoặc webhook call thành thao tác giả. Nó dựa vào action để khai báo và triển khai cách xử lý dry-run.

Nếu action có hỗ trợ dry-run nhưng handler vẫn gọi API tạo repository, side effect thật vẫn có thể xảy ra. Vì vậy, cần kiểm tra cả metadata hỗ trợ và code thực thi của từng action.

## 4. Hai điều kiện để action dry-run an toàn

Đối với custom action được tạo bằng createTemplateAction, có hai lớp cần kiểm tra.

### 4.1. Khai báo supportsDryRun

Action cần khai báo:

~~~ts
supportsDryRun: true,
~~~

Đây là lời khai báo rằng action chấp nhận được gọi trong dry-run. Nếu cờ không được đặt hoặc là false, Scaffolder có thể bỏ qua action trong lần mô phỏng và ghi thông tin vào log.

### 4.2. Handler phải kiểm tra ctx.isDryRun

Trong handler, kiểm tra:

~~~ts
if (ctx.isDryRun) {
  // Mô phỏng kết quả, không thực hiện side effect thật.
  return;
}
~~~

supportsDryRun chỉ cho phép action được gọi. Nó không tự chặn code ghi dữ liệu hoặc gọi hệ thống ngoài. Handler phải tách nhánh dry-run trước khi thực hiện bất kỳ thao tác thay đổi trạng thái nào.

### 4.3. Thứ tự kiểm tra trong handler

Hãy kiểm tra isDryRun trước những thao tác có thể tạo side effect:

- Tạo repository hoặc branch.
- Push commit.
- Tạo pull request/merge request.
- Tạo webhook.
- Ghi secret hoặc environment variable.
- Thay đổi branch protection.
- Tạo deployment hoặc cập nhật Kubernetes resource.
- Đăng ký Catalog location.
- Ghi database nghiệp vụ.

Có thể thực hiện validation thuần trước nhánh dry-run nếu validation không gây side effect. Không gọi API ghi dữ liệu rồi mới kiểm tra isDryRun.

## 5. Phân loại mức hỗ trợ dry-run

Khi rà một template, phân loại từng action theo hành vi thật thay vì chỉ dựa vào tên action.

| Mức | Đặc điểm | Kết luận khi dry-run |
| --- | --- | --- |
| A. Hỗ trợ đầy đủ | Có khai báo hỗ trợ, handler mô phỏng side effect và trả output phù hợp | Có thể dùng để kiểm tra workflow trong phạm vi đã mô phỏng |
| B. Hỗ trợ một phần | Chỉ một số nhánh/input được mô phỏng hoặc cần dependency đọc thật | Ghi rõ giới hạn và test riêng từng nhánh |
| C. Chỉ đọc | Không thay đổi hệ thống; có thể truy vấn dữ liệu để kiểm tra | Có thể chạy nếu quyền, rate limit và dữ liệu phù hợp |
| D. Không hỗ trợ | Không khai báo supportsDryRun hoặc chủ động từ chối dry-run | Action có thể bị bỏ qua; cần test integration trong sandbox |
| E. Khai báo sai | Có supportsDryRun nhưng handler vẫn tạo side effect | Không an toàn; phải sửa trước khi dùng Template Editor |

Một action có thao tác ghi vẫn có thể đạt mức A nếu nó mô phỏng đúng kết quả và không thực hiện ghi thật. Ngược lại, một action được mô tả là read-only vẫn cần xem xét API được gọi, rate limit và quyền truy cập.

## 6. Lập inventory action trong template

Kiểm tra hỗ trợ dry-run theo từng step là một phần của review template. Đừng chỉ nhìn template có chạy thành công hay không.

### 6.1. Liệt kê action ID

Có thể xem danh sách action trong giao diện Scaffolder hoặc gọi API:

~~~http
GET /api/scaffolder/v2/actions
~~~

Endpoint trả các thông tin như ID, mô tả, ví dụ và schema. Response này không cung cấp trường supportsDryRun. Do đó, danh sách action chỉ giúp xác nhận action có được đăng ký và hiểu input/output; nó không đủ để kết luận mức hỗ trợ dry-run.

### 6.2. Tìm source code của action

Với từng action ID trong template:

1. Xác định package/module cung cấp action.
2. Tìm nơi action được tạo bằng createTemplateAction hoặc được đăng ký vào Actions Service.
3. Kiểm tra supportsDryRun.
4. Đọc toàn bộ handler, đặc biệt các lệnh gọi API bên ngoài.
5. Tìm nhánh ctx.isDryRun.
6. Kiểm tra output trong nhánh mô phỏng.
7. Kiểm tra unit test chứng minh không có side effect.

Không suy luận từ mô tả action như “create repository” hoặc “fetch data”. Phải xác minh implementation của đúng phiên bản package đang được cài trong Backstage app.

### 6.3. Bảng inventory cho mỗi template

Tạo bảng kiểm tra riêng cho từng template:

| Step ID | Action ID | Package/module | supportsDryRun | Có nhánh isDryRun? | Side effect thật | Output mô phỏng | Kết luận |
| --- | --- | --- | --- | --- | --- | --- | --- |
| write-catalog | catalog:write | Scaffolder backend | Có | Không cần side effect ngoài workspace | Ghi file workspace | File descriptor | A |
| lookup-owner | acme:team:lookup | Custom module | Có | Có | Đọc Catalog | Team ref/name | A hoặc C |
| publish-repo | publish:github | GitHub module | Kiểm tra source | Kiểm tra handler | Tạo repository/push commit | Theo implementation | Chưa xác định |
| register | catalog:register | Scaffolder backend | Kiểm tra source | Kiểm tra handler | Đăng ký Catalog location | Theo implementation | Chưa xác định |

Các giá trị trong bảng là ví dụ minh họa cách ghi inventory. Hãy thay bằng kết quả đọc source của package/version thực tế đang chạy.

### 6.4. Xác minh version

Hỗ trợ dry-run có thể thay đổi theo release của Backstage hoặc module action. Khi nâng cấp:

- Kiểm tra changelog của package cung cấp action.
- Đối chiếu source của đúng phiên bản đã cài.
- Chạy lại unit test cho nhánh dry-run.
- Chạy lại Template Editor trên các template quan trọng.
- Cập nhật inventory khi action thêm/bỏ hỗ trợ.

Không sao chép kết luận của một phiên bản package sang phiên bản khác mà chưa kiểm tra.

## 7. Ví dụ về action trong mã nguồn Backstage

Các ví dụ sau minh họa cách đọc source của action. Đây là ví dụ tham khảo từ mã nguồn Backstage; cần đối chiếu release đang cài trước khi áp dụng kết luận vào portal.

### 7.1. catalog:write

Action catalog:write khai báo hỗ trợ dry-run. Handler ghi catalog-info.yaml vào workspace của Scaffolder. Trong dry-run, workspace này là vùng tạm mà Scaffolder thu thập để trả về Template Editor.

Kết quả có thể kiểm tra:

- File catalog-info.yaml có được tạo không.
- Entity kind/name có đúng không.
- Owner, system và annotation có được render đúng không.
- Metadata source-template có được thêm theo context không.

Action này là ví dụ tốt về thao tác ghi file workspace có thể được kiểm tra trong dry-run. Việc ghi file vào workspace tạm không đồng nghĩa đã publish repository.

### 7.2. catalog:fetch

Action catalog:fetch đọc entity từ Catalog theo entity reference và khai báo supportsDryRun. Nó có thể trả entity hoặc danh sách entity để bước sau dùng.

Khi kiểm thử:

- Dùng entity ref hợp lệ.
- Dùng entity ref không tồn tại.
- Kiểm tra optional behavior.
- Kiểm tra user có quyền đọc entity.
- Xác minh output có đúng entity ref và field cần thiết.

Đây là action đọc dữ liệu; nó không chứng minh các action ghi Catalog hoặc publish repository sẽ hoạt động.

### 7.3. publish:github:pull-request

Trong source của GitHub Scaffolder module, action publish:github:pull-request khai báo supportsDryRun và kiểm tra ctx.isDryRun. Nhánh dry-run ghi log, trả các output mô phỏng như target branch, remote URL và pull request number giả lập, rồi kết thúc trước khi gọi thao tác tạo pull request.

Ví dụ này cho thấy một action có side effect khi chạy thật vẫn có thể hỗ trợ dry-run nếu handler mô phỏng được kết quả và ngăn việc gọi API ghi.

Khi review action tương tự, cần xác minh:

- Nhánh dry-run chạy trước lệnh tạo pull request.
- Output có đúng tên field và kiểu dữ liệu mà template dùng.
- Output giả lập được nhận diện là dữ liệu thử nghiệm.
- Không có commit, branch hoặc pull request thật được tạo.

### 7.4. catalog:register

Trong source hiện hành của action catalog:register, handler gọi Catalog API để thêm location. Source không khai báo supportsDryRun cho action này. Việc action có gọi thêm Catalog với tùy chọn dryRun trong một bước kiểm tra sau đó không có nghĩa toàn bộ handler là dry-run-safe: thao tác add location đầu tiên đã có thể tạo side effect.

Vì vậy, không đánh giá catalog:register là hỗ trợ dry-run chỉ vì nhìn thấy từ khóa dryRun bên trong implementation. Phải xem toàn bộ thứ tự lệnh và cờ hỗ trợ của action.

Nếu action không được đánh dấu hỗ trợ, Template Editor có thể bỏ qua step đó. Việc Catalog entity chưa xuất hiện sau dry-run không nhất thiết là lỗi của template; cần kiểm tra log và thực hiện integration test riêng trong môi trường sandbox.

## 8. Viết custom action có hỗ trợ dry-run

Giả sử DEVOPS_BACKSTAGE có action đọc thông tin team từ Catalog và trả về tên team để ghi vào README.

### 8.1. Định nghĩa action

~~~ts
import { InputError } from '@backstage/errors';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { CatalogService } from '@backstage/plugin-catalog-node';

export function createTeamLookupAction(options: {
  catalog: CatalogService;
}) {
  return createTemplateAction({
    id: 'acme:team:lookup',
    description: 'Looks up a team entity by entity reference',
    supportsDryRun: true,
    schema: {
      input: {
        teamRef: z => z.string(),
      },
      output: {
        teamName: z => z.string(),
      },
    },
    async handler(ctx) {
      const { teamRef } = ctx.input;

      if (ctx.isDryRun) {
        ctx.logger.info('Dry-run: would look up team ' + teamRef);
        const teamName = teamRef.split('/').pop() || 'sample-team';
        ctx.output('teamName', teamName);
        return;
      }

      const entity = await options.catalog.getEntityByRef(teamRef, {
        credentials: await ctx.getInitiatorCredentials(),
      });

      if (!entity || entity.kind !== 'Group') {
        throw new InputError('Team entity was not found: ' + teamRef);
      }

      ctx.output('teamName', entity.metadata.name);
    },
  });
}
~~~

Trong ví dụ:

- supportsDryRun cho phép Scaffolder gọi handler trong chế độ mô phỏng.
- ctx.isDryRun giúp phân biệt lần chạy mô phỏng và lần chạy thật.
- Nhánh dry-run trả output hợp lệ theo schema.
- Nhánh dry-run không gọi Catalog API.
- Nhánh thật dùng credentials của người khởi tạo task.
- InputError giúp báo lỗi đầu vào rõ ràng.

Đây là ví dụ minh họa; cần kiểm tra type của CatalogService và schema callback theo release đang sử dụng.

### 8.2. Không chỉ return rỗng

Nếu action được dùng làm input cho step tiếp theo, nhánh dry-run nên trả output mô phỏng có đúng kiểu dữ liệu. Ví dụ:

~~~ts
if (ctx.isDryRun) {
  ctx.output('repositoryUrl', 'https://git.example.test/acme/payment-service');
  ctx.output('repositoryId', 'dry-run-repository-id');
  return;
}
~~~

Nếu chỉ return mà không tạo output, biểu thức ở step tiếp theo có thể nhận undefined và không thể kiểm tra đúng luồng dữ liệu.

Output mô phỏng phải:

- Tuân theo output schema.
- Có cấu trúc tương thích với output thật.
- Dễ nhận biết là giá trị thử nghiệm.
- Không chứa token hoặc secret.
- Không tạo URL có thể bị hiểu nhầm là repository production.

## 9. Kiểm thử custom action

Mỗi action có nhánh dry-run phải có unit test chứng minh nhánh đó không gọi dependency gây side effect.

### 9.1. Test nhánh dry-run

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createTeamLookupAction } from './teamLookup';

describe('acme:team:lookup', () => {
  it('returns a simulated output without calling the catalog', async () => {
    const catalog = {
      getEntityByRef: jest.fn(),
    };
    const action = createTeamLookupAction({ catalog: catalog as any });

    const context = createMockActionContext({
      input: {
        teamRef: 'group:default/team-payments',
      },
    });

    await action.handler({
      ...context,
      isDryRun: true,
    });

    expect(catalog.getEntityByRef).not.toHaveBeenCalled();
    expect(context.output).toHaveBeenCalledWith(
      'teamName',
      'team-payments',
    );
  });
});
~~~

Test này kiểm tra hai điều: Catalog không bị gọi và output mô phỏng được tạo đúng.

### 9.2. Test nhánh chạy thật

~~~ts
it('reads the team from the catalog during a real run', async () => {
  const catalog = {
    getEntityByRef: jest.fn().mockResolvedValue({
      kind: 'Group',
      metadata: { name: 'team-payments' },
    }),
  };
  const action = createTeamLookupAction({ catalog: catalog as any });

  const context = createMockActionContext({
    input: {
      teamRef: 'group:default/team-payments',
    },
  });

  await action.handler({
    ...context,
    isDryRun: false,
  });

  expect(catalog.getEntityByRef).toHaveBeenCalled();
  expect(context.output).toHaveBeenCalledWith(
    'teamName',
    'team-payments',
  );
});
~~~

Test nhánh thật giúp xác nhận việc thêm dry-run không làm hỏng hành vi production.

### 9.3. Test không rò rỉ secret

Không đưa toàn bộ ctx.input hoặc secrets vào log. Nếu action cần token:

- Dùng credential provider hoặc initiator credentials theo thiết kế.
- Không tạo output chứa token.
- Không log authorization header.
- Test logger không nhận secret value.
- Kiểm tra cả nhánh dry-run và nhánh thật.

## 10. Action được đăng ký qua Actions Service

Một số hệ thống có thể đăng ký action qua Actions Service thay vì trực tiếp tạo TemplateAction. Khi Scaffolder chuyển action từ Actions Service thành TemplateAction, mức hỗ trợ dry-run được suy ra từ metadata:

~~~ts
supportsDryRun =
  action.attributes?.readOnly === true &&
  action.attributes?.destructive === false;
~~~

Điều này có nghĩa action service phải khai báo rõ cả hai thuộc tính:

- readOnly phải là true.
- destructive phải là false.

Nếu một thuộc tính thiếu hoặc không thỏa điều kiện, action không được coi là hỗ trợ dry-run theo mapping này.

Đối với action có khả năng ghi, không khai báo readOnly=true chỉ để ép nó xuất hiện trong dry-run. Hãy thiết kế một action mô phỏng riêng hoặc chuyển thao tác ghi sang custom action có nhánh isDryRun an toàn.

## 11. Chạy Template Editor và kiểm tra kết quả

### 11.1. Chuẩn bị thư mục

Một template directory đơn giản:

~~~text
create-payment-service/
├── template.yaml
└── skeleton/
    ├── catalog-info.yaml
    ├── README.md
    └── mkdocs.yml
~~~

Kiểm tra:

- template.yaml hợp lệ theo apiVersion đang dùng.
- Skeleton nằm trong đúng thư mục được template tham chiếu.
- Nunjucks expression dùng đúng tên parameter.
- Không có file .env, token hoặc credential trong thư mục.
- Các file cần thiết cho output đã có trong source.

### 11.2. Chạy dry-run

1. Nạp thư mục template vào Template Editor.
2. Kiểm tra parameter form.
3. Nhập values đại diện cho một service mới.
4. Chạy dry-run.
5. Đọc log theo thứ tự step.
6. Xem các file được render trong workspace kết quả.
7. Kiểm tra output của action.
8. Tìm step bị skip hoặc lỗi.
9. Sửa template và chạy lại.

### 11.3. Kiểm tra log theo action

Với mỗi step, ghi lại:

- Action ID.
- Step ID.
- Input đã được render.
- Trạng thái: chạy, bỏ qua hoặc lỗi.
- Output được tạo.
- Lý do bị bỏ qua nếu không hỗ trợ dry-run.

Không xem log có dòng hoàn tất là bằng chứng toàn bộ template đã được kiểm tra. Một action không hỗ trợ có thể đã bị bỏ qua, nên phần logic của step đó vẫn chưa được xác minh.

### 11.4. Kiểm tra file output

Mở từng file trong kết quả:

- README có đúng tên, owner, system và mô tả không?
- catalog-info.yaml có entity ref và annotation đúng không?
- mkdocs.yml có đúng cấu trúc không?
- Link nội bộ có trỏ đúng trang không?
- Placeholder Nunjucks nào còn nguyên chưa được render?
- File bị ghi đè hoặc tạo trùng đường dẫn không?
- Nội dung Unicode và file nhị phân có được xử lý đúng không?

Với file quan trọng, tạo assertion tự động trong CI thay vì chỉ xem bằng mắt.

## 12. Ví dụ template và action inventory

Template dưới đây minh họa một luồng chuẩn bị file Catalog và mô phỏng pull request. Action catalog:register được đặt cuối để thể hiện một bước có side effect cần được kiểm tra riêng.

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: update-payment-service
  title: Update payment service metadata
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
      properties:
        name:
          type: string
          title: Component name
        owner:
          type: string
          title: Owner entity reference
        repoUrl:
          type: string
          title: Existing repository URL
  steps:
    - id: write-catalog
      name: Write catalog descriptor
      action: catalog:write
      input:
        entity:
          apiVersion: backstage.io/v1alpha1
          kind: Component
          metadata:
            name: ${{ parameters.name }}
          spec:
            type: service
            lifecycle: production
            owner: ${{ parameters.owner }}

    - id: create-pr
      name: Preview metadata pull request
      action: publish:github:pull-request
      input:
        repoUrl: ${{ parameters.repoUrl }}
        branchName: update-catalog-metadata
        title: Update catalog metadata
        description: Update the component descriptor

    - id: register
      name: Register catalog location
      action: catalog:register
      input:
        catalogInfoUrl: https://github.com/acme/payment-service/blob/main/catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps['create-pr'].output.remoteUrl }}
~~~

Trong ví dụ:

- catalog:write ghi descriptor vào workspace tạm và có thể được kiểm tra qua file output.
- publish:github:pull-request có thể trả output mô phỏng nếu phiên bản action hỗ trợ dry-run và handler giữ nhánh mô phỏng.
- catalog:register cần được xác minh riêng. Trong source hiện hành được tham khảo, action này không khai báo hỗ trợ dry-run và có thao tác đăng ký location thật.

Khi chạy Template Editor, đọc log của step register để biết action được xử lý ra sao. Không suy luận rằng location đã được đăng ký chỉ vì template dry-run trả về thành công.

## 13. Khi template có action không hỗ trợ dry-run

Không phải lúc nào cũng cần thay action chỉ để Template Editor có thể chạy tất cả step. Hãy xác định phần nào có thể kiểm tra bằng mô phỏng và phần nào cần integration test.

### 13.1. Giữ action và test trong sandbox

Nếu action thực hiện một thao tác ghi quan trọng và không hỗ trợ dry-run:

1. Giữ action đó trong template nếu nghiệp vụ cần.
2. Kiểm tra input schema và permission riêng.
3. Xác minh step trước tạo đủ input cho action.
4. Chạy template trong sandbox Git/Catalog.
5. Kiểm tra side effect thật.
6. Dọn tài nguyên test theo allowlist.

### 13.2. Viết wrapper action có mô phỏng

Nếu tổ chức kiểm soát được integration, có thể tạo custom action làm wrapper:

- Nhận cùng input như action provider.
- Trong dry-run, chỉ tạo output mô phỏng.
- Trong lần chạy thật, gọi provider action/service.
- Kiểm tra permission và credentials.
- Test cả hai nhánh.

Không viết wrapper chỉ để đánh dấu hỗ trợ mà vẫn gọi action ghi thật trong nhánh dry-run.

### 13.3. Dùng step condition một cách có chủ đích

Template có thể dùng điều kiện step để quyết định một thao tác có được chạy trong một workflow nghiệp vụ hay không. Ví dụ một parameter cho phép bỏ qua publish trong một chế độ review.

Tuy nhiên, parameter có tên dryRun không tương đương với ctx.isDryRun của Scaffolder. Một parameter do người dùng nhập không tự bật chế độ dry-run của backend và không thay thế cờ hỗ trợ action.

Nếu dùng parameter điều khiển step:

- Đặt tên phản ánh nghiệp vụ như skipPublish hoặc createPullRequest.
- Validate giá trị và quyền người dùng.
- Không cho user tự chọn chế độ có thể bỏ qua policy bảo mật.
- Vẫn giữ kiểm tra ctx.isDryRun trong custom action.

## 14. Permission và bảo vệ dữ liệu

Dry-run vẫn là một API backend có thể đọc template, truy vấn Catalog và gọi action. Nó không phải endpoint debug công khai.

### 14.1. Permission cho dry-run

Backstage có permission liên quan tới dry-run template, gồm templateDryRunPermission với tên permission scaffolder.template.dry-run. Nếu ứng dụng dùng permission policy từ chối các permission chưa được khai báo, cần cấu hình policy phù hợp để user được phép mở Template Editor và chạy dry-run.

Action vẫn phải tuân theo quyền truy cập của API mà nó gọi. Không cấp quyền rộng chỉ để làm cho Template Editor chạy được.

### 14.2. Secrets

- Không đặt token thật trong template YAML hoặc skeleton.
- Không đưa secret vào output của action.
- Không log toàn bộ input object.
- Không upload file chứa .env hoặc credential vào Template Editor.
- Dùng secret test riêng nếu cần kiểm tra luồng secret.
- Kiểm tra secret redaction trong log của custom action.

Dry-run không làm cho secret trở thành dữ liệu công khai an toàn. Một action tùy chỉnh vẫn có thể vô tình log hoặc trả secret nếu handler viết sai.

### 14.3. Dữ liệu từ thư mục local

Khi nạp template directory, kiểm tra nội dung trước khi gửi:

- Loại bỏ .git và file cấu hình cá nhân.
- Loại bỏ private key, token và credential.
- Không đưa file build lớn không cần thiết vào template.
- Chỉ giữ skeleton và file template liên quan.
- Kiểm tra đường dẫn file không thoát khỏi thư mục template.

## 15. Dry-run trong CI

Template quan trọng nên được kiểm tra tự động. Có thể dùng cùng dry-run API mà Template Editor sử dụng, hoặc dùng test ở mức action/template tùy hạ tầng CI.

### 15.1. Quy trình CI đề xuất

~~~mermaid
flowchart TD
    A["Pull request thay đổi template"] --> B["Validate YAML và schema"]
    B --> C["Liệt kê action ID trong steps"]
    C --> D["Đối chiếu action inventory"]
    D --> E["Unit test custom actions"]
    E --> F["Dry-run template với fixture values"]
    F --> G["Kiểm tra log và file output"]
    G --> H{"Có action unsupported?"}
    H -->|Có| I["Đánh dấu integration test bắt buộc"]
    H -->|Không| J["Kiểm tra output assertions"]
    I --> K["Chạy sandbox integration test"]
    J --> L["Build và merge gate"]
    K --> L
~~~

### 15.2. Assertion cho file đầu ra

Không chỉ kiểm tra HTTP response thành công. CI nên kiểm tra:

- File catalog-info.yaml tồn tại.
- Component name khớp parameter.
- Owner ref đúng.
- Annotation cần thiết có mặt.
- README có đúng tên và team.
- Không còn placeholder chưa render.
- Output link có schema và URL đúng định dạng.
- Các step bắt buộc không bị skip.

### 15.3. Kiểm tra unsupported action

CI nên đối chiếu action inventory với template steps. Nếu template chứa action không hỗ trợ dry-run:

- Ghi nhận step ID và action ID.
- Không đánh dấu dry-run là đã bao phủ đầy đủ workflow.
- Yêu cầu sandbox integration test tương ứng.
- Cảnh báo khi một action vốn hỗ trợ bị mất supportsDryRun sau nâng cấp.

### 15.4. Phân biệt ba kết quả CI

| Kết quả | Ý nghĩa |
| --- | --- |
| Dry-run pass, không có step bị bỏ qua | Template và các action được mô phỏng đã chạy theo kỳ vọng |
| Dry-run pass, có step unsupported | Chỉ phần được hỗ trợ đã được mô phỏng; còn thiếu integration evidence |
| Dry-run fail | Template, input, action hoặc dependency của dry-run có lỗi cần điều tra |

Không gộp hai trường hợp đầu thành cùng một trạng thái “fully tested”.

## 16. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy Template Editor | Browser không hỗ trợ File System Access API hoặc plugin frontend không có editor | Dùng browser tương thích và kiểm tra Scaffolder frontend |
| Không chọn được thư mục | Quyền truy cập file system bị từ chối | Cho phép chọn thư mục và thử lại |
| Template YAML không hợp lệ | apiVersion, kind hoặc schema sai | Sửa descriptor trước khi kiểm tra action |
| Parameter form không hiện field | Schema sai hoặc conditional parameter không thỏa | Kiểm tra spec.parameters và giá trị when |
| File output thiếu | Action tạo file không được gọi hoặc targetPath sai | Đọc log và kiểm tra hỗ trợ dry-run |
| Action bị skip | supportsDryRun không được khai báo hoặc action service thiếu attributes phù hợp | Kiểm tra source/module và action inventory |
| Action có cờ true nhưng vẫn ghi dữ liệu thật | Handler không kiểm tra ctx.isDryRun trước side effect | Thêm nhánh mô phỏng và unit test |
| Step sau nhận undefined | Step trước bị skip hoặc không tạo output mô phỏng | Trả output giả có đúng schema hoặc chạy integration test |
| catalog:register không tạo entity | Step bị skip trong dry-run | Dùng sandbox run để kiểm tra đăng ký thật |
| Dry-run bị 403 | Permission scaffolder.template.dry-run hoặc action permission bị deny | Kiểm tra policy và identity của user |
| Output có token | Action log/output đang lộ secret | Sửa redaction, không log input/secret và viết test |
| File Unicode hiển thị sai | Browser/API transfer hoặc encoding issue theo phiên bản | Kiểm tra phiên bản Scaffolder và file output sau decode |
| Dry-run timeout | Action đọc hệ thống ngoài chậm hoặc template quá lớn | Mock provider, giảm dữ liệu và kiểm tra timeout |
| Dry-run pass nhưng template thật fail | Action unsupported, provider credentials, permission hoặc side effect chưa được kiểm tra | Chạy sandbox integration test và kiểm tra log task thật |

## 17. Checklist review template

### Template Editor

- [ ] Đã nạp đúng thư mục template.
- [ ] File template descriptor đúng apiVersion và schema.
- [ ] Parameter form hiển thị đúng.
- [ ] Đã chạy dry-run với dữ liệu đại diện.
- [ ] Đã xem log của từng step.
- [ ] Đã kiểm tra toàn bộ file output.
- [ ] Đã kiểm tra output link và output value.
- [ ] Đã lưu thay đổi về repository nguồn.

### Action dry-run support

- [ ] Đã liệt kê toàn bộ action ID trong steps.
- [ ] Đã xác định package/module của từng action.
- [ ] Đã kiểm tra supportsDryRun hoặc action service attributes.
- [ ] Đã đọc handler để tìm ctx.isDryRun.
- [ ] Nhánh dry-run nằm trước mọi side effect.
- [ ] Output mô phỏng đúng schema và phục vụ step tiếp theo.
- [ ] Action unsupported đã được đánh dấu cần integration test.
- [ ] Có unit test chứng minh không gọi API ghi trong dry-run.

### Security và CI

- [ ] Permission dry-run được cấu hình đúng.
- [ ] Không có secret trong template directory.
- [ ] Không log hoặc output credential.
- [ ] CI kiểm tra file và output quan trọng.
- [ ] CI cảnh báo khi có step unsupported.
- [ ] Sandbox integration test bao phủ side effect thật.

## 18. Bài thực hành

Tạo hoặc cập nhật template cho Component payment-service trong DEVOPS_BACKSTAGE.

1. Tạo thư mục template có template.yaml, README.md và catalog-info.yaml skeleton.
2. Mở Template Editor từ trang Create.
3. Nạp thư mục local và nhập tên service cùng owner.
4. Thêm action catalog:write để tạo descriptor trong workspace.
5. Thêm custom action acme:team:lookup có supportsDryRun và ctx.isDryRun.
6. Viết nhánh dry-run trả teamName mô phỏng.
7. Viết unit test xác nhận Catalog API không được gọi trong dry-run.
8. Viết unit test nhánh thật để xác minh lookup hoạt động.
9. Thêm action publish:github:pull-request nếu module đang cài hỗ trợ mô phỏng.
10. Thêm action catalog:register và kiểm tra source/version để xác định trạng thái dry-run.
11. Chạy Template Editor và ghi lại action nào chạy, action nào bị bỏ qua.
12. Kiểm tra catalog-info.yaml, README và output links.
13. Chạy sandbox integration test cho action đăng ký Catalog hoặc publish repository không được mô phỏng.
14. Tạo action inventory cho template.
15. Thêm dry-run và output assertions vào CI.

**Kết quả mong đợi:** người học có thể sử dụng Template Editor để kiểm tra form và file được render, xác định chính xác action nào hỗ trợ dry-run, viết custom action mô phỏng an toàn và phân biệt bằng chứng dry-run với kiểm thử side effect thật.

## 19. Tài liệu tham khảo

- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage – Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage – TemplateAction API](https://backstage.io/api/stable/interfaces/_backstage_plugin-scaffolder-node.index.TemplateAction.html)
- [Backstage – Scaffolder Backend API](https://backstage.io/api/stable/modules/_backstage_plugin-scaffolder-backend.html)
- [Backstage – Release v1.4.0: Template Editor and dry-run](https://backstage.io/docs/releases/v1.4.0-next.0-changelog/)
- [Backstage – Release v1.55.0: dry-run permission](https://backstage.io/docs/releases/v1.55.0-changelog/)
- [Backstage – TemplateActionRegistry source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/TemplateActionRegistry.ts)
- [Backstage – Scaffolder router source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/service/router.ts)
- [Backstage – catalog:write source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/write.ts)
- [Backstage – catalog:fetch source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/fetch.ts)
- [Backstage – catalog:register source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts)
- [Backstage – GitHub pull request action source](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend-module-github/src/actions/githubPullRequest.ts)
