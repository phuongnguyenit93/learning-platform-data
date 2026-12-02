# Viết catalog entity provider cho nguồn dữ liệu tổ chức

## Mục tiêu học tập

Sau bài học thuộc chương **Mở rộng backend** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích vị trí của Entity Provider trong vòng đời Software Catalog và phân biệt provider với processor, static location và incremental provider.
2. Chọn đúng mô hình đồng bộ khi tổ chức đang quản lý User, Group, Component hoặc Resource ở một hệ thống bên ngoài.
3. Thiết kế ánh xạ dữ liệu nguồn sang Backstage entity với entity reference ổn định, metadata và quan hệ owner/member.
4. Tạo backend module bằng Backstage CLI và triển khai interface EntityProvider.
5. Đăng ký provider qua catalogProcessingExtensionPoint trong backend system mới.
6. Cấu hình nhiều instance, lịch đồng bộ, endpoint và credential an toàn.
7. Chọn full mutation hoặc delta mutation theo đặc điểm nguồn dữ liệu.
8. Xử lý pagination, lỗi API, dữ liệu không đầy đủ, xung đột entity và thay đổi tổ chức.
9. Kiểm thử mapping, đồng bộ và hành vi xóa entity trước khi triển khai.
10. Vận hành provider có monitoring, giới hạn quyền và chính sách giữ dữ liệu phù hợp.

## 1. Khi nào cần viết Entity Provider?

Software Catalog cần biết các phần mềm, nhóm sở hữu và quan hệ giữa chúng. Trong nhiều tổ chức, dữ liệu này đã tồn tại ở hệ thống khác:

- HR hoặc Identity Directory quản lý nhân viên, phòng ban và nhóm.
- CMDB quản lý service, application, database và resource.
- Cloud inventory quản lý tài nguyên AWS, Azure hoặc GCP.
- Hệ thống quản lý sản phẩm lưu domain, system và service.
- Internal Developer Platform lưu thông tin về môi trường và workload.

Nếu tiếp tục nhập lại dữ liệu đó bằng các file catalog-info.yaml, tổ chức phải duy trì hai nguồn dữ liệu. Dữ liệu dễ lệch khi nhân viên chuyển nhóm, service đổi owner hoặc tài nguyên bị xóa.

Entity Provider cho phép Catalog đồng bộ entity trực tiếp từ nguồn có thẩm quyền. Provider đọc dữ liệu, chuyển đổi thành entity theo mô hình Backstage và thông báo các thay đổi cho Catalog.

Ví dụ trong DEVOPS_BACKSTAGE:

- HR Directory là nguồn chính thức của User và Group.
- Catalog nhận User và Group từ một provider tên org-directory.
- Component payments-api trong repository khai báo owner là group:default/payments.
- Catalog dùng entity Group để tạo quan hệ sở hữu giữa Component và nhóm Payments.
- Khi một nhân viên chuyển nhóm trong HR, lần đồng bộ tiếp theo cập nhật quan hệ memberOf.

Provider không cần tạo toàn bộ entity của tổ chức. Hãy giới hạn nó vào các kind mà nguồn dữ liệu thực sự sở hữu. Trong ví dụ này, HR Directory tạo User và Group; các Component và API vẫn có thể đến từ repository của từng team.

## 2. Vị trí của Entity Provider trong kiến trúc Catalog

Catalog có ba giai đoạn chính: ingestion, processing và stitching.

~~~mermaid
flowchart TD
    SRC["Nguồn dữ liệu tổ chức<br/>HR / CMDB / Inventory"] --> P["Entity Provider"]
    P --> RAW["Unprocessed entities<br/>Catalog database"]
    RAW --> PROC["Policies và Processors"]
    PROC --> REL["Metadata, errors và relations"]
    REL --> STITCH["Stitching"]
    STITCH --> FINAL["Processed Catalog entities"]
    FINAL --> API["Catalog API"]
    API --> UI["Backstage Catalog UI"]
~~~

**Ingestion:** Provider đọc dữ liệu nguồn và đưa entity thô vào Catalog. Entity chưa xuất hiện ngay trên Catalog API vì còn phải qua xử lý.

**Processing:** Catalog chạy policies và processors để kiểm tra, bổ sung metadata, tạo quan hệ hoặc phát hiện entity liên quan.

**Stitching:** Catalog kết hợp dữ liệu đã xử lý thành entity cuối cùng để API và frontend sử dụng.

Provider là điểm đưa dữ liệu gốc vào Catalog. Nó không thay thế processor và không tự đảm nhiệm toàn bộ validation, relation processing hoặc stitching.

### 2.1. Provider khác processor

| Tiêu chí | Entity Provider | Catalog Processor |
| --- | --- | --- |
| Vai trò | Đưa entity gốc từ nguồn bên ngoài vào Catalog | Xử lý entity trong processing loop |
| Thời điểm chạy | Theo lịch, webhook, event hoặc cơ chế riêng | Khi Catalog xử lý entity |
| Đầu vào | API, database, directory hoặc event nguồn | Entity chưa xử lý và ngữ cảnh processing |
| Đầu ra | Entity thô qua mutation | Entity đã bổ sung/biến đổi, relation, error hoặc entity con |
| Dùng khi | Đồng bộ dữ liệu authoritative từ hệ thống khác | Enrich, validate hoặc xử lý custom location/entity |

Ví dụ, nếu muốn đồng bộ toàn bộ nhân viên và phòng ban từ HR, hãy dùng Entity Provider. Nếu muốn thêm metadata vào Component khi Catalog xử lý entity, hãy cân nhắc processor.

### 2.2. Provider khác static location

Nếu nguồn đã xuất ra các file descriptor theo định dạng Backstage và các file được lưu trong Git, có thể dùng catalog.locations hoặc discovery integration. Không nhất thiết phải viết provider mới.

Ví dụ static location:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/org.yaml
~~~

Provider phù hợp khi cần gọi API, chuyển đổi dữ liệu có cấu trúc, đồng bộ theo lịch hoặc nhận event từ nguồn.

### 2.3. Provider thông thường và incremental provider

Provider thông thường có hai mutation:

- full: gửi toàn bộ snapshot hiện tại của provider.
- delta: chỉ gửi entity được thêm/cập nhật và entity bị xóa.

Với nguồn vừa hoặc nhỏ, full mutation thường đơn giản và dễ khôi phục sau khi bỏ lỡ một thay đổi.

Với nguồn rất lớn, full snapshot có thể tiêu tốn nhiều bộ nhớ và tạo tải xử lý lớn. Delta event có thể bỏ lỡ sự kiện khi Backstage ngừng hoạt động. Backstage có incremental entity provider chuyên cho nguồn phân trang lớn, dùng các burst, mark-and-sweep, retry và backoff. Phần 13 sẽ phân tích khi nào nên chuyển sang mô hình đó.

## 3. Thiết kế mapping từ nguồn tổ chức sang Catalog

Trước khi viết code, hãy thống nhất entity nào thuộc nguồn nào và định danh nào được dùng.

