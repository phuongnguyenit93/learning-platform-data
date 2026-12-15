# Windows Per-User Installation and Managing --win-upgrade-uuid

When releasing a Java application on Windows with **jpackage**, you must decide whether the application is installed for a single account or for the entire machine, while establishing a stable upgrade identifier across releases. Two important options are **--win-per-user-install** and **--win-upgrade-uuid**.

**--win-per-user-install** chooses the Windows Installer installation context. **--win-upgrade-uuid** supplies the GUID used by Windows Installer to recognize versions belonging to the same product when performing a major upgrade. These two options solve different problems: one determines the installation scope, while the other defines the relationship between versions.

In the Java 16 module, jpackage is already a stable packaging tool. This lesson focuses on MSI/EXE on Windows, per-user/per-machine installations, keeping UpgradeCode consistent across releases, and testing upgrades. The guidance uses only Windows Installer and jpackage options that remain applicable; no legacy Java packaging tools are used.

## 1. Distinguishing Per-User and Per-Machine Installations

Windows Installer supports two installation contexts:

- **Per-user:** the application is installed for the Windows account performing the installation. Shortcuts and application registration information belong to that account's profile.
- **Per-machine:** the application is installed shared across the machine. Shortcuts and registration information are created system-wide; installation typically requires administrative privileges.

With jpackage, **--win-per-user-install** requests a per-user installation. If this option is omitted, an MSI created by jpackage installs machine-wide by default.

| Criterion | Per-User | Per-Machine |
|---|---|---|
| Users | Installing account | Accounts on the machine |
| Shortcut scope | Installing user's profile | Shared machine profile |
| Registry | Primarily under the user hive | Primarily under the system hive |
| Install permissions | Usually does not require administrative rights | Usually requires administrative rights |
| Program location | User-level installation area | Machine-wide installation area |
| Suitable for | Personal desktop apps, user self-installation | Enterprise machines, centralized deployment, shared apps |

Choose the context right from release design. If the application needs to be shared by multiple accounts or deployed via device management tools, per-machine is usually appropriate. If users install it themselves without administrative rights, per-user is usually more convenient.

## 2. Using --win-per-user-install

Example of building an MSI installed for the current account:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-per-user-install --win-menu --win-shortcut --dest dist
~~~

In this command:

- **--type msi** builds a Windows Installer package.
- **--win-per-user-install** requests installing the application for the current user.
- **--win-menu** requests creating a Start Menu shortcut within the user scope.
- **--win-shortcut** requests creating a Desktop shortcut within the user scope.
- **--app-version** sets the application/package version.

To install machine-wide, omit **--win-per-user-install**:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-menu --win-shortcut --dest dist
~~~

For per-machine installation, test using an account with appropriate installation privileges. For per-user, verify that the application appears only in the installed account's application list and shortcuts.

## 3. UpgradeCode and ProductCode in Windows Installer

MSI uses two important GUIDs to manage products and upgrades:

| Identifier | Meaning | Rule Across Versions |
|---|---|---|
| **UpgradeCode** | Identifies a product family consisting of related versions | Keep unchanged across versions of the same product. |
| **ProductCode** | Identifies a specific product/release in Windows Installer | Changes when creating a major upgrade. |

For example, InventoryDesk 1.4.0 and InventoryDesk 1.5.0 are two versions of the same product. Both MSIs need the same UpgradeCode so Windows Installer recognizes the relationship between them; the new release's ProductCode must differ from the old release's ProductCode.

Do not share one UpgradeCode across independent applications just because they share a vendor. If Windows Installer treats two unrelated applications as the same product family, finding and removing an older version may inadvertently affect the wrong product.

## 4. What Does --win-upgrade-uuid Do?

The **--win-upgrade-uuid** option passes the GUID used as the UpgradeCode for the Windows package:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-upgrade-uuid 7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74 --dest dist
~~~

The example value uses standard GUID format: 8 characters, 4 characters, 4 characters, 4 characters, and 12 characters separated by hyphens. Generate a dedicated GUID for your product and store it in your build configuration.

When releasing the next version of InventoryDesk, reuse that exact same GUID:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.5.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-upgrade-uuid 7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74 --dest dist
~~~

The key point is that the GUID does not change across builds of the same product. Do not generate a new GUID in every pipeline run or release, because then the new MSI may fail to recognize the old MSI as a related version.

If **--win-upgrade-uuid** is omitted, jpackage automatically picks a default value when building the package. Do not rely on that default value as a long-term managed upgrade identifier; provide an explicit GUID if you want to control relationships between versions.

## 5. Keeping UpgradeCode Stable Across Releases

Store the GUID in controlled release configuration, such as a pipeline configuration variable or a build configuration file managed in the repository. A GUID is not a secret, so it does not need to be stored like a password; what needs protecting is the consistency of the value.

Practical rules:

1. Generate one GUID for the product when preparing the first MSI.
2. Use that GUID in every subsequent release of the same product.
3. Do not generate a new GUID when bumping versions, changing JDKs, switching build machines, or re-running CI.
4. Use a different GUID for an independent product.
5. Only change UpgradeCode when genuinely creating a new product line or changing product identification strategy; in that case, plan a migration from the old version.
6. Store the GUID alongside the build configuration so all release branches and runners use the same value.

PowerShell example reading the GUID from a variable to avoid manual copying across commands:

~~~powershell
$upgradeCode = "7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74"
jpackage --type msi --name InventoryDesk --app-version 1.5.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-upgrade-uuid $upgradeCode --dest dist
~~~

In real CI, you can place this value in a shared configuration variable across all release jobs. Never generate a random GUID during each build.

## 6. How ProductCode Differs from UpgradeCode

**ProductCode** identifies a specific product in Windows Installer. With jpackage, ProductCode is generated during MSI packaging; users do not pass ProductCode via **--win-upgrade-uuid**.

When releasing a major upgrade:

- The application version changes, for example from 1.4.0 to 1.5.0.
- The new MSI's ProductCode must differ from the old MSI's ProductCode.
- UpgradeCode remains unchanged so Windows Installer finds related versions.
- Windows Installer uses version info and the Upgrade Table to determine which old product needs upgrading.

Do not attempt to use the same GUID for both ProductCode and UpgradeCode. They have different roles in the Windows Installer model.

## 7. Combining Per-User Scope with UpgradeCode

Example of releasing a per-user application with upgrade recognition support:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-per-user-install --win-upgrade-uuid 7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74 --win-menu --win-shortcut --dest dist
~~~

In version 1.5.0, keep both options unchanged:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.5.0 --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-per-user-install --win-upgrade-uuid 7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74 --win-menu --win-shortcut --dest dist
~~~

Two parts must stay consistent:

- **Installation context:** continue passing **--win-per-user-install** if the old version was installed per-user.
- **Upgrade identity:** continue passing the same **--win-upgrade-uuid** to identify the same product line.

If the product installs per-machine, omit **--win-per-user-install** across all versions following that same strategy. Do not arbitrarily switch contexts between upgrades.

## 8. Major Upgrades Cannot Cross Installation Contexts

Windows Installer does not perform a major upgrade across two different installation contexts:

- If the old version was installed per-user, the upgrade must also run per-user.
- If the old version was installed per-machine, the upgrade must also run per-machine.

For example, if MSI 1.4.0 was built with **--win-per-user-install**, while MSI 1.5.0 omits it and installs per-machine, keeping **--win-upgrade-uuid** unchanged will not make Windows Installer transition the old installation into the new context.

If a product must switch from per-user to per-machine, design a dedicated migration process:

1. Identify user data to preserve and its storage location.
2. Back up or move data according to published policy.
3. Uninstall the version in the old context under the appropriate account/context.
4. Install the new MSI in the target context.
5. Restore or migrate data and check access permissions.
6. Verify shortcuts, registry entries, file associations, and entries in the installed apps list.

Do not treat changing or keeping UpgradeCode as a context-migration tool. These are two independent parts of the configuration.

## 9. MSI Version and Upgrade Recognition Conditions

**--app-version** sets the application/package version that jpackage writes into installer metadata. Windows Installer uses ProductVersion when finding related versions during a major upgrade.

For MSI, Windows Installer only evaluates the first three fields of ProductVersion. If you set a four-field version like 1.5.0.12, the fourth field is ignored when distinguishing version ordering in major upgrade detection.

Use numeric versions with at most three components for MSI, for example:

| Release Version | ProductVersion Used for MSI | Notes |
|---|---|---|
| 1.4.0 | 1.4.0 | First release in the example. |
| 1.5.0 | 1.5.0 | Newer version, can upgrade 1.4.0. |
| 1.5.1 | 1.5.1 | Subsequent bugfix release. |
| 2.0.0 | 2.0.0 | Next major release. |

Increment one of the first three fields according to release policy. Do not just change a build number in the fourth field and expect Windows Installer to recognize it as newer.

UpgradeCode is the condition for identifying the product family, but a major upgrade also depends on ProductVersion, language, and the MSI Upgrade Table configuration. Test the actual installer rather than only confirming that jpackage generated a file.

## 10. --win-upgrade-uuid Is Not an Auto-Update Mechanism

**--win-upgrade-uuid** does not download new versions from the Internet, check an update server, or automatically launch a new installer. It establishes the relationship identifier between MSIs so Windows Installer can detect an older version when the user runs an upgrade package.

The application still needs a distribution channel for new versions, such as a website, software management system, or separate update mechanism. When the new MSI runs, Windows Installer uses metadata inside the package to determine how to handle the old product.

If automatic checking for new versions and downloading installers is needed, design a separate updater or distribution integration. Do not confuse UpgradeCode with an update URL or in-app auto-update logic.

## 11. Testing Upgrades on Windows

Test in a virtual machine or clean Windows machine to avoid leftover installation state from previous tests:

1. Install MSI 1.4.0 with the intended installation context.
2. Confirm the application appears in the right user or machine scope.
3. Create user data and configuration to test preservation.
4. Run MSI 1.5.0 with the same UpgradeCode and the same installation context.
5. Confirm the old version is handled as a major upgrade and the new version is installed.
6. Verify shortcuts, Start Menu entries, file associations, and installation location.
7. Confirm user data remains intact or was properly migrated.
8. Test uninstalling the new version and check the data retention/removal policy.
9. Try running an installer in the other context to verify the release workflow did not accidentally change per-user/per-machine.
10. Inspect Windows Installer logs if the upgrade fails to detect the old version.

Do not test upgrades solely by running the new MSI on a machine that never had the old version installed. You need the old version state matching the real release context.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| New MSI installs side by side with old version | UpgradeCode changed between builds or Upgrade Table failed to recognize old version | Reuse a stable GUID, check ProductVersion, and test major upgrade. |
| UpgradeCode is identical but old version is not upgraded | Per-user/per-machine context differs or version is not recognized as newer | Keep the same context and increment one of the first three ProductVersion fields. |
| Every CI build creates a new product line | GUID is randomly generated in pipeline or stable option is not passed | Store a fixed GUID in release config and pass via --win-upgrade-uuid. |
| Two independent apps interfere during upgrades | Same UpgradeCode shared across unrelated products | Generate a distinct UpgradeCode for each independent product. |
| New release is not recognized as newer | Only the fourth version field changed | Use at most three ProductVersion fields and increment the right field. |
| Switching per-user to per-machine fails to upgrade | Windows Installer does not major upgrade across contexts | Design a dedicated migration/uninstall/install process and preserve data. |
| Removing old version loses personal data | Data resides in install directory or uninstall deletes data area | Store data outside install directory and test retention policy. |

## 13. Recommended Release Workflow

For a Windows product using MSI:

1. Choose per-user or per-machine and document it in release policy.
2. Generate one fixed GUID for the product's UpgradeCode.
3. Store the GUID in release configuration so every CI job uses the same value.
4. Increment ProductVersion following Windows Installer's three-field rule.
5. Build the MSI via jpackage with **--win-upgrade-uuid** and the corresponding context.
6. Sign the MSI according to organizational release procedures.
7. Test installing the old version, upgrading to the new version, and verifying data/shortcuts.
8. Store the artifact, checksum, JDK version, and installer configuration for reproducibility.

Example per-machine release configuration:

~~~powershell
$upgradeCode = "7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74"
$appVersion = "1.5.0"
jpackage --type msi --name InventoryDesk --app-version $appVersion --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-upgrade-uuid $upgradeCode --dest dist
~~~

Example per-user release configuration:

~~~powershell
$upgradeCode = "7F3A9E20-6D41-4B8C-9A2E-5F6C1D0B8A74"
$appVersion = "1.5.0"
jpackage --type msi --name InventoryDesk --app-version $appVersion --input build\libs --main-jar inventory-desk.jar --main-class com.example.inventory.Main --win-per-user-install --win-upgrade-uuid $upgradeCode --dest dist
~~~

Keep the same GUID for all versions of InventoryDesk. If switching to another product, generate a different GUID. If changing installation context, treat it as a separate migration project.

## 14. Applying This in Modern Java Workflows

- Choose per-user when the app targets the installing account; choose per-machine when shared use and machine-wide management are required.
- Use **--win-per-user-install** consistently across versions if the product is installed per-user.
- Use **--win-upgrade-uuid** with a fixed GUID per product.
- Preserve UpgradeCode across releases of the same product; never generate a new GUID per build.
- Let jpackage generate ProductCode for each MSI; do not confuse ProductCode with UpgradeCode.
- Increment ProductVersion within the first three fields so Windows Installer recognizes the new version.
- Keep the same installation context as the installed version when performing a major upgrade.
- Test upgrading from an older MSI, data preservation, and uninstallation on a clean Windows machine.

**--win-per-user-install** determines whether the application belongs to an account or the entire machine. **--win-upgrade-uuid** identifies MSIs belonging to the same product line so Windows Installer finds related versions. Maintaining these two settings properly, incrementing a valid ProductVersion, and testing real upgrades ensure reliable Java application updates on Windows.

## References

- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Microsoft Learn — UpgradeCode property](https://learn.microsoft.com/en-us/windows/win32/msi/upgradecode)
- [Microsoft Learn — Using an UpgradeCode](https://learn.microsoft.com/en-us/windows/win32/msi/using-an-upgradecode)
- [Microsoft Learn — Major Upgrades](https://learn.microsoft.com/en-us/windows/win32/msi/major-upgrades)
- [Microsoft Learn — Installation Context](https://learn.microsoft.com/en-us/windows/win32/msi/installation-context)
- [Microsoft Learn — ProductCode property](https://learn.microsoft.com/en-us/windows/win32/msi/productcode)