### 3.1. Chọn entity kind theo trách nhiệm dữ liệu

Ví dụ HR Directory có thể cung cấp:

| Dữ liệu HR | Catalog entity | Field chính |
| --- | --- | --- |
| Nhân viên | User | metadata.name, profile.displayName, profile.email |
| Phòng ban/nhóm | Group | metadata.name, spec.type, spec.profile |
| Thành viên của nhóm | Relation giữa User và Group | User.spec.memberOf, Group.spec.members |
| Mã nhân viên | User identifier | metadata.name hoặc annotation nguồn |
| Mã phòng ban | Group identifier | metadata.name hoặc annotation nguồn |

Không đưa dữ liệu HR vào Component chỉ vì Component có owner. User và Group là entity riêng, còn Component dùng entity reference để trỏ tới owner.

### 3.2. Dùng định danh ổn định

metadata.name là một phần của entity reference và không nên thay đổi khi display name thay đổi.

Ví dụ:

- Employee ID E-1042 có thể ánh xạ thành user:default/e-1042.
- Department code PAYMENTS có thể ánh xạ thành group:default/payments.
- Tên hiển thị "Payments Engineering" có thể đổi mà entity name payments vẫn giữ nguyên.

Không dùng displayName làm ID nếu nhân viên có thể đổi tên hoặc phòng ban có thể đổi cách viết. Nếu nguồn không có ID ổn định, cần tạo quy ước định danh và quy trình migration rõ ràng.

Chuẩn hóa ID cũng phải phát hiện collision. Hai mã nguồn khác nhau có thể biến thành cùng một slug sau khi bỏ dấu cách và ký tự đặc biệt. Provider nên kiểm tra trùng entity reference và báo lỗi thay vì âm thầm ghi đè.

### 3.3. Liên kết User với Group

User entity có thể khai báo spec.memberOf:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: e-1042
  title: Alex Chen
spec:
  profile:
    displayName: Alex Chen
    email: alex.chen@example.com
  memberOf:
    - payments
~~~

Group entity có thể khai báo spec.members:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  title: Payments Engineering
spec:
  type: department
  profile:
    displayName: Payments Engineering
  children: []
  members:
    - e-1042
~~~

Ví dụ trên dùng short entity reference trong cùng namespace default. Trong code và hệ thống nhiều namespace, nên chuẩn hóa và so sánh entity reference đầy đủ như user:default/e-1042 và group:default/payments.

Hãy giữ quan hệ hai chiều nhất quán nếu cả User và Group đều khai báo membership. Nếu nguồn chỉ lưu một chiều, provider có thể xây dựng danh sách còn lại trong quá trình mapping.

### 3.4. Liên kết Component với Group owner

Component do team sở hữu có thể khai báo:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Provider HR tạo Group tương ứng. Catalog xử lý entity references và tạo relation ownership. Nếu Group chưa được đồng bộ, owner reference của Component sẽ chưa được resolve đúng.

Không để provider HR tự ghi đè Component. Repository hoặc CMDB được xác định là source of truth của Component phải chịu trách nhiệm về entity đó.

## 4. EntityProvider interface và lifecycle

Entity Provider triển khai interface từ package @backstage/plugin-catalog-node.

~~~ts
export interface EntityProvider {
  getProviderName(): string;
  connect(connection: EntityProviderConnection): Promise<void>;
}
~~~

Hai method chính:

- getProviderName(): trả tên duy nhất và ổn định cho từng provider instance.
- connect(connection): được Catalog gọi khi khởi tạo provider và cung cấp kết nối để gửi mutation.

Provider có thể tự điều khiển thời điểm đồng bộ. Một cách phổ biến là tạo scheduled task trong connect và gọi API theo lịch. Provider khác có thể lưu connection rồi nhận webhook hoặc subscribe event.

### 4.1. Provider identity

Mỗi provider instance sở hữu một bucket entity riêng trong Catalog. Catalog dùng tên trả về bởi getProviderName để nhận biết entity nào thuộc provider nào.

Tên cần:

- Duy nhất giữa các provider đang hoạt động.
- Ổn định qua các lần deploy.
- Bao gồm instance ID nếu một class phục vụ nhiều môi trường.
- Không phụ thuộc random UUID được tạo lại mỗi lần khởi động.

Ví dụ:

~~~ts
getProviderName(): string {
  return 'org-directory:' + this.id;
}
~~~

Với hai instance production và staging, tên provider sẽ là org-directory:production và org-directory:staging.

Nếu đổi tên provider sau khi đã đồng bộ, Catalog có thể xem tên mới là provider khác. Entity cũ có thể trở thành orphan provider data và bị xóa theo orphanProviderStrategy mặc định. Vì vậy, tên provider là một phần của định danh dữ liệu, không chỉ là tên log.

### 4.2. EntityProviderConnection

Provider dùng EntityProviderConnection để gửi thay đổi:

~~~ts
export interface EntityProviderConnection {
  applyMutation(mutation: EntityProviderMutation): Promise<void>;
  refresh(options: EntityProviderRefreshOptions): Promise<void>;
}
~~~

applyMutation nhận full hoặc delta mutation. refresh yêu cầu Catalog lên lịch xử lý lại các entity có refresh key phù hợp; nó không thay thế việc đồng bộ entity từ nguồn.

### 4.3. DeferredEntity

Mỗi entity được gửi vào Catalog dưới dạng DeferredEntity:

~~~ts
type DeferredEntity = {
  entity: Entity;
  locationKey?: string;
};
~~~

entity là User, Group, Component hoặc kind hợp lệ khác. locationKey là chuỗi opaque để phân biệt nguồn của entity và hỗ trợ xử lý xung đột. Với provider có nhiều instance, locationKey nên nhận diện rõ provider và instance.

## 5. Tạo backend module bằng Backstage CLI

Từ thư mục gốc Backstage, chạy:

~~~bash
yarn new --select catalog-provider-module
~~~

Khi CLI hỏi module ID, nhập ví dụ:

~~~text
org-directory-provider
~~~

Template tạo package tương tự:

~~~text
plugins/
  catalog-backend-module-org-directory-provider/
    config.d.ts
    package.json
    src/
      index.ts
      module.ts
      provider/
        OrgDirectoryProvider.ts
        OrgDirectoryProvider.test.ts
        readProviderConfigs.ts
~~~

Template tạo sẵn các phần quan trọng:

- Provider class triển khai EntityProvider.
- Cấu hình nhiều provider instance.
- Scheduler task và schedule parsing.
- Backend module để đăng ký provider.
- Test file cho provider.

Hãy giữ cấu trúc scaffold làm nền tảng. Tập trung thay phần đọc API và mapping entity theo hợp đồng của nguồn dữ liệu tổ chức.

### 5.1. Các package chính

Provider thường sử dụng:

~~~text
@backstage/backend-plugin-api
@backstage/config
@backstage/catalog-model
@backstage/plugin-catalog-node
~~~

- backend-plugin-api cung cấp logger, scheduler và createBackendModule.
- config cung cấp Config để đọc app-config.
- catalog-model cung cấp UserEntity, GroupEntity và annotation constants.
- plugin-catalog-node cung cấp EntityProvider, EntityProviderConnection và DeferredEntity.

Không import EntityProvider từ package frontend hoặc catalog React. Đây là API backend.

## 6. Triển khai provider cho HR Directory

Ví dụ này đồng bộ phòng ban và nhân viên từ API HR nội bộ.

API giả định trả về snapshot đầy đủ:

~~~json
{
  "complete": true,
  "departments": [
    {
      "code": "PAYMENTS",
      "displayName": "Payments Engineering",
      "members": [
        {
          "employeeId": "E-1042",
          "displayName": "Alex Chen",
          "email": "alex.chen@example.com"
        }
      ]
    }
  ]
}
~~~

Field complete cho biết response là snapshot đầy đủ. Nếu API chỉ trả một phần dữ liệu do pagination lỗi hoặc timeout, provider không được coi đó là snapshot hoàn chỉnh.

### 6.1. Khai báo type nguồn

~~~ts
export type DirectoryMember = {
  employeeId: string;
  displayName: string;
  email?: string;
  photoUrl?: string;
};

export type DirectoryDepartment = {
  code: string;
  displayName: string;
  members: DirectoryMember[];
};

export type DirectorySnapshot = {
  complete: boolean;
  departments: DirectoryDepartment[];
};
~~~

Type này mô tả response của API nội bộ, không phải Backstage entity. Provider chịu trách nhiệm chuyển đổi giữa hai mô hình.

### 6.2. Chuẩn hóa entity name

~~~ts
export function toEntityName(value: string): string {
  const name = value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

  if (!name) {
    throw new Error('Cannot create entity name from an empty identifier');
  }

  return name;
}
~~~

Trong production, nên ưu tiên source ID đã chuẩn hóa sẵn. Hàm trên là ví dụ chuyển employee ID và department code thành entity name. Cần phát hiện collision sau khi chuẩn hóa.

### 6.3. Map Group và User thành DeferredEntity

~~~ts
import {
  ANNOTATION_LOCATION,
  ANNOTATION_ORIGIN_LOCATION,
  GroupEntity,
  UserEntity,
} from '@backstage/catalog-model';
import { DeferredEntity } from '@backstage/plugin-catalog-node';

export function mapDirectorySnapshot(
  snapshot: DirectorySnapshot,
  source: string,
  locationKey: string,
): DeferredEntity[] {
  if (snapshot.complete !== true) {
    throw new Error('Directory response is not a complete snapshot');
  }

  if (!Array.isArray(snapshot.departments)) {
    throw new Error('Directory response has no departments array');
  }

  const location = 'hr-directory:' + source;
  const groups: GroupEntity[] = [];
  const users = new Map<
    string,
    { member: DirectoryMember; memberOf: Set<string> }
  >();
  const seenGroups = new Set<string>();

  for (const department of snapshot.departments) {
    const groupName = toEntityName(department.code);
    const groupRef = 'group:default/' + groupName;

    if (seenGroups.has(groupRef)) {
      throw new Error('Duplicate group reference: ' + groupRef);
    }
    seenGroups.add(groupRef);

    if (!Array.isArray(department.members)) {
      throw new Error('Department has invalid members: ' + groupRef);
    }

    const memberRefs: string[] = [];

    for (const member of department.members) {
      const userName = toEntityName(member.employeeId);
      const userRef = 'user:default/' + userName;

      if (!member.displayName) {
        throw new Error('User is missing displayName: ' + userRef);
      }

      memberRefs.push(userRef);

      const existing = users.get(userRef);
      if (existing) {
        if (
          existing.member.displayName !== member.displayName ||
          existing.member.email !== member.email
        ) {
          throw new Error('Conflicting profile data for ' + userRef);
        }
        existing.memberOf.add(groupRef);
      } else {
        users.set(userRef, {
          member,
          memberOf: new Set([groupRef]),
        });
      }
    }

    groups.push({
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Group',
      metadata: {
        name: groupName,
        title: department.displayName,
        annotations: {
          [ANNOTATION_LOCATION]: location,
          [ANNOTATION_ORIGIN_LOCATION]: location,
        },
      },
      spec: {
        type: 'department',
        profile: {
          displayName: department.displayName,
        },
        children: [],
        members: memberRefs,
      },
    });
  }

  const userEntities: UserEntity[] = Array.from(users.entries()).map(
    ([userRef, value]) => {
      const userName = userRef.replace('user:default/', '');
      const member = value.member;

      return {
        apiVersion: 'backstage.io/v1alpha1',
        kind: 'User',
        metadata: {
          name: userName,
          title: member.displayName,
          annotations: {
            [ANNOTATION_LOCATION]: location,
            [ANNOTATION_ORIGIN_LOCATION]: location,
          },
        },
        spec: {
          profile: {
            displayName: member.displayName,
            ...(member.email ? { email: member.email } : {}),
            ...(member.photoUrl ? { picture: member.photoUrl } : {}),
          },
          memberOf: Array.from(value.memberOf),
        },
      };
    },
  );

  return [...groups, ...userEntities].map(entity => ({
    entity,
    locationKey,
  }));
}
~~~

Mapping này thực hiện một số việc:

- Tạo Group từ từng department.
- Tạo User từ employee ID ổn định.
- Tạo memberOf và members để biểu diễn quan hệ tổ chức.
- Cho phép một nhân viên thuộc nhiều Group.
- Phát hiện Group reference trùng và profile của cùng User không nhất quán.
- Thêm managed-by-location và managed-by-origin-location.
- Gắn locationKey để Catalog nhận biết nguồn sở hữu.

Nếu nguồn cho phép một nhân viên xuất hiện trong nhiều department, code gom membership vào một User entity. Không phát nhiều User entity có cùng entity reference.

### 6.4. Vì sao cần hai managed-by annotations?

Mỗi DeferredEntity do provider gửi cần có hai annotation:

- backstage.io/managed-by-location: nguồn trực tiếp quản lý entity.
- backstage.io/managed-by-origin-location: nguồn gốc đã tạo ra entity.

Nếu thiếu các annotation này, Catalog có thể không hiển thị entity và phát warning logs. Dùng constants ANNOTATION_LOCATION và ANNOTATION_ORIGIN_LOCATION để tránh gõ sai key.

Location reference thường có dạng type:target. Ví dụ hr-directory:https://directory.example.internal/api/v1/organization. Đây là metadata chỉ nguồn dữ liệu, không phải URL giao diện người dùng cần mở.

### 6.5. Không dùng thông tin cá nhân quá mức

Chỉ đồng bộ field cần cho developer portal. Thông thường, displayName, business email và ảnh đại diện đã đủ. Tránh đồng bộ ngày sinh, số điện thoại cá nhân, địa chỉ nhà, thông tin lương, đánh giá hiệu suất hoặc dữ liệu HR nhạy cảm.

Xác định ai được xem User/Group profile và tuân thủ chính sách bảo vệ dữ liệu của tổ chức. Nếu nguồn không cho phép chia sẻ email hoặc picture trong Catalog, bỏ các field đó khỏi mapping.

## 7. Hoàn thiện OrgDirectoryProvider

Provider sử dụng Scheduler Service để đồng bộ snapshot theo lịch. Mỗi lần chạy chỉ gọi applyMutation sau khi đọc và kiểm tra toàn bộ dữ liệu thành công.

~~~ts
import { randomUUID } from 'node:crypto';
import {
  LoggerService,
  SchedulerService,
  SchedulerServiceTaskRunner,
} from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DeferredEntity,
  EntityProvider,
  EntityProviderConnection,
} from '@backstage/plugin-catalog-node';
import { readProviderConfigs } from './readProviderConfigs';
import {
  DirectorySnapshot,
  mapDirectorySnapshot,
} from './mapDirectorySnapshot';

type ProviderOptions = {
  id: string;
  target: string;
  token?: string;
  logger: LoggerService;
  taskRunner: SchedulerServiceTaskRunner;
};

export class OrgDirectoryProvider implements EntityProvider {
  readonly #id: string;
  readonly #target: string;
  readonly #token?: string;
  readonly #logger: LoggerService;
  readonly #taskRunner: SchedulerServiceTaskRunner;

  constructor(options: ProviderOptions) {
    this.#id = options.id;
    this.#target = options.target;
    this.#token = options.token;
    this.#logger = options.logger;
    this.#taskRunner = options.taskRunner;
  }

  static fromConfig(
    configRoot: Config,
    options: {
      logger: LoggerService;
      scheduler: SchedulerService;
    },
  ): OrgDirectoryProvider[] {
    return readProviderConfigs(configRoot).map(providerConfig => {
      return new OrgDirectoryProvider({
        id: providerConfig.id,
        target: providerConfig.target,
        token: providerConfig.token,
        logger: options.logger,
        taskRunner: options.scheduler.createScheduledTaskRunner(
          providerConfig.schedule,
        ),
      });
    });
  }

  getProviderName(): string {
    return 'org-directory:' + this.#id;
  }

  async connect(connection: EntityProviderConnection): Promise<void> {
    const taskId = this.getProviderName() + ':refresh';

    await this.#taskRunner.run({
      id: taskId,
      fn: async () => {
        const logger = this.#logger.child({
          taskId,
          taskInstanceId: randomUUID(),
        });

        try {
          const entities = await this.read({ logger });
          logger.info('Read ' + entities.length + ' organization entities');

          await connection.applyMutation({
            type: 'full',
            entities,
          });
        } catch (error) {
          logger.error('Organization directory refresh failed', error);
        }
      },
    });
  }

  private async read(options: {
    logger: LoggerService;
  }): Promise<DeferredEntity[]> {
    const { logger } = options;
    logger.info('Reading organization directory from ' + this.#target);

    const response = await fetch(this.#target, {
      headers: this.#token
        ? { Authorization: 'Bearer ' + this.#token }
        : undefined,
    });

    if (!response.ok) {
      throw new Error(
        'Organization API returned HTTP ' + response.status,
      );
    }

    const snapshot = (await response.json()) as DirectorySnapshot;

    if (snapshot.complete !== true) {
      throw new Error('Organization API returned an incomplete snapshot');
    }

    const entities = mapDirectorySnapshot(
      snapshot,
      this.#target,
      this.getProviderName(),
    );

    return entities;
  }
}
~~~

Đây là cấu trúc minh họa dựa trên template provider module. Tên và kiểu dữ liệu của readProviderConfigs được CLI sinh ra. Giữ parser được sinh bởi template và chỉnh config schema theo field target, token và schedule của nguồn tổ chức.

### 7.1. Tại sao không gửi mutation trước khi đọc xong?

Giả sử API có 5 trang nhưng trang cuối trả 503. Nếu provider đã gửi full mutation với 4 trang đầu, Catalog có thể hiểu rằng snapshot chỉ có 4 trang và xóa các entity thuộc trang cuối.

Với full snapshot, hãy:

1. Đọc đủ tất cả trang.
2. Xác nhận response đầy đủ.
3. Validate cấu trúc và entity references.
4. Chỉ sau đó mới gọi applyMutation.
5. Nếu bất kỳ bước nào thất bại, không gửi snapshot thiếu.

Đối với nguồn rất lớn, dùng incremental provider để không phải giữ toàn bộ snapshot trong bộ nhớ.

### 7.2. Xử lý empty snapshot

Một API có thể trả HTTP 200 và danh sách rỗng do lỗi truy vấn, sai quyền hoặc nguồn đang bảo trì. Nếu provider gửi full mutation rỗng, toàn bộ entity trong bucket của nó có thể bị xóa.

Hãy xác định rõ một snapshot rỗng có hợp lệ hay không. Có thể kiểm tra trường complete, tổng số bản ghi, minimum expected count hoặc cờ trạng thái từ API. Nếu nguồn tổ chức không thể hợp lệ ở trạng thái rỗng, hãy từ chối snapshot rỗng và phát cảnh báo.

## 8. Đăng ký provider trong backend module

Backend module dùng extension point của Catalog để thêm provider.

File module.ts:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { OrgDirectoryProvider } from './provider/OrgDirectoryProvider';

export const catalogModuleOrgDirectory = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'org-directory-provider',
  register({ registerInit }) {
    registerInit({
      deps: {
        logger: coreServices.logger,
        config: coreServices.rootConfig,
        scheduler: coreServices.scheduler,
        processing: catalogProcessingExtensionPoint,
      },
      async init({ logger, scheduler, config, processing }) {
        const providers = OrgDirectoryProvider.fromConfig(config, {
          logger,
          scheduler,
        });

        processing.addEntityProvider(providers);
      },
    });
  },
});
~~~

File index.ts:

~~~ts
export { catalogModuleOrgDirectory as default } from './module';
~~~

### 8.1. Extension point của Catalog

catalogProcessingExtensionPoint cho phép module mở rộng Catalog processing. Provider được đăng ký bằng:

~~~ts
processing.addEntityProvider(providers);
~~~

Module có pluginId là catalog vì nó mở rộng Catalog backend. moduleId cần duy nhất trong phạm vi plugin.

Module dùng coreServices.logger, rootConfig và scheduler để tạo provider theo cấu hình. Không tự tạo logger hoặc scheduler mới nếu service của Backstage đã đáp ứng yêu cầu.

### 8.2. Thêm module vào backend

Ví dụ packages/backend/src/index.ts:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('./plugins/catalog-backend-module-org-directory-provider'),
);

backend.start();
~~~

CLI scaffold có thể cập nhật backend package và registration sẵn. Kiểm tra đường dẫn được tạo trong workspace thực tế và bảo đảm module được nạp cùng Catalog backend.

## 9. Cấu hình provider trong app-config.yaml

Ví dụ cấu hình hai instance:

~~~yaml
catalog:
  providers:
    orgDirectory:
      production:
        target: https://directory-api.example.internal/v1/organization
        token: ORG_DIRECTORY_PRODUCTION_TOKEN
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
      staging:
        target: https://directory-api.staging.example.internal/v1/organization
        token: ORG_DIRECTORY_STAGING_TOKEN
        schedule:
          frequency:
            hours: 1
          timeout:
            minutes: 3
~~~

Trong triển khai thực tế, token phải được lấy từ environment variable hoặc secret manager thông qua cơ chế cấu hình của Backstage. Các chuỗi token ở trên chỉ là tên placeholder minh họa, không phải credential thật.

### 9.1. Cấu hình nhiều instance

Một provider class có thể phục vụ nhiều nguồn:

- production: HR Directory production.
- staging: HR Directory staging.
- subsidiary-a: directory của công ty thành viên.
- subsidiary-b: directory của một tổ chức khác.

Mỗi instance cần ID, target, schedule và provider name riêng. Entity reference giữa các instance cần có namespace hoặc naming strategy để tránh trùng.

### 9.2. Schedule và timeout

| Cấu hình | Ý nghĩa |
| --- | --- |
| frequency | Khoảng thời gian giữa các lần đồng bộ |
| timeout | Thời gian tối đa cho một lần chạy |
| initialDelay | Thời gian chờ trước lần chạy đầu nếu schedule parser hỗ trợ |
| target | API endpoint của nguồn dữ liệu |
| token | Credential đọc API nếu cần |

Template hiện hành mặc định schedule 30 phút và timeout 3 phút nếu không khai báo schedule. Hãy benchmark API thực tế và đặt timeout lớn hơn thời gian đồng bộ bình thường nhưng vẫn có giới hạn.

### 9.3. Tạm disable provider

Có thể tắt một provider bằng catalog.providerOptions theo tên provider:

~~~yaml
catalog:
  providerOptions:
    org-directory:production:
      disabled: true
~~~

Với YAML, có thể quote provider key để tránh parser diễn giải dấu hai chấm:

~~~yaml
catalog:
  providerOptions:
    "org-directory:production":
      disabled: true
~~~

Tên key phải khớp chính xác kết quả getProviderName. Disable provider không phải là cách xóa dữ liệu nguồn; hãy xác minh hành vi orphan provider và chính sách giữ entity trước khi triển khai.

## 10. Full mutation và delta mutation

EntityProviderConnection.applyMutation nhận hai loại mutation.

### 10.1. Full mutation

Full mutation thay toàn bộ entity trong bucket của provider bằng snapshot mới:

~~~ts
await connection.applyMutation({
  type: 'full',
  entities: entities,
});
~~~

Catalog tính toán delta nội bộ giữa snapshot trước và snapshot mới. Đây là cách đơn giản khi nguồn có thể cung cấp đầy đủ dữ liệu.

Ưu điểm:

- Khôi phục trạng thái sau khi Backstage ngừng hoạt động.
- Không cần lưu event cursor dài hạn.
- Entity bị xóa khỏi nguồn sẽ bị loại khỏi bucket sau lần snapshot thành công.
- Logic đồng bộ dễ kiểm thử.

Nhược điểm:

- Phải đọc toàn bộ nguồn.
- Cần giữ snapshot trong bộ nhớ nếu dùng provider thông thường.
- Một lần sync lớn có thể tạo nhiều công việc processing.

### 10.2. Delta mutation

Delta mutation chỉ thêm/cập nhật hoặc xóa entity cụ thể:

~~~ts
await connection.applyMutation({
  type: 'delta',
  added: [
    {
      entity: updatedUser,
      locationKey: this.getProviderName(),
    },
  ],
  removed: [
    {
      entityRef: 'user:default/e-1042',
      locationKey: this.getProviderName(),
    },
  ],
});
~~~

Dùng delta khi nguồn có event rõ ràng như user-created, user-updated, department-deleted hoặc repository-registered.

### 10.3. So sánh hai cách

| Tiêu chí | Full | Delta |
| --- | --- | --- |
| Dữ liệu đầu vào | Snapshot hoàn chỉnh | Event hoặc thay đổi cụ thể |
| Xử lý xóa | Entity không còn trong snapshot | Gửi removed rõ ràng |
| Phục hồi sau downtime | Dễ hơn khi có thể đọc snapshot mới | Cần replay event hoặc reconciliation |
| Memory | Có thể cần giữ toàn bộ tập entity | Thấp hơn |
| Phù hợp | HR/CMDB vừa và nhỏ, API có snapshot | Webhook/event stream |
| Rủi ro | Snapshot thiếu có thể xóa nhầm nhiều entity | Bỏ lỡ hoặc sai thứ tự event gây lệch dữ liệu |

### 10.4. Event-driven provider cần idempotency

Nếu dùng webhook:

- Xác minh chữ ký webhook.
- Xác minh nguồn gửi và tenant.
- Dùng event ID để chống xử lý lặp.
- Kiểm tra version/sequence để tránh event cũ ghi đè event mới.
- Dùng entity reference ổn định.
- Xử lý retry và event out-of-order.
- Có periodic reconciliation nếu nguồn cho phép.

Không giả định Backstage tự replay webhook đã mất khi backend offline. Provider phải có chiến lược phục hồi từ event log hoặc snapshot nguồn.

## 11. locationKey và xung đột entity

locationKey là chuỗi opaque gắn với DeferredEntity. Nó giúp Catalog biết entity đến từ provider instance nào và ngăn nguồn khác ghi đè entity mà nó không sở hữu.

Ví dụ:

~~~ts
const locationKey = this.getProviderName();

const deferredEntity = {
  entity: userEntity,
  locationKey,
};
~~~

Các nguyên tắc:

- Dùng locationKey ổn định qua các lần sync.
- Không tạo random key mới mỗi lần chạy.
- Bao gồm provider instance nếu có nhiều môi trường.
- Không dùng cùng key cho hai nguồn không liên quan.
- Không để hai provider cùng phát ra một entity reference nếu không có thiết kế ownership rõ.

Entity reference được xác định bởi kind, namespace và name. Nếu hai nguồn cùng tạo user:default/e-1042, Catalog phải xử lý xung đột. locationKey giúp kiểm soát nguồn sở hữu, nhưng không thay thế việc thiết kế source of truth.

### 11.1. Entity ownership và source of truth

Một quy ước hữu ích:

| Entity kind | Nguồn sở hữu | Provider/ingestion |
| --- | --- | --- |
| User, Group | HR/Identity Directory | org-directory provider |
| Component | Repository hoặc service registry | GitHub/SCM discovery hoặc descriptor |
| API | Repository chứa contract | Catalog descriptor |
| Resource | CMDB/cloud inventory | CMDB provider |
| System, Domain | Architecture registry hoặc platform governance | Provider hoặc descriptor có owner rõ |

Không để hai hệ thống cùng quản lý một entity nếu chưa có cơ chế merge/ownership được xác định. Khi cần hợp nhất dữ liệu, hãy chọn một nguồn authoritative và dùng processor để enrich từ nguồn phụ.

## 12. Validation, bảo mật và quyền dữ liệu

Entity Provider thường được tin cậy vì nó là code chạy trong backend và có quyền gửi entity trực tiếp vào Catalog. Do đó, provider cần kiểm soát đầu vào và phạm vi dữ liệu ngay trong implementation.

### 12.1. Chỉ phát các kind được cho phép

Nếu HR provider chỉ có trách nhiệm tạo User và Group, hãy cố định mapping ở hai kind đó. Không nhận một trường kind tùy ý từ API rồi chuyển nguyên vào Catalog.

Không dựa vào catalog.rules như một lớp lọc duy nhất cho mọi provider trực tiếp phát entity. Rules cấu hình Catalog có ngữ cảnh riêng, đặc biệt với entities được đọc qua Location. Provider phải có allowlist và validation riêng cho dữ liệu nó phát ra.

### 12.2. Credential của backend

- Dùng token chỉ có quyền đọc.
- Lưu token trong secret manager hoặc environment config.
- Không ghi Authorization header vào log.
- Không đưa token vào annotation hoặc metadata.
- Không log response chứa dữ liệu HR nhạy cảm.
- Giới hạn host và endpoint theo cấu hình đã kiểm soát.
- Dùng TLS và xác minh certificate.
- Đặt timeout và retry có giới hạn.
- Rotate token theo chính sách tổ chức.

### 12.3. Tối thiểu hóa dữ liệu

Catalog là nơi nhiều developer có thể tra cứu. Không đưa tất cả field từ HR hoặc CMDB vào entity chỉ vì API có sẵn.

Hãy lập danh sách field được phép đồng bộ và mục đích sử dụng. Dữ liệu nhạy cảm không cần cho developer discovery nên ở lại hệ thống nguồn với access control phù hợp.

### 12.4. Catalog rules và provider filters

Catalog rules cấu hình các kind được phép ingest từ Location. Provider custom cần tự xác định các kind mà nó phát ra và validate chúng trước khi gọi applyMutation.

Nếu provider nhận Location entity để discovery descriptor, hãy kiểm tra các rule áp dụng cho Location và nguồn được phép. Nếu provider trực tiếp tạo User/Group, đừng coi allowlist của Location là filter thay thế cho logic provider.

### 12.5. Quyền truy cập Catalog không thay thế quyền HR

Nếu User/Group entity chứa email, avatar hoặc metadata nội bộ, xác định rõ ai có quyền xem Catalog. Không giả định mọi dữ liệu HR có thể công khai cho toàn bộ developer chỉ vì Backstage có trang User.

## 13. Nguồn dữ liệu lớn và incremental provider

Provider thông thường phù hợp với snapshot vừa và có thể tải hết vào bộ nhớ. Nếu nguồn có hàng trăm nghìn entity hoặc API chỉ cho phép đọc từng trang, hãy đánh giá incremental entity provider.

Backstage có package:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-incremental-ingestion
~~~

Backend registration:

~~~ts
backend.add(
  import('@backstage/plugin-catalog-backend-module-incremental-ingestion'),
);
~~~

Incremental provider có interface riêng với ba method:

- getProviderName(): định danh ổn định.
- around(burst): tạo và dọn client/context cho một burst.
- next(context, cursor): đọc trang tiếp theo và trả cursor.

### 13.1. Cơ chế burst và mark-and-sweep

Incremental ingestion chia một lần đồng bộ lớn thành nhiều burst ngắn:

1. Đọc một hoặc nhiều page trong burst.
2. Mark các entity đã gặp trong chu kỳ.
3. Commit entities bằng delta mutation.
4. Nghỉ một khoảng để Catalog processing theo kịp.
5. Tiếp tục với cursor kế tiếp.
6. Khi nguồn hết trang, xóa entities cũ không được mark trong chu kỳ.
7. Nghỉ rest interval trước chu kỳ tiếp theo.

Cách này giữ memory ổn định và giảm áp lực lên processing queue.

### 13.2. Khi nào nên dùng incremental provider?

| Đặc điểm nguồn | Provider thường | Incremental provider |
| --- | --- | --- |
| Vài trăm/vài nghìn entity | Phù hợp | Có thể quá phức tạp |
| Hàng trăm nghìn entity | Có thể tốn bộ nhớ | Phù hợp hơn |
| API có pagination | Có thể gom toàn bộ nếu đủ nhỏ | Đọc theo page |
| Cần kiểm soát backoff | Tự triển khai | Có cơ chế cấu hình |
| Nguồn có event bị mất | Full snapshot có thể reconcile | Mark-and-sweep hỗ trợ reconciliation |
| Cần ingest liên tục nhưng giữ pressure ổn định | Cần tự thiết kế | Có burst interval |

### 13.3. Các điều kiện quan trọng

Incremental provider yêu cầu:

- Cursor có thể serialize thành JSON.
- API client stateless vì mỗi iteration có thể chạy ở replica khác.
- Postgres có đủ dung lượng lưu trạng thái và ingestion marks.
- Backoff phù hợp với giới hạn API.
- rejectRemovalsAbovePercentage để ngăn xóa quá nhiều entity trong một chu kỳ.
- rejectEmptySourceCollections để tránh một response rỗng xóa toàn bộ nguồn.

Đừng chuyển sang incremental chỉ vì API có pagination. Nếu số entity còn nhỏ và full snapshot chạy ổn định, provider thông thường dễ vận hành hơn.

## 14. Kiểm thử provider

Template scaffold tạo sẵn test file. Nên tách mapping thành hàm thuần như mapDirectorySnapshot để kiểm tra entity output mà không phải khởi tạo toàn bộ backend.

### 14.1. Test mapping

~~~ts
import { ANNOTATION_LOCATION } from '@backstage/catalog-model';
import { mapDirectorySnapshot } from './mapDirectorySnapshot';

describe('mapDirectorySnapshot', () => {
  it('maps departments and members to Group and User entities', () => {
    const result = mapDirectorySnapshot(
      {
        complete: true,
        departments: [
          {
            code: 'PAYMENTS',
            displayName: 'Payments Engineering',
            members: [
              {
                employeeId: 'E-1042',
                displayName: 'Alex Chen',
                email: 'alex.chen@example.com',
              },
            ],
          },
        ],
      },
      'https://directory.example.internal/v1/organization',
      'org-directory:production',
    );

    const group = result.find(item => item.entity.kind === 'Group');
    const user = result.find(item => item.entity.kind === 'User');

    expect(group?.entity.metadata.name).toBe('payments');
    expect(user?.entity.metadata.name).toBe('e-1042');
    expect(user?.entity.metadata.annotations?.[ANNOTATION_LOCATION]).toBe(
      'hr-directory:https://directory.example.internal/v1/organization',
    );
    expect(user?.locationKey).toBe('org-directory:production');
  });
});
~~~

### 14.2. Các trường hợp cần kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Snapshot hợp lệ | Tạo đúng Group và User |
| Một User thuộc nhiều Group | Một User entity có nhiều memberOf |
| Employee ID trùng nhưng profile khác | Provider báo lỗi mapping |
| Department code trùng | Provider báo lỗi duplicate group |
| ID không thể chuẩn hóa | Provider từ chối entity |
| Thiếu displayName | Provider báo lỗi dữ liệu |
| Snapshot complete=false | Không gửi mutation |
| API trả 401/403 | Ghi nhận lỗi xác thực |
| API trả 429/5xx | Không gửi snapshot thiếu; retry ở lần chạy phù hợp |
| API trả empty snapshot bất thường | Bảo vệ bucket khỏi bị xóa ngoài ý muốn |
| User bị xóa khỏi HR | User bị loại sau full snapshot thành công |
| User chuyển Group | Membership được cập nhật |
| Department đổi display name | Group name ổn định, title/profile cập nhật |
| Provider instance đổi ID | Phát hiện thay đổi provider identity trước deploy |

### 14.3. Test applyMutation

Dùng mock EntityProviderConnection để xác minh:

- connect đăng ký scheduled task.
- Task đọc nguồn đúng target.
- applyMutation nhận type full sau khi snapshot hợp lệ.
- Không gọi applyMutation khi API lỗi hoặc snapshot không đầy đủ.
- locationKey được gắn vào mọi entity.
- Delta mutation có removed entity reference đúng khi nhận event xóa.

Không chỉ test rằng API trả 200. Cần kiểm tra entity reference, owner, memberOf, annotation và hành vi khi dữ liệu bị xóa.

## 15. Vận hành và xử lý lỗi

### 15.1. Logging

Log các thông tin có ích cho vận hành:

- Provider name và instance ID.
- Thời điểm bắt đầu/kết thúc.
- Target đã cấu hình.
- Số page và entity đã đọc.
- Số User/Group thêm, sửa hoặc xóa nếu có thống kê.
- Thời gian API và lỗi HTTP.
- Snapshot có hoàn chỉnh không.

Không log token, email hàng loạt, toàn bộ HR payload hoặc dữ liệu nhạy cảm.

### 15.2. Monitoring

Theo dõi các chỉ số:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Last successful sync | Lần đồng bộ thành công gần nhất |
| Sync duration | Thời gian đọc và map dữ liệu |
| Entity count | Số User/Group được cung cấp |
| Failed sync count | Số lần API hoặc mapping thất bại |
| Snapshot completeness | Nguồn có trả đủ dữ liệu không |
| Processing errors | Lỗi sau khi entity được ingest |
| Orphan provider entities | Entity còn sót khi provider bị đổi hoặc ngừng |
| API rate limit | Nguy cơ bị nguồn giới hạn request |

Nếu có thể, ghi timestamp lần đồng bộ gần nhất để Platform team phân biệt dữ liệu Catalog cũ với trạng thái hiện tại của nguồn.

### 15.3. Phân biệt ingestion error và processing error

Provider có thể gửi entity thành công nhưng entity vẫn không xuất hiện trên Catalog UI vì lỗi ở processing hoặc stitching.

Kiểm tra theo thứ tự:

1. Provider có chạy không?
2. API nguồn trả dữ liệu đầy đủ không?
3. applyMutation có được gọi không?
4. Entity có đủ apiVersion, kind và metadata.name không?
5. Hai managed-by annotations có tồn tại không?
6. Processing logs có policy/schema error không?
7. Relations có trỏ tới entity reference tồn tại không?
8. Catalog API đã trả entity cuối cùng chưa?

### 15.4. Xử lý lỗi API

- Kiểm tra response.ok và status code.
- Đặt timeout.
- Retry 429/5xx có giới hạn.
- Tôn trọng Retry-After nếu API cung cấp.
- Không retry vô hạn.
- Không chuyển lỗi thành snapshot rỗng.
- Không gửi partial snapshot bằng full mutation.
- Log lỗi có context nhưng không chứa secret.

Nếu provider bắt lỗi trong scheduled task, lần chạy sau vẫn có thể tiếp tục theo lịch. Cần alert khi quá nhiều lần liên tiếp thất bại để dữ liệu cũ không tồn tại mà không ai nhận ra.

## 16. Quản lý vòng đời và dữ liệu orphan

Entity Provider quản lý một bucket entity theo provider name. Khi provider gửi mutation xóa entity, Catalog xóa entity và dữ liệu phụ trợ được tạo từ entity đó.

Khi provider không còn được cấu hình, Catalog mặc định có thể tự động xóa entities mà provider đó đã cung cấp. Có thể giữ chúng bằng:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

Nếu muốn giữ entity sau khi provider ngừng hoạt động, hãy xác định rõ:

- Ai sẽ tiếp tục quản lý entity?
- Entity có cần chuyển sang YAML descriptor hoặc provider khác không?
- Có cần giữ annotation nguồn cũ không?
- Có cần archive thay vì xóa?
- Ai chịu trách nhiệm xử lý entity stale?

Không đổi getProviderName chỉ để đổi tên hiển thị. Nếu phải đổi provider identity, cần migration plan để chuyển quyền sở hữu dữ liệu và tránh xóa nhầm entity.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider không chạy | Module chưa đăng ký hoặc schedule không hợp lệ | Kiểm tra backend index, module và scheduler logs |
| Không thấy User/Group | Thiếu managed-by annotations hoặc mapping lỗi | Kiểm tra DeferredEntity output |
| Entity xuất hiện nhưng thiếu relation | Entity reference sai namespace/name | Kiểm tra spec.memberOf và spec.members |
| Component owner không resolve | Group chưa được đồng bộ hoặc owner ref sai | Kiểm tra Group entity và owner reference |
| Entity bị xóa hàng loạt | Full snapshot không đầy đủ hoặc trả rỗng | Kiểm tra complete flag và guard empty snapshot |
| Entity trùng lặp | ID nguồn không ổn định hoặc chuẩn hóa bị collision | Dùng immutable ID và kiểm tra duplicate refs |
| Provider bị coi là nguồn mới | getProviderName thay đổi | Khôi phục provider name hoặc migration dữ liệu |
| Entity từ provider khác bị ghi đè | locationKey/ownership thiết kế sai | Kiểm tra provider identity và locationKey |
| API trả 401/403 | Token sai hoặc thiếu scope | Kiểm tra secret và read-only permission |
| API trả 429 | Đồng bộ quá thường xuyên | Giảm frequency, backoff và tôn trọng Retry-After |
| Provider timeout | Nguồn lớn hoặc endpoint chậm | Phân trang, tăng timeout hợp lý hoặc dùng incremental provider |
| Dữ liệu Catalog bị cũ | Scheduled task thất bại liên tục | Theo dõi last successful sync và alert |
| Provider tạo User thiếu email | API không trả email hoặc mapping bỏ sót | Kiểm tra source contract và policy dữ liệu |
| Group có members sai | Nguồn trả membership trùng hoặc mapping sai | Validate membership và stable ID |
| Processing có lỗi dù ingestion thành công | Entity schema/policy không hợp lệ | Kiểm tra Catalog processing errors |
| Xóa provider làm mất entity | orphanProviderStrategy mặc định remove | Khôi phục provider hoặc dùng keep theo retention plan |

### 17.1. Provider không xuất hiện sau khi đăng ký module

Kiểm tra:

- Catalog backend đã được cài.
- Module có pluginId catalog.
- moduleId không trùng.
- catalogProcessingExtensionPoint được inject đúng.
- processing.addEntityProvider được gọi.
- Provider name duy nhất.
- Config parser tìm thấy ít nhất một instance.

### 17.2. Entity không hiển thị dù API thành công

Đọc output của mapper trước khi gọi applyMutation. Xác minh kind, apiVersion, metadata.name, namespace và hai managed-by annotations. Sau đó kiểm tra processing error và entity reference.

### 17.3. Một lần chạy xóa quá nhiều entity

Nếu provider dùng full mutation, so sánh số entity với lần chạy thành công gần nhất. Nếu số lượng giảm đột ngột, từ chối snapshot hoặc yêu cầu xác nhận trước khi commit. Một số nguồn có thể tạm thời trả partial data nhưng vẫn dùng HTTP 200.

### 17.4. Provider bị orphan sau khi đổi tên

Kiểm tra getProviderName trước và sau deploy. Nếu tên thay đổi, Catalog có thể coi đó là provider mới và xử lý dữ liệu cũ theo orphanProviderStrategy. Khôi phục tên cũ hoặc thực hiện migration có kế hoạch.

## 18. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform Engineering muốn dùng HR Directory làm nguồn chính thức của User và Group.

Hãy triển khai provider trong môi trường staging:

1. Scaffold module bằng yarn new --select catalog-provider-module.
2. Khai báo API response cho departments và members.
3. Dùng employeeId làm User identifier ổn định.
4. Dùng department code làm Group identifier.
5. Tạo UserEntity và GroupEntity.
6. Tạo memberOf và members relation.
7. Gắn ANNOTATION_LOCATION và ANNOTATION_ORIGIN_LOCATION.
8. Tạo locationKey ổn định theo provider instance.
9. Triển khai EntityProvider và scheduled task.
10. Đăng ký qua catalogProcessingExtensionPoint.
11. Cấu hình production/staging instance và secret riêng.
12. Chạy full snapshot và kiểm tra entity trong Catalog.
13. Cập nhật một nhân viên sang nhóm khác và xác minh relation.
14. Xóa một nhân viên trong nguồn staging và xác minh entity bị loại sau lần sync thành công.
15. Thử response complete=false và xác minh provider không gửi full mutation.
16. Kiểm thử duplicate ID, thiếu displayName, API 401/429/500 và snapshot rỗng.
17. Thử disable provider bằng catalog.providerOptions.
18. Đánh giá orphanProviderStrategy trước khi gỡ module.

**Gợi ý đối chiếu:**

- EntityProvider có getProviderName và connect.
- EntityProviderConnection.applyMutation nhận full hoặc delta.
- getProviderName phải duy nhất và ổn định.
- Mỗi DeferredEntity cần hai managed-by annotations.
- locationKey giúp Catalog xác định nguồn entity.
- User/Group relation cần entity reference đúng namespace.
- Provider thông thường phù hợp với snapshot vừa và nhỏ.
- Incremental provider phù hợp với nguồn rất lớn và phân trang.
- Không gửi full mutation khi snapshot không đầy đủ.
- Không đưa dữ liệu HR nhạy cảm không cần thiết vào Catalog.

## 19. Checklist production

- [ ] Nguồn dữ liệu và owner của source of truth đã được xác định.
- [ ] Chỉ đồng bộ entity kind thuộc trách nhiệm của provider.
- [ ] Entity reference dùng ID ổn định.
- [ ] Chuẩn hóa name không tạo collision.
- [ ] User/Group ownership và membership được mapping đúng.
- [ ] Entity có apiVersion, kind và metadata.name hợp lệ.
- [ ] Có ANNOTATION_LOCATION và ANNOTATION_ORIGIN_LOCATION.
- [ ] getProviderName duy nhất và ổn định.
- [ ] locationKey ổn định theo provider instance.
- [ ] Full mutation chỉ chạy với snapshot đầy đủ.
- [ ] Có guard cho snapshot rỗng hoặc giảm số lượng bất thường.
- [ ] Delta event có idempotency và xử lý event out-of-order.
- [ ] Pagination và memory được đánh giá.
- [ ] Nguồn lớn đã cân nhắc incremental provider.
- [ ] Credential có quyền đọc tối thiểu.
- [ ] Token được lưu trong secret manager/environment.
- [ ] Không log dữ liệu nhạy cảm.
- [ ] Schedule và timeout được benchmark.
- [ ] Có test mapping, API error, duplicate và deletion.
- [ ] Có monitoring last successful sync và entity count.
- [ ] Có cảnh báo khi provider thất bại liên tục.
- [ ] Có chính sách orphanProviderStrategy và retention.
- [ ] Có staging validation trước production.

## 20. Ghi nhớ

- Entity Provider đưa entity gốc từ hệ thống authoritative vào Software Catalog.
- Provider khác processor: provider ingest dữ liệu; processor xử lý entity trong Catalog loop.
- Dùng provider khi cần đồng bộ API/CMDB/HR theo lịch hoặc event.
- Backstage CLI có template catalog-provider-module.
- EntityProvider triển khai getProviderName và connect.
- EntityProviderConnection.applyMutation hỗ trợ full và delta.
- getProviderName phải duy nhất và ổn định.
- DeferredEntity có entity và locationKey.
- Entity cần managed-by-location và managed-by-origin-location annotations.
- Full mutation phù hợp với snapshot đầy đủ; delta phù hợp với event cụ thể.
- Không gửi partial snapshot bằng full mutation.
- Dùng incremental provider khi nguồn rất lớn và cần ingest theo page/burst.
- Entity reference ổn định giúp owner/member relations không bị gãy.
- Không đồng bộ dữ liệu cá nhân không cần thiết.
- Theo dõi lỗi, freshness, entity count và orphan provider records.

## Tài liệu tham khảo

1. [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/) — scaffold module, EntityProvider, scheduler, full/delta mutations, locationKey và ví dụ User provider.
2. [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — lựa chọn Entity Provider, custom processor và incremental provider.
3. [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, provider identity và lifecycle.
4. [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — providerOptions, catalog rules, orphanProviderStrategy và processing interval.
5. [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — managed-by-location và managed-by-origin-location.
6. [Backstage — EntityProvider API](https://backstage.io/api/stable/interfaces/_backstage_plugin-catalog-node.index.EntityProvider.html) — interface getProviderName và connect.
7. [Backstage — EntityProviderConnection API](https://backstage.io/api/stable/interfaces/_backstage_plugin-catalog-node.index.EntityProviderConnection.html) — applyMutation và refresh.
8. [Backstage — DeferredEntity API](https://backstage.io/api/next/types/_backstage_plugin-catalog-node.index.DeferredEntity.html) — entity và locationKey.
9. [Backstage — Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/) — burst ingestion, mark-and-sweep, cursor, retry và backoff.
10. [Backstage — Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — createBackendModule, extension points và module registration.
11. [Backstage — Backend Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — cách module mở rộng plugin qua extension point.
